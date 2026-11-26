from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import DeleteView, DetailView, ListView, UpdateView

from .links import MusicMetadataError
from .permissions import can_manage_music_playlist
from .forms import (
    MusicAccountLinkForm,
    MusicChallengeEntryForm,
    MusicChallengeForm,
    MusicPlaylistDiscoveryForm,
    MusicPlaylistForm,
    MusicTrackLinkForm,
)
from .models import MusicAccountLink, MusicChallenge, MusicPlaylist, MusicTrackLink
from .services import (
    add_track_to_playlist,
    copy_music_playlist,
    enrich_music_playlist,
    join_music_challenge,
    link_music_account,
    toggle_music_playlist_follow,
    unlink_music_account,
)
from core.view_mixins import OwnerScopedQuerysetMixin, apply_search, status_tab_context


class MusicAccountLinkListView(LoginRequiredMixin, ListView):
    model = MusicAccountLink
    paginate_by = 20
    context_object_name = "musicaccountlink_list"

    def get_queryset(self):
        queryset = apply_search(
            MusicAccountLink.objects.filter(user=self.request.user),
            self.request,
            ["display_name", "platform", "external_account_id"],
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in MusicAccountLink.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                MusicAccountLink.Status.choices,
            )
        )
        return context


class MusicPlaylistListView(LoginRequiredMixin, ListView):
    model = MusicPlaylist
    paginate_by = 20
    context_object_name = "musicplaylist_list"

    def get_queryset(self):
        visible_playlists = MusicPlaylist.objects.visible_to(self.request.user)
        if self.request.user.is_authenticated:
            visible_playlists = visible_playlists | MusicPlaylist.objects.filter(
                collaborators=self.request.user
            )
        qs = (
            visible_playlists.filter(
                Q(owner=self.request.user)
                | Q(followers=self.request.user)
                | Q(collaborators=self.request.user)
            )
            .distinct()
            .order_by("-created_at")
        )
        queryset = apply_search(
            qs, self.request, ["name", "description", "artist", "genre", "mood"]
        )
        return queryset


class MusicPlaylistDiscoverView(ListView):
    model = MusicPlaylist
    paginate_by = 20
    template_name = "music/musicplaylist_discover.html"
    context_object_name = "musicplaylist_list"

    def get_queryset(self):
        self.filter_form = MusicPlaylistDiscoveryForm(self.request.GET)
        if not self.filter_form.is_valid():
            return MusicPlaylist.objects.none()
        queryset = MusicPlaylist.objects.filter(visibility=MusicPlaylist.Visibility.PUBLIC)
        filters = self.filter_form.cleaned_data
        if filters["category"]:
            queryset = queryset.filter(category=filters["category"])
        for field in ("genre", "mood", "artist"):
            if filters[field]:
                queryset = queryset.filter(**{f"{field}__icontains": filters[field]})
        if filters["bpm_min"]:
            queryset = queryset.filter(bpm__gte=filters["bpm_min"])
        if filters["bpm_max"]:
            queryset = queryset.filter(bpm__lte=filters["bpm_max"])
        return apply_search(
            queryset.select_related("owner").order_by("-updated_at"),
            self.request,
            ["name", "description"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class MusicPlaylistUpdateView(LoginRequiredMixin, OwnerScopedQuerysetMixin, UpdateView):
    model = MusicPlaylist
    form_class = MusicPlaylistForm
    template_name = "music/musicplaylist_form.html"
    context_object_name = "playlist"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_success_url(self):
        return reverse("music:musicplaylist_detail", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        self.object = form.save()
        self._enrich_playlist()
        messages.success(self.request, "Playlist updated.")
        return redirect(self.get_success_url())

    def _enrich_playlist(self):
        try:
            has_metadata = enrich_music_playlist(self.object)
        except MusicMetadataError as error:
            messages.warning(self.request, str(error))
        else:
            if has_metadata:
                messages.success(self.request, "Playlist details fetched from the music service.")


class MusicPlaylistDeleteView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DeleteView):
    model = MusicPlaylist
    template_name = "music/musicplaylist_confirm_delete.html"
    context_object_name = "playlist"
    success_url = reverse_lazy("music:musicplaylist_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Playlist deleted.")
        return response


class MusicChallengeListView(ListView):
    model = MusicChallenge
    paginate_by = 20
    context_object_name = "musicchallenge_list"

    def get_queryset(self):
        queryset = apply_search(
            MusicChallenge.objects.visible_to(self.request.user),
            self.request,
            ["title", "description"],
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in MusicChallenge.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                MusicChallenge.Status.choices,
            )
        )
        return context


@login_required
def music_challenge_create(request):
    if request.method == "POST":
        form = MusicChallengeForm(request.POST, user=request.user)
        if form.is_valid():
            challenge = form.save(commit=False)
            challenge.owner = request.user
            challenge.status = MusicChallenge.Status.ACTIVE
            challenge.save()
            messages.success(request, "Music challenge created.")
            return redirect("music:musicchallenge_detail", slug=challenge.slug)
    else:
        form = MusicChallengeForm(user=request.user)
    return render(request, "music/musicchallenge_form.html", {"form": form})


@login_required
def music_account_link(request):
    if request.method == "POST":
        form = MusicAccountLinkForm(request.POST)
        if form.is_valid():
            link_music_account(
                request.user,
                form.cleaned_data["platform"],
                form.cleaned_data["external_account_id"],
                form.cleaned_data.get("display_name", ""),
            )
            messages.success(request, "Music account linked.")
            return redirect("music:musicaccountlink_list")
    else:
        form = MusicAccountLinkForm()
    return render(request, "music/musicaccountlink_form.html", {"form": form})


@login_required
@require_POST
def music_account_unlink(request, pk):
    unlink_music_account(request.user, pk)
    messages.success(request, "Music account unlinked.")
    return redirect("music:musicaccountlink_list")


@login_required
def music_playlist_create(request):
    if request.method == "POST":
        form = MusicPlaylistForm(request.POST, user=request.user)
        if form.is_valid():
            playlist = form.save(commit=False)
            playlist.owner = request.user
            playlist.save()
            form.save_m2m()
            try:
                has_metadata = enrich_music_playlist(playlist)
            except MusicMetadataError as error:
                messages.warning(request, str(error))
            else:
                if has_metadata:
                    messages.success(request, "Playlist details fetched from the music service.")
            messages.success(request, "Playlist created.")
            return redirect("music:musicplaylist_detail", pk=playlist.pk)
    else:
        form = MusicPlaylistForm(user=request.user)
    return render(request, "music/musicplaylist_form.html", {"form": form})


def music_playlist_detail(request, pk):
    playlists = MusicPlaylist.objects.visible_to(request.user)
    if request.user.is_authenticated:
        playlists = playlists | MusicPlaylist.objects.filter(collaborators=request.user)
    playlist = get_object_or_404(playlists, pk=pk)
    can_manage = can_manage_music_playlist(request.user, playlist)
    is_owner = request.user.is_authenticated and playlist.owner_id == request.user.pk
    return render(
        request,
        "music/musicplaylist_detail.html",
        {
            "playlist": playlist,
            "tracks": playlist.tracks.all(),
            "track_form": MusicTrackLinkForm() if can_manage else None,
            "can_manage": can_manage,
            "is_owner": is_owner,
            "is_following": (
                request.user.is_authenticated
                and playlist.followers.filter(pk=request.user.pk).exists()
            ),
        },
    )


@login_required
@require_POST
def music_playlist_follow(request, pk):
    playlists = MusicPlaylist.objects.visible_to(request.user) | MusicPlaylist.objects.filter(
        collaborators=request.user
    )
    playlist = get_object_or_404(playlists, pk=pk)
    is_following = toggle_music_playlist_follow(request.user, playlist)
    messages.success(
        request,
        "Playlist followed." if is_following else "Playlist unfollowed.",
    )
    return redirect("music:musicplaylist_detail", pk=pk)


@login_required
@require_POST
def music_playlist_copy(request, pk):
    playlists = MusicPlaylist.objects.visible_to(request.user) | MusicPlaylist.objects.filter(
        collaborators=request.user
    )
    source = get_object_or_404(playlists, pk=pk)
    playlist = copy_music_playlist(request.user, source)
    messages.success(request, "A private copy was added to your playlists.")
    return redirect("music:musicplaylist_detail", pk=playlist.pk)


@login_required
@require_POST
def music_playlist_toggle_featured(request, pk):
    playlist = get_object_or_404(MusicPlaylist, pk=pk, owner=request.user)
    playlist.is_featured = not playlist.is_featured
    playlist.save(update_fields=["is_featured", "updated_at"])
    messages.success(
        request,
        "Playlist shown on your profile." if playlist.is_featured else "Playlist hidden from your profile.",
    )
    return redirect("music:musicplaylist_detail", pk=pk)


@login_required
@require_POST
def music_playlist_add_track(request, pk):
    playlist = get_object_or_404(
        MusicPlaylist.objects.filter(Q(owner=request.user) | Q(collaborators=request.user)),
        pk=pk,
    )
    form = MusicTrackLinkForm(request.POST)
    if form.is_valid():
        add_track_to_playlist(playlist, **form.cleaned_data)
        messages.success(request, "Track added.")
    return redirect("music:musicplaylist_detail", pk=pk)


@login_required
@require_POST
def music_playlist_remove_track(request, pk, track_id):
    playlist = get_object_or_404(MusicPlaylist, pk=pk)
    if not can_manage_music_playlist(request.user, playlist):
        messages.error(request, "Permission denied.")
        return redirect("music:musicplaylist_detail", pk=pk)
    track = get_object_or_404(MusicTrackLink, pk=track_id, playlist=playlist)
    track.delete()
    messages.success(request, "Track removed.")
    return redirect("music:musicplaylist_detail", pk=pk)


@login_required
@require_POST
def music_playlist_move_track(request, pk, track_id):
    playlist = get_object_or_404(MusicPlaylist, pk=pk)
    if not can_manage_music_playlist(request.user, playlist):
        messages.error(request, "Permission denied.")
        return redirect("music:musicplaylist_detail", pk=pk)
    track = get_object_or_404(MusicTrackLink, pk=track_id, playlist=playlist)
    direction = request.POST.get("direction")
    tracks = list(playlist.tracks.order_by("position", "pk"))
    index = next((i for i, t in enumerate(tracks) if t.pk == track.pk), None)
    if index is not None:
        other_index = index - 1 if direction == "up" else index + 1 if direction == "down" else None
        if other_index is not None and 0 <= other_index < len(tracks):
            other = tracks[other_index]
            track.position, other.position = other.position, track.position
            track.save(update_fields=["position", "updated_at"])
            other.save(update_fields=["position", "updated_at"])
    return redirect("music:musicplaylist_detail", pk=pk)


class MusicChallengeDetailView(DetailView):
    model = MusicChallenge
    template_name = "music/musicchallenge_detail.html"
    context_object_name = "challenge"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return MusicChallenge.objects.visible_to(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["entries"] = self.object.entries.select_related("user", "track")[:50]
        context["entry_form"] = MusicChallengeEntryForm()
        return context


@login_required
@require_POST
def music_challenge_join(request, slug):
    challenge = get_object_or_404(MusicChallenge.objects.visible_to(request.user), slug=slug)
    if challenge.community_id and challenge.owner_id != request.user.pk:
        from communities.models import CommunityMembership

        is_member = CommunityMembership.objects.filter(
            community_id=challenge.community_id,
            user=request.user,
            status=CommunityMembership.Status.ACTIVE,
        ).exists()
        if not is_member:
            messages.error(request, "Join the community before entering its music challenge.")
            return redirect("music:musicchallenge_detail", slug=slug)
    form = MusicChallengeEntryForm(request.POST)
    if form.is_valid():
        track = None
        if form.cleaned_data.get("track_id"):
            track = MusicTrackLink.objects.filter(pk=form.cleaned_data["track_id"]).first()
        join_music_challenge(request.user, challenge, track=track, submitted_url=form.cleaned_data.get("submitted_url", ""))
        messages.success(request, "Challenge entry submitted.")
    else:
        messages.error(request, "Provide a track or URL.")
    return redirect("music:musicchallenge_detail", slug=slug)


musicaccountlink_list = MusicAccountLinkListView.as_view()
musicplaylist_list = MusicPlaylistListView.as_view()
musicplaylist_discover = MusicPlaylistDiscoverView.as_view()
musicplaylist_update = MusicPlaylistUpdateView.as_view()
musicplaylist_delete = MusicPlaylistDeleteView.as_view()
musicchallenge_list = MusicChallengeListView.as_view()
musicchallenge_detail = MusicChallengeDetailView.as_view()
