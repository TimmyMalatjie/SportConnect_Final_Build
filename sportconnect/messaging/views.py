from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView, TemplateView

User = get_user_model()

from core.view_mixins import apply_search, status_tab_context

from .forms import (
    ConversationForm,
    ConversationUpdateForm,
    DisappearingMessageForm,
    GroupConversationForm,
    MessageEditForm,
    MessageForm,
)
from .models import Conversation, ConversationParticipant, Message, MessageRequest
from .selectors import search_messages
from .services import (
    MESSAGE_REACTION_EMOJIS,
    attach_files_to_message,
    can_message_directly,
    create_call_token,
    create_conversation,
    delete_message,
    edit_message,
    get_or_create_direct_conversation,
    leave_conversation,
    mark_conversation_read,
    purge_expired_messages,
    remove_participant,
    request_message,
    respond_to_message_request,
    send_message,
    send_voice_note,
    set_disappearing_messages,
    set_participant_flags,
    set_participant_role,
    toggle_message_reaction,
    update_group_conversation,
)


def _my_conversations(user):
    return Conversation.objects.filter(
        participants__user=user,
        participants__left_at__isnull=True,
    ).distinct()


def _user_picker_queryset(user, q=""):
    """Users a picker may offer: everyone except yourself, optionally filtered."""
    queryset = User.objects.exclude(pk=user.pk).order_by("username")
    if q:
        queryset = queryset.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
        )
    return queryset[:50]


class ConversationListView(LoginRequiredMixin, ListView):
    model = Conversation
    paginate_by = 20

    def get_queryset(self):
        archived = self.request.GET.get("filter") == "archived"
        participants = ConversationParticipant.objects.filter(
            user=self.request.user, left_at__isnull=True
        )
        if archived:
            participants = participants.filter(is_archived=True)
        else:
            participants = participants.filter(is_archived=False)
        queryset = (
            Conversation.objects.filter(
                participants__in=participants,
            )
            .distinct()
            .prefetch_related("participants__user")
        )
        from django.db.models import Case, IntegerField, Max, Value, When
        queryset = queryset.annotate(
            my_pinned=Max(
                Case(
                    When(
                        participants__user=self.request.user,
                        participants__is_pinned=True,
                        then=Value(1),
                    ),
                    default=Value(0),
                    output_field=IntegerField(),
                )
            )
        ).order_by("-my_pinned", "-updated_at")
        q = self.request.GET.get("q", "").strip()
        if q:
            queryset = queryset.filter(
                Q(title__icontains=q)
                | Q(participants__user__username__icontains=q)
                | Q(participants__user__first_name__icontains=q)
                | Q(participants__user__last_name__icontains=q)
            ).distinct()
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        rows = []
        for conversation in context["conversation_list"]:
            participants = [
                p for p in conversation.participants.all()
                if p.left_at is None
            ]
            other = next(
                (p for p in participants if p.user_id != user.pk), None
            )
            mine = next(
                (p for p in participants if p.user_id == user.pk), None
            )
            last_message = conversation.messages.filter(
                deleted_at__isnull=True
            ).order_by("-created_at").first()
            unread_count = 0
            last_read_at = mine.last_read_at if mine else None
            if last_message is not None and (
                last_read_at is None
                or last_message.created_at > last_read_at
            ):
                unread_qs = conversation.messages.filter(
                    deleted_at__isnull=True
                ).exclude(sender=user)
                if last_read_at is not None:
                    unread_qs = unread_qs.filter(created_at__gt=last_read_at)
                unread_count = unread_qs.count()
            rows.append({
                "conversation": conversation,
                "other": other,
                "mine": mine,
                "last_message": last_message,
                "unread_count": unread_count,
            })
        context["conversation_rows"] = rows
        context["show_archived"] = self.request.GET.get("filter") == "archived"
        context["q"] = self.request.GET.get("q", "")
        return context


class ConversationDetailView(LoginRequiredMixin, DetailView):
    model = Conversation
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_queryset(self):
        return _my_conversations(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        purge_expired_messages()
        context["message_form"] = MessageForm()
        context["disappearing_form"] = DisappearingMessageForm(
            initial={"duration": self.object.disappearing_duration}
        )
        context["messages"] = self.object.messages.filter(
            deleted_at__isnull=True
        ).select_related("sender", "voice_note").prefetch_related(
            "attachments__media", "reactions__user"
        )
        participant = self.object.participants.filter(
            user=self.request.user
        ).first()
        if participant:
            mark_conversation_read(participant)
            context["is_admin"] = participant.role == ConversationParticipant.Role.ADMIN
            context["my_participant"] = participant
        context["reaction_emojis"] = MESSAGE_REACTION_EMOJIS
        from videos.providers.livekit import livekit_configured
        context["call_enabled"] = livekit_configured()
        context["other_participant"] = self.object.participants.exclude(
            user=self.request.user
        ).select_related("user").first()
        context["all_participants"] = self.object.participants.select_related("user").filter(left_at__isnull=True)
        context["rename_url"] = reverse(
            "messaging:conversation_rename",
            kwargs={"public_id": self.object.public_id},
        )
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form = MessageForm(request.POST, request.FILES)
        if form.is_valid():
            body = form.cleaned_data.get("body", "").strip()
            files = request.FILES.getlist("attachments")
            if body or files:
                try:
                    message = send_message(
                        request.user, self.object, body=body
                    )
                    if files:
                        attach_files_to_message(
                            message, request.user, files
                        )
                except PermissionError as exc:
                    messages.error(request, str(exc))
        return redirect(self.object.get_absolute_url())


@login_required
def conversation_call(request, public_id):
    """Voice/video call room backed by LiveKit."""
    conversation = get_object_or_404(_my_conversations(request.user), public_id=public_id)
    try:
        call = create_call_token(request.user, conversation)
    except PermissionError as exc:
        raise PermissionDenied(str(exc))
    except RuntimeError as exc:
        messages.error(request, str(exc))
        return redirect("messaging:conversation_detail", public_id=conversation.public_id)
    return render(
        request,
        "messaging/call.html",
        {
            "conversation": conversation,
            "call_url": call["url"],
            "call_token": call["token"],
            "call_room": call["room"],
        },
    )


@login_required
def message_search(request):
    q = request.GET.get("q", "").strip()
    results = search_messages(request.user, q) if q else Message.objects.none()
    return render(
        request,
        "messaging/message_search.html",
        {"q": q, "results": results},
    )


class ConversationCreateView(LoginRequiredMixin, TemplateView):
    template_name = "messaging/conversation_form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        q = self.request.GET.get("q", "").strip()
        form = ConversationForm()
        form.fields["recipient"].queryset = _user_picker_queryset(
            self.request.user, q
        )
        user_pk = self.request.GET.get("user", "").strip()
        if user_pk.isdigit():
            try:
                target = User.objects.get(pk=int(user_pk))
            except User.DoesNotExist:
                target = None
            if target and target != self.request.user:
                form.fields["recipient"].initial = target
                form.fields["recipient"].queryset = User.objects.filter(pk=target.pk)
        context["form"] = form
        context["q"] = q
        return context

    def post(self, request, *args, **kwargs):
        form = ConversationForm(request.POST)
        form.fields["recipient"].queryset = User.objects.exclude(
            pk=request.user.pk
        )
        if form.is_valid():
            recipient = form.cleaned_data["recipient"]
            if recipient == request.user:
                form.add_error("recipient", "You can't message yourself.")
            elif not can_message_directly(request.user, recipient):
                try:
                    request_message(
                        request.user,
                        recipient,
                        message=form.cleaned_data.get("message", ""),
                    )
                except PermissionError:
                    form.add_error(
                        "recipient", "You can't message this user."
                    )
                else:
                    messages.success(
                        request,
                        f"Message request sent to {recipient}.",
                    )
                    return redirect("messaging:messagerequest_list")
            else:
                conversation = get_or_create_direct_conversation(
                    request.user, recipient
                )
                return redirect(conversation.get_absolute_url())
        return self.render_to_response({"form": form})


class GroupConversationCreateView(LoginRequiredMixin, TemplateView):
    template_name = "messaging/group_conversation_form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        q = self.request.GET.get("q", "").strip()
        form = GroupConversationForm()
        form.fields["participants"].queryset = _user_picker_queryset(
            self.request.user, q
        )
        context["form"] = form
        context["q"] = q
        return context

    def post(self, request, *args, **kwargs):
        form = GroupConversationForm(request.POST)
        form.fields["participants"].queryset = User.objects.exclude(
            pk=request.user.pk
        )
        if form.is_valid():
            participants = list(form.cleaned_data["participants"])
            conversation = create_conversation(
                Conversation.Kind.GROUP,
                request.user,
                participants,
                title=form.cleaned_data["title"],
            )
            return redirect(conversation.get_absolute_url())
        return self.render_to_response({"form": form})


class ConversationUpdateView(LoginRequiredMixin, TemplateView):
    template_name = "messaging/conversation_update.html"

    def _get_conversation(self):
        return get_object_or_404(
            _my_conversations(self.request.user),
            public_id=self.kwargs["public_id"],
        )

    def _require_group_admin(self, conversation):
        if conversation.kind != Conversation.Kind.GROUP:
            raise PermissionDenied("Only group conversations can be edited.")
        participant = conversation.participants.filter(
            user=self.request.user, left_at__isnull=True
        ).first()
        if (
            participant is None
            or participant.role != ConversationParticipant.Role.ADMIN
        ):
            raise PermissionDenied("Only admins can manage this group.")
        return participant

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        conversation = self._get_conversation()
        context["conversation"] = conversation
        context["members"] = conversation.participants.filter(
            left_at__isnull=True
        ).select_related("user").order_by("created_at")
        if conversation.kind == Conversation.Kind.DIRECT:
            context["other_participant"] = (
                conversation.participants.filter(left_at__isnull=True)
                .exclude(user=self.request.user)
                .select_related("user")
                .first()
            )
            return context
        self._require_group_admin(conversation)
        context["form"] = ConversationUpdateForm(
            instance=conversation, user=self.request.user
        )
        return context

    def post(self, request, *args, **kwargs):
        conversation = self._get_conversation()
        if conversation.kind != Conversation.Kind.GROUP:
            messages.info(
                request, "Direct conversations can't be renamed or managed."
            )
            return redirect(conversation.get_absolute_url())
        self._require_group_admin(conversation)
        form = ConversationUpdateForm(
            request.POST, instance=conversation, user=request.user
        )
        if form.is_valid():
            update_group_conversation(
                conversation,
                request.user,
                title=form.cleaned_data["title"],
                add_users=form.cleaned_data["add_members"],
                remove_users=form.cleaned_data["remove_members"],
            )
            messages.success(request, "Group conversation updated.")
            return redirect(conversation.get_absolute_url())
        return self.render_to_response({
            "conversation": conversation,
            "form": form,
            "members": conversation.participants.filter(
                left_at__isnull=True
            ).select_related("user").order_by("created_at"),
        })


@login_required
def conversation_leave(request, public_id):
    conversation = get_object_or_404(
        _my_conversations(request.user), public_id=public_id
    )
    if request.method == "POST":
        leave_conversation(request.user, conversation)
        messages.success(request, "You left the conversation.")
    return redirect("messaging:conversation_list")


@login_required
def message_edit(request, public_id):
    message = get_object_or_404(
        Message.objects.filter(
            conversation__in=_my_conversations(request.user),
            deleted_at__isnull=True,
        ),
        public_id=public_id,
    )
    if (
        message.sender_id != request.user.pk
        and not request.user.is_staff
    ):
        raise PermissionDenied("You can only edit your own messages.")
    if request.method == "POST":
        form = MessageEditForm(request.POST)
        if form.is_valid():
            try:
                edit_message(
                    request.user,
                    message,
                    form.cleaned_data["body"].strip(),
                )
            except PermissionError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, "Message updated.")
            return redirect(message.conversation.get_absolute_url())
    else:
        form = MessageEditForm(initial={"body": message.body})
    return render(
        request,
        "messaging/message_edit.html",
        {"message": message, "form": form,
         "conversation": message.conversation},
    )


@login_required
def conversation_send_voice(request, public_id):
    conversation = get_object_or_404(
        _my_conversations(request.user), public_id=public_id
    )
    if request.method == "POST":
        audio = request.FILES.get("audio")
        if audio is not None:
            try:
                send_voice_note(request.user, conversation, audio)
            except PermissionError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, "Voice note sent.")
    return redirect(conversation.get_absolute_url())


@login_required
def message_delete(request, public_id):
    message = get_object_or_404(
        Message.objects.filter(
            conversation__in=_my_conversations(request.user),
            deleted_at__isnull=True,
        ),
        public_id=public_id,
    )
    if request.method == "POST":
        try:
            delete_message(request.user, message)
            messages.success(request, "Message deleted.")
        except PermissionError as exc:
            messages.error(request, str(exc))
    return redirect(message.conversation.get_absolute_url())


@login_required
@require_POST
def message_react(request, public_id):
    message = get_object_or_404(
        Message.objects.filter(
            conversation__in=_my_conversations(request.user),
            deleted_at__isnull=True,
        ),
        public_id=public_id,
    )
    emoji = request.POST.get("emoji", "")
    try:
        toggle_message_reaction(request.user, message, emoji)
    except (PermissionError, ValueError) as exc:
        messages.error(request, str(exc))
    return redirect(message.conversation.get_absolute_url())


@login_required
@require_POST
def conversation_flag(request, public_id):
    conversation = get_object_or_404(
        _my_conversations(request.user), public_id=public_id
    )
    flag = request.POST.get("flag", "")
    value = request.POST.get("value", "") == "1"
    try:
        set_participant_flags(request.user, conversation, **{flag: value})
    except (PermissionError, KeyError):
        messages.error(request, "Unknown conversation flag.")
    next_url = request.POST.get("next", "")
    if next_url.startswith("/"):
        return redirect(next_url)
    return redirect("messaging:conversation_list")


@login_required
@require_POST
def conversation_member_role(request, public_id, member_pk):
    conversation = get_object_or_404(
        _my_conversations(request.user), public_id=public_id
    )
    target = get_object_or_404(User, pk=member_pk)
    role = request.POST.get("role", "")
    try:
        set_participant_role(request.user, conversation, target, role)
        messages.success(request, f"{target.username} is now {role}.")
    except (PermissionError, ValueError) as exc:
        messages.error(request, str(exc))
    return redirect(conversation.get_absolute_url())


@login_required
@require_POST
def conversation_member_remove(request, public_id, member_pk):
    conversation = get_object_or_404(
        _my_conversations(request.user), public_id=public_id
    )
    target = get_object_or_404(User, pk=member_pk)
    try:
        remove_participant(request.user, conversation, target)
        messages.success(request, f"{target.username} removed from the conversation.")
    except PermissionError as exc:
        messages.error(request, str(exc))
    return redirect(conversation.get_absolute_url())


@login_required
@require_POST
def conversation_rename(request, public_id):
    """Group-admin title edit; returns the inline-edit fragment on XHR."""
    from django.shortcuts import render_to_string
    from core.view_mixins import render_partial_response

    conversation = get_object_or_404(
        _my_conversations(request.user), public_id=public_id
    )
    if conversation.kind != Conversation.Kind.GROUP:
        raise PermissionDenied("Only group conversations can be renamed.")
    participant = conversation.participants.filter(
        user=request.user, left_at__isnull=True
    ).first()
    if (
        participant is None
        or participant.role != ConversationParticipant.Role.ADMIN
    ):
        raise PermissionDenied("Only admins can rename this group.")

    title = request.POST.get("value", "").strip()[:120]
    conversation.title = title
    conversation.save(update_fields=["title", "updated_at"])

    ctx = {
        "value": conversation.title or "Untitled group",
        "raw_value": conversation.title,
        "edit_url": reverse(
            "messaging:conversation_rename", kwargs={"public_id": public_id}
        ),
        "field_name": "value",
        "label": "Group name",
        "input_type": "text",
        "edit_label": "Rename",
        "save_label": "Save",
        "inline_edit": {"id": "group-title"},
    }
    fragment = render_partial_response(
        request, "includes/_inline_edit.html", ctx
    )
    if fragment is not None:
        return fragment
    messages.success(request, "Group renamed.")
    return redirect(conversation.get_absolute_url())


@login_required
def conversation_set_disappearing(request, public_id):
    conversation = get_object_or_404(
        _my_conversations(request.user), public_id=public_id
    )
    if request.method == "POST":
        form = DisappearingMessageForm(request.POST)
        if form.is_valid():
            try:
                set_disappearing_messages(
                    conversation,
                    int(form.cleaned_data["duration"]),
                    request.user,
                )
            except PermissionError as exc:
                messages.error(request, str(exc))
    return redirect(conversation.get_absolute_url())


class MessageRequestListView(LoginRequiredMixin, ListView):
    model = MessageRequest
    paginate_by = 20
    context_object_name = "message_request_list"

    def get_queryset(self):
        queryset = MessageRequest.objects.filter(
            recipient=self.request.user
        ).select_related("sender")
        queryset = apply_search(queryset, self.request, ["message", "sender__username"])
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in MessageRequest.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                MessageRequest.Status.choices,
            )
        )
        return context


@login_required
def message_request_respond(request, pk, action):
    request_obj = get_object_or_404(
        MessageRequest, pk=pk, recipient=request.user
    )
    if request.method == "POST":
        _, conversation = respond_to_message_request(
            request_obj, accept=(action == "accept")
        )
        if conversation is not None:
            messages.success(request, "Message request accepted.")
            return redirect(conversation.get_absolute_url())
        messages.info(request, "Message request declined.")
    return redirect("messaging:messagerequest_list")


conversation_list = ConversationListView.as_view()
conversation_detail = ConversationDetailView.as_view()
conversation_create = ConversationCreateView.as_view()
group_conversation_create = GroupConversationCreateView.as_view()
conversation_update = ConversationUpdateView.as_view()
conversation_leave = conversation_leave
conversation_send_voice = conversation_send_voice
message_edit = message_edit
message_delete = message_delete
messagerequest_list = MessageRequestListView.as_view()
message_request_respond = message_request_respond
