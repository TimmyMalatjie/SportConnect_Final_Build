import logging

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import DatabaseError, transaction
from django.shortcuts import get_object_or_404, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView,
)

from analytics.services import classify_traffic_source, record_profile_view
from .location_privacy import mark_profile_location_visibility

from .forms import (
    AchievementForm,
    AthleteProfileForm,
    ProfileForm,
    ProfessionalProfileForm,
    ProfileSearchForm,
    QualificationForm,
    SpecializationForm,
)
from .models import (
    Achievement,
    AthleteProfile,
    Profile,
    ProfessionalProfile,
    Qualification,
    Specialization,
)

logger = logging.getLogger(__name__)


class ProfileListView(ListView):
    model = Profile
    paginate_by = 20
    context_object_name = "profile_list"

    def get_queryset(self):
        qs = Profile.objects.select_related("user", "avatar", "cover_image").prefetch_related(
            "specializations"
        ).order_by("user__username")
        search_form = ProfileSearchForm(self.request.GET or None)
        q = ""
        if search_form.is_valid():
            q = (search_form.cleaned_data.get("q") or "").strip()
        if q:
            from django.db.models import Q
            qs = qs.filter(
                Q(user__first_name__icontains=q) |
                Q(user__last_name__icontains=q) |
                Q(user__username__icontains=q) |
                Q(location__icontains=q)
            )
        profile_type = self.request.GET.get("type", "").strip()
        if profile_type == "professional":
            qs = qs.filter(professional_profile__isnull=False)
        elif profile_type == "athlete":
            qs = qs.filter(athlete_profile__isnull=False)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = ProfileSearchForm(self.request.GET or None)
        profiles = mark_profile_location_visibility(
            context["profile_list"], self.request.user
        )
        context["profile_list"] = profiles
        context["object_list"] = profiles
        return context


class NearbyProfilesView(ListView):
    model = Profile
    paginate_by = 20
    context_object_name = "profile_list"
    template_name = "profiles/profile_nearby.html"

    def get_queryset(self):
        from django.db.models import Q
        qs = Profile.objects.select_related("user")
        if self.request.user.is_authenticated:
            qs = qs.exclude(user=self.request.user)
        near = self.request.GET.get("near", "").strip()
        if not near and self.request.user.is_authenticated:
            try:
                near = self.request.user.profile.location
            except Profile.DoesNotExist:
                near = ""
        self.near_term = near
        if near:
            parts = [p.strip() for p in near.replace(";", ",").split(",") if p.strip()]
            q = Q()
            for part in parts:
                q |= Q(location__icontains=part)
            qs = qs.filter(q)
        profiles = qs.filter(
            user__privacy_setting__visibility="public",
            user__privacy_setting__location_sharing="approximate",
            user__privacy_setting__content_visibility_categories__location="public",
        ).order_by("user__username")[:200]
        profiles = mark_profile_location_visibility(profiles, self.request.user)
        return [profile for profile in profiles if profile.show_location]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["near_term"] = getattr(self, "near_term", "")
        return context


class ProfileDetailView(DetailView):
    model = Profile
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        target = context["profile"].user
        user = self.request.user
        if user.is_authenticated and user != target:
            from django.contrib.contenttypes.models import ContentType

            from connections import services as connection_services
            from connections.models import ConnectionRequest, Follow, Mute

            ct = ContentType.objects.get_for_model(target)
            context["is_following"] = Follow.objects.filter(
                user=user, content_type=ct, object_id=target.pk
            ).exists()
            context["is_blocked"] = connection_services.is_blocked(user, target)
            context["is_muted"] = Mute.objects.filter(user=user, muted=target).exists()
            context["pending_request"] = ConnectionRequest.objects.filter(
                sender=user, recipient=target, status=ConnectionRequest.Status.PENDING
            ).exists()
        profile = context["profile"]
        try:
            context["privacy_setting"] = profile.user.privacy_setting
            hidden_sections = set(context["privacy_setting"].hidden_profile_sections or [])
        except Exception:
            context["privacy_setting"] = None
            hidden_sections = set()
        context["hidden_profile_sections"] = hidden_sections
        is_owner = user.is_authenticated and user == target
        privacy_setting = context["privacy_setting"]
        context["profile_is_public"] = bool(
            privacy_setting and privacy_setting.visibility == "public"
        )
        context["profile_seo_tips"] = []
        if is_owner:
            if not profile.meta_title:
                context["profile_seo_tips"].append(
                    "Add a concise search title that includes your name and specialty."
                )
            if not profile.meta_description:
                context["profile_seo_tips"].append(
                    "Write a short search description explaining who you help."
                )
            if not profile.bio.strip():
                context["profile_seo_tips"].append(
                    "Add a biography that describes your experience and goals."
                )
            if not profile.specializations.exists():
                context["profile_seo_tips"].append(
                    "Add searchable skills or specializations to your profile."
                )
        context["show_profile_location"] = mark_profile_location_visibility(
            [profile], user
        )[0].show_location
        context["user_interests"] = (
            profile.user.user_interests.select_related("interest", "sport")
            if is_owner or "interests" not in hidden_sections
            else []
        )
        if "music" in hidden_sections:
            context["music_playlists"] = []
        else:
            from music.models import MusicPlaylist

            context["music_playlists"] = (
                MusicPlaylist.objects.visible_to(user)
                .filter(owner=profile.user, is_featured=True)
                .order_by("-updated_at")[:12]
            )
        context["athlete_profile"] = getattr(profile, "athlete_profile", None)
        context["professional_profile"] = getattr(profile, "professional_profile", None)
        if context["professional_profile"]:
            owner = profile.user
            from bookings.models import Service
            from education.models import Article
            from reputation.models import Endorsement, Review, Testimonial
            from videos.models import LiveStream, Video
            try:
                context["health_provider"] = owner.health_provider_profile
            except Exception:
                context["health_provider"] = None
            context["pro_services"] = Service.objects.filter(owner=owner, is_active=True).prefetch_related("packages")[:10]
            context["pro_articles"] = Article.objects.published().filter(
                author=owner
            ).select_related("category").order_by("-published_at")[:10]
            context["pro_videos"] = Video.objects.published().filter(
                uploader=owner
            ).select_related("sport", "video_asset").order_by("-published_at")[:10]
            context["pro_livestreams"] = LiveStream.objects.filter(
                host=owner
            ).exclude(status=LiveStream.Status.ARCHIVED).order_by("-scheduled_at")[:10]
            context["pro_testimonials"] = Testimonial.objects.filter(
                subject=owner, is_public=True
            ).select_related("author")[:6]
            context["pro_endorsements"] = Endorsement.objects.filter(
                endorsee=owner
            ).select_related("endorser")[:12]
            context["pro_reviews"] = Review.objects.filter(
                reviewee=owner, is_published=True
            ).select_related("reviewer")[:6]
            context["pro_review_count"] = Review.objects.filter(reviewee=owner, is_published=True).count()
        posts_qs = profile.user.posts.filter(status="published")
        if not (user.is_authenticated and user == target):
            posts_qs = posts_qs.filter(visibility="public")
        context["featured_posts"] = posts_qs.filter(is_featured=True)[:5]
        context["recent_posts"] = posts_qs[:5]
        if user.is_authenticated:
            from gamification.models import BadgeAward
            context["badge_awards"] = BadgeAward.objects.filter(
                user=profile.user
            ).select_related("badge", "badge__icon_asset")[:12]
        from reputation.models import Endorsement, ReputationScore
        from reputation.services import calculate_reputation_for_profile, most_endorsed_skills
        context["endorsements"] = Endorsement.objects.filter(
            endorsee=profile.user
        ).select_related("endorser").order_by("-created_at")[:12]
        context["most_endorsed_skills"] = most_endorsed_skills(profile.user)
        try:
            context["reputation_score"] = calculate_reputation_for_profile(profile)
        except Exception:
            context["reputation_score"] = ReputationScore.objects.filter(
                user=profile.user
            ).first()
        context["featured_achievements"] = profile.achievements.filter(
            is_featured=True
        ).select_related("highlight_media")[:12]
        context["personal_records"] = profile.personal_records.select_related(
            "metric_type"
        ).order_by("-achieved_on")[:12]
        if context["profile_is_public"]:
            profile_schema = {
                "@context": "https://schema.org",
                "@type": "Person",
                "name": target.get_full_name() or target.username,
                "url": self.request.build_absolute_uri(profile.get_absolute_url()),
            }
            description = (profile.meta_description or profile.bio).strip()
            if description:
                profile_schema["description"] = description
            specializations = list(
                profile.specializations.values_list("name", flat=True)
            )
            if specializations:
                profile_schema["knowsAbout"] = specializations
            if (
                privacy_setting.public_achievement_sharing
                and "achievements" not in hidden_sections
            ):
                awards = list(
                    profile.achievements.values_list("title", flat=True)[:10]
                )
                if awards:
                    profile_schema["award"] = awards
            if profile.avatar_id:
                profile_schema["image"] = self.request.build_absolute_uri(
                    profile.avatar.file.url
                )
            if (
                context["show_profile_location"]
                and privacy_setting
                and privacy_setting.location_sharing != "none"
                and (
                    privacy_setting.content_visibility_categories or {}
                ).get("location") == "public"
                and "location" not in hidden_sections
                and profile.location
            ):
                profile_schema["address"] = {
                    "@type": "PostalAddress",
                    "addressLocality": profile.location,
                    "addressCountry": "ZA",
                }
            context["structured_data"] = profile_schema
        if context["profile_is_public"] and profile.avatar_id:
            context["social_image_url"] = self.request.build_absolute_uri(
                profile.avatar.file.url
            )
        return context

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        try:
            record_profile_view(
                self.object,
                viewer=request.user,
                session_key=request.session.session_key or "",
                source=classify_traffic_source(
                    request.META.get("HTTP_REFERER", ""), request.get_host()
                ),
            )
        except DatabaseError:
            logger.exception(
                "Could not record profile view for profile %s", self.object.pk
            )
        return response


@method_decorator(xframe_options_exempt, name="dispatch")
class ProfileEmbedView(DetailView):
    """Minimal embeddable profile card. Public profiles only; frameable."""

    model = Profile
    slug_field = "slug"
    slug_url_kwarg = "slug"
    template_name = "profiles/profile_embed.html"

    def get_queryset(self):
        return (
            Profile.objects.filter(user__privacy_setting__visibility="public")
            .select_related("user", "avatar")
            .prefetch_related("specializations")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = context["profile"]
        context["display_name"] = (
            profile.user.get_full_name() or profile.user.username
        )
        context["profile_url"] = self.request.build_absolute_uri(
            profile.get_absolute_url()
        )
        if profile.avatar_id:
            context["avatar_url"] = self.request.build_absolute_uri(
                profile.avatar.file.url
            )
        return context


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = Profile
    form_class = ProfileForm

    def get_object(self, queryset=None):
        return get_object_or_404(Profile, user=self.request.user)

    @transaction.atomic
    def form_valid(self, form):
        return super().form_valid(form)

    def get_success_url(self):
        return self.object.get_absolute_url()


class ProfessionalProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = ProfessionalProfile
    form_class = ProfessionalProfileForm
    template_name = "profiles/professional_profile_form.html"

    def get_object(self, queryset=None):
        profile = get_object_or_404(Profile, user=self.request.user)
        professional_profile, _ = ProfessionalProfile.objects.get_or_create(profile=profile)
        return professional_profile

    def get_success_url(self):
        return self.object.profile.get_absolute_url()


class AthleteProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = AthleteProfile
    form_class = AthleteProfileForm
    template_name = "profiles/athlete_profile_form.html"

    def get_object(self, queryset=None):
        profile = get_object_or_404(Profile, user=self.request.user)
        athlete_profile, _ = AthleteProfile.objects.get_or_create(profile=profile)
        return athlete_profile

    def get_success_url(self):
        return self.object.profile.get_absolute_url()


class _OwnedProfileItemMixin(LoginRequiredMixin):
    """Restrict queryset to items belonging to the request user's profile."""

    profile_related_field = "profile"

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return self.model.objects.filter(**{self.profile_related_field: profile})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["item_label"] = self.model._meta.verbose_name
        return context

    def get_success_url(self):
        return get_object_or_404(Profile, user=self.request.user).get_absolute_url()


class AchievementCreateView(_OwnedProfileItemMixin, CreateView):
    model = Achievement
    form_class = AchievementForm
    template_name = "profiles/profile_item_form.html"

    def form_valid(self, form):
        form.instance.profile = get_object_or_404(Profile, user=self.request.user)
        upload = form.cleaned_data.get("highlight_upload")
        if upload:
            from media.models import MediaAsset
            form.instance.highlight_media = MediaAsset.objects.create(
                owner=self.request.user,
                file=upload,
                alt_text=f"Highlight for {form.instance.title}",
                mime_type=getattr(upload, "content_type", "") or "",
            )
        messages.success(self.request, "Achievement added.")
        response = super().form_valid(form)
        if form.cleaned_data.get("celebration_post"):
            from posts.models import Post
            Post.objects.create(
                author=self.request.user,
                body=f"Milestone achieved: {form.instance.title}",
                post_type=Post.PostType.ACHIEVEMENT,
                status=Post.Status.PUBLISHED,
                published_at=timezone.now(),
                visibility="public",
            )
        return response


class AchievementUpdateView(_OwnedProfileItemMixin, UpdateView):
    model = Achievement
    form_class = AchievementForm
    template_name = "profiles/profile_item_form.html"

    def form_valid(self, form):
        upload = form.cleaned_data.get("highlight_upload")
        if upload:
            from media.models import MediaAsset
            form.instance.highlight_media = MediaAsset.objects.create(
                owner=self.request.user,
                file=upload,
                alt_text=f"Highlight for {form.instance.title}",
                mime_type=getattr(upload, "content_type", "") or "",
            )
        messages.success(self.request, "Achievement updated.")
        return super().form_valid(form)


class AchievementDeleteView(_OwnedProfileItemMixin, DeleteView):
    model = Achievement
    template_name = "profiles/profile_item_confirm_delete.html"

    def form_valid(self, form):
        messages.success(self.request, "Achievement deleted.")
        return super().form_valid(form)


class QualificationCreateView(_OwnedProfileItemMixin, CreateView):
    model = Qualification
    form_class = QualificationForm
    template_name = "profiles/profile_item_form.html"

    def form_valid(self, form):
        form.instance.profile = get_object_or_404(Profile, user=self.request.user)
        upload = form.cleaned_data.get("certificate_upload")
        if upload:
            from media.models import MediaAsset
            form.instance.certificate_asset = MediaAsset.objects.create(
                owner=self.request.user,
                file=upload,
                alt_text=f"Certificate for {form.instance.name}",
                mime_type=getattr(upload, "content_type", "") or "",
            )
        messages.success(self.request, "Qualification added.")
        return super().form_valid(form)


class QualificationUpdateView(_OwnedProfileItemMixin, UpdateView):
    model = Qualification
    form_class = QualificationForm
    template_name = "profiles/profile_item_form.html"

    def form_valid(self, form):
        upload = form.cleaned_data.get("certificate_upload")
        if upload:
            from media.models import MediaAsset
            form.instance.certificate_asset = MediaAsset.objects.create(
                owner=self.request.user,
                file=upload,
                alt_text=f"Certificate for {form.instance.name}",
                mime_type=getattr(upload, "content_type", "") or "",
            )
        messages.success(self.request, "Qualification updated.")
        return super().form_valid(form)


class QualificationDeleteView(_OwnedProfileItemMixin, DeleteView):
    model = Qualification
    template_name = "profiles/profile_item_confirm_delete.html"

    def form_valid(self, form):
        messages.success(self.request, "Qualification deleted.")
        return super().form_valid(form)


class SpecializationCreateView(_OwnedProfileItemMixin, CreateView):
    model = Specialization
    form_class = SpecializationForm
    template_name = "profiles/profile_item_form.html"

    def form_valid(self, form):
        form.instance.profile = get_object_or_404(Profile, user=self.request.user)
        messages.success(self.request, "Specialization added.")
        return super().form_valid(form)


class SpecializationUpdateView(_OwnedProfileItemMixin, UpdateView):
    model = Specialization
    form_class = SpecializationForm
    template_name = "profiles/profile_item_form.html"

    def form_valid(self, form):
        messages.success(self.request, "Specialization updated.")
        return super().form_valid(form)


class SpecializationDeleteView(_OwnedProfileItemMixin, DeleteView):
    model = Specialization
    template_name = "profiles/profile_item_confirm_delete.html"

    def form_valid(self, form):
        messages.success(self.request, "Specialization deleted.")
        return super().form_valid(form)


# ── My Stuff ────────────────────────────────────────────────────────────────

def _my_stuff_items(queryset, limit=5):
    items = []
    for obj in queryset[:limit]:
        url = None
        get_url = getattr(obj, "get_absolute_url", None)
        if callable(get_url):
            try:
                url = get_url()
            except Exception:
                url = None
        items.append({"label": str(obj), "url": url})
    return items


def _my_stuff_section(title, queryset, url_name=None):
    from django.urls import NoReverseMatch, reverse

    url = None
    if url_name:
        try:
            url = reverse(url_name)
        except NoReverseMatch:
            url = None
    return {
        "title": title,
        "count": queryset.count(),
        "url": url,
        "items": _my_stuff_items(queryset),
    }


def _my_stuff_sections(user):
    """Aggregate resources the user owns or manages across apps."""
    from django.db.models import Q

    from bookings.models import Booking, Service
    from coaching.models import CoachingRelationship
    from events.models import Event
    from payments.models import Payment, Subscription
    from posts.models import Post
    from shop.models import Order, Product
    from teams.models import Team, TeamMembership
    from videos.models import LiveStream, Video

    return [
        _my_stuff_section(
            "My posts",
            Post.objects.filter(author=user).order_by("-updated_at"),
            "posts:content_studio",
        ),
        _my_stuff_section(
            "My videos",
            Video.objects.filter(uploader=user).order_by("-created_at"),
            "videos:video_list",
        ),
        _my_stuff_section(
            "My livestreams",
            LiveStream.objects.filter(host=user).order_by("-scheduled_at"),
            "videos:livestream_list",
        ),
        _my_stuff_section(
            "Events I organize",
            Event.objects.filter(organizer=user).order_by("-starts_at"),
            "events:event_manage",
        ),
        _my_stuff_section(
            "Teams I manage",
            Team.objects.filter(manager=user).order_by("name"),
            "teams:team_manage",
        ),
        _my_stuff_section(
            "My teams",
            TeamMembership.objects.filter(
                user=user, status=TeamMembership.Status.ACTIVE
            ).select_related("team").order_by("team__name"),
            "teams:team_list",
        ),
        _my_stuff_section(
            "Products I sell",
            Product.objects.filter(seller=user).order_by("-created_at"),
            "shop:product_list",
        ),
        _my_stuff_section(
            "My orders",
            Order.objects.filter(buyer=user).order_by("-created_at"),
            "shop:order_list",
        ),
        _my_stuff_section(
            "My bookings",
            Booking.objects.filter(owner=user).order_by("-starts_at"),
            "bookings:booking_list",
        ),
        _my_stuff_section(
            "Sessions I provide",
            Service.objects.filter(owner=user).order_by("name"),
            "bookings:provider_bookings",
        ),
        _my_stuff_section(
            "My subscriptions",
            Subscription.objects.filter(subscriber=user).order_by("-created_at"),
            "payments:subscription_list",
        ),
        _my_stuff_section(
            "Payments received",
            Payment.objects.filter(
                payee=user, status=Payment.Status.PAID
            ).order_by("-created_at"),
            "payments:payment_list",
        ),
        _my_stuff_section(
            "Coaching relationships",
            CoachingRelationship.objects.filter(
                Q(coach=user) | Q(client=user)
            ).select_related("coach", "client").order_by("-updated_at"),
            "coaching:coachingrelationship_list",
        ),
    ]


class MyStuffView(LoginRequiredMixin, TemplateView):
    template_name = "profiles/my_stuff.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["sections"] = _my_stuff_sections(self.request.user)
        return context
