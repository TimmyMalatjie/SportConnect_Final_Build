from math import asin, cos, radians, sin, sqrt
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Avg, Count, Q
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from .forms import (
    CityForm,
    LocationMapFilterForm,
    ProvinceForm,
    RouteFilterForm,
    RouteForm,
    SafetyRatingForm,
    SuburbForm,
    VenueFilterForm,
    VenueForm,
)
from .models import City, Province, Route, Suburb, Venue, VenueCheckIn, WeatherSnapshot
from .services import (
    create_route_safety_rating,
    create_venue_checkin,
    delete_route,
    upsert_safety_rating,
)


class StaffRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class ProvinceListView(ListView):
    model = Province
    paginate_by = 20


class ProvinceDetailView(DetailView):
    model = Province

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        province = self.object
        context["cities"] = province.cities.select_related("province").order_by("name")
        context["communities"] = province.communities.filter(
            community_type="hub"
        ).select_related("city", "suburb").order_by("name")
        context["venues"] = Venue.objects.filter(
            suburb__city__province=province
        ).select_related("suburb__city").order_by("name")
        return context


class ProvinceCreateView(StaffRequiredMixin, CreateView):
    model = Province
    form_class = ProvinceForm
    success_url = reverse_lazy("locations:province_list")


class ProvinceUpdateView(StaffRequiredMixin, UpdateView):
    model = Province
    form_class = ProvinceForm
    success_url = reverse_lazy("locations:province_list")


class ProvinceDeleteView(StaffRequiredMixin, DeleteView):
    model = Province
    success_url = reverse_lazy("locations:province_list")


province_list = ProvinceListView.as_view()
province_detail = ProvinceDetailView.as_view()
province_create = ProvinceCreateView.as_view()
province_update = ProvinceUpdateView.as_view()
province_delete = ProvinceDeleteView.as_view()


class CityListView(ListView):
    model = City
    paginate_by = 20


class CityDetailView(DetailView):
    model = City

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        city = self.object
        context["suburbs"] = city.suburbs.order_by("name")
        context["communities"] = city.communities.filter(
            community_type="hub"
        ).select_related("province", "suburb").order_by("name")
        context["venues"] = Venue.objects.filter(
            suburb__city=city
        ).select_related("suburb").order_by("name")
        return context


class CityCreateView(StaffRequiredMixin, CreateView):
    model = City
    form_class = CityForm
    success_url = reverse_lazy("locations:city_list")


class CityUpdateView(StaffRequiredMixin, UpdateView):
    model = City
    form_class = CityForm
    success_url = reverse_lazy("locations:city_list")


class CityDeleteView(StaffRequiredMixin, DeleteView):
    model = City
    success_url = reverse_lazy("locations:city_list")


city_list = CityListView.as_view()
city_detail = CityDetailView.as_view()
city_create = CityCreateView.as_view()
city_update = CityUpdateView.as_view()
city_delete = CityDeleteView.as_view()


def _distance_km(latitude, longitude, target_latitude, target_longitude):
    lat1, lon1, lat2, lon2 = map(
        radians,
        (float(latitude), float(longitude), float(target_latitude), float(target_longitude)),
    )
    latitude_delta = lat2 - lat1
    longitude_delta = lon2 - lon1
    value = (
        sin(latitude_delta / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(longitude_delta / 2) ** 2
    )
    return 6371 * 2 * asin(sqrt(min(1, value)))


def _search_location_terms(queryset, fields, terms):
    if not terms:
        return queryset
    criteria = Q()
    for term in terms:
        for field in fields:
            criteria |= Q(**{f"{field}__icontains": term})
    return queryset.filter(criteria)


class MapExplorerView(TemplateView):
    template_name = "locations/map_explorer.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from events.models import Event
        from posts.models import Post

        form = LocationMapFilterForm(self.request.GET or None)
        context["form"] = form
        context["map_items"] = []
        context["map_points"] = []
        context["nearby_profiles"] = []
        context["google_maps_api_key"] = settings.GOOGLE_MAPS_API_KEY

        if not form.is_valid():
            return context

        data = form.cleaned_data
        terms = []
        for field in ("location", "city", "suburb"):
            value = data.get(field)
            if not value:
                continue
            terms.append(value.name if hasattr(value, "name") else value.strip())
        latitude = data.get("latitude")
        longitude = data.get("longitude")
        radius = (
            float(data.get("radius_km") or 10)
            if latitude is not None
            else None
        )
        selected_kind = data.get("kind") or LocationMapFilterForm.Kind.ALL
        facility_type = data.get("facility_type")
        map_items = []

        def add_item(kind, obj, title, description, item_latitude, item_longitude, place, url, venue=None, path_points=None):
            if item_latitude is None or item_longitude is None:
                return
            distance = None
            if radius is not None:
                distance = _distance_km(
                    latitude, longitude, item_latitude, item_longitude
                )
                if distance > radius:
                    return
            weather = None
            if venue:
                snapshots = venue.weather_snapshots.all()
                weather = snapshots[0] if snapshots else None
            safety_rating = getattr(obj, "average_safety_rating", None)
            map_items.append(
                {
                    "kind": kind,
                    "title": title,
                    "description": description,
                    "latitude": float(item_latitude),
                    "longitude": float(item_longitude),
                    "place": place,
                    "url": url,
                    "distance_km": round(distance, 1) if distance is not None else None,
                    "weather": weather,
                    "safety_rating": safety_rating,
                    "path_points": path_points or [],
                }
            )

        if selected_kind in (LocationMapFilterForm.Kind.ALL, LocationMapFilterForm.Kind.VENUES):
            venues = Venue.objects.select_related("suburb__city").prefetch_related(
                Prefetch(
                    "weather_snapshots",
                    queryset=WeatherSnapshot.objects.order_by("-recorded_at"),
                )
            )
            venues = _search_location_terms(
                venues,
                ("name", "place_name", "address", "suburb__name", "suburb__city__name"),
                terms,
            )
            if facility_type:
                venues = venues.filter(venue_type=facility_type)
            if radius is not None:
                from core.geo import geo_radius_prefilter

                venues = geo_radius_prefilter(
                    venues, latitude, longitude, radius
                )
            for venue in venues[:300]:
                add_item(
                    "Facility",
                    venue,
                    venue.name,
                    venue.address,
                    venue.latitude,
                    venue.longitude,
                    venue.place_name or venue.suburb.name,
                    venue.get_absolute_url(),
                    venue=venue,
                )

        if selected_kind in (LocationMapFilterForm.Kind.ALL, LocationMapFilterForm.Kind.ROUTES):
            routes = Route.objects.select_related("owner").annotate(
                average_safety_rating=Avg("safety_ratings__rating")
            )
            routes = _search_location_terms(
                routes, ("name", "place_name", "description"), terms
            )
            if radius is not None:
                from core.geo import geo_radius_prefilter

                routes = geo_radius_prefilter(
                    routes, latitude, longitude, radius
                )
            for route in routes[:300]:
                add_item(
                    "Route",
                    route,
                    route.name,
                    route.description,
                    route.latitude,
                    route.longitude,
                    route.place_name,
                    route.get_absolute_url(),
                    path_points=route.path_points or [],
                )

        if selected_kind in (LocationMapFilterForm.Kind.ALL, LocationMapFilterForm.Kind.EVENTS):
            events = Event.objects.filter(status=Event.Status.PUBLISHED).select_related(
                "venue__suburb__city", "organizer"
            ).prefetch_related(
                Prefetch(
                    "venue__weather_snapshots",
                    queryset=WeatherSnapshot.objects.order_by("-recorded_at"),
                )
            )
            if self.request.user.is_authenticated:
                events = events.visible_to(self.request.user)
            else:
                events = events.filter(visibility=Event.Visibility.PUBLIC)
            events = _search_location_terms(
                events,
                (
                    "title",
                    "summary",
                    "place_name",
                    "venue__name",
                    "venue__suburb__name",
                    "venue__suburb__city__name",
                ),
                terms,
            )
            if radius is not None:
                from core.geo import geo_radius_q

                events = events.filter(
                    geo_radius_q(latitude, longitude, radius)
                    | geo_radius_q(
                        latitude, longitude, radius,
                        lat_field="venue__latitude",
                        lng_field="venue__longitude",
                    )
                )
            for event in events[:300]:
                event_latitude = event.latitude
                event_longitude = event.longitude
                if (
                    (event_latitude is None or event_longitude is None)
                    and event.venue_id
                ):
                    event_latitude = event.venue.latitude
                    event_longitude = event.venue.longitude
                add_item(
                    "Event",
                    event,
                    event.title,
                    event.summary,
                    event_latitude,
                    event_longitude,
                    event.place_name or (event.venue.place_name if event.venue_id else ""),
                    event.get_absolute_url(),
                    venue=event.venue,
                )

        if selected_kind in (LocationMapFilterForm.Kind.ALL, LocationMapFilterForm.Kind.POSTS):
            posts = Post.objects.published().select_related("author")
            if self.request.user.is_authenticated:
                posts = posts.visible_to(self.request.user)
            else:
                posts = posts.filter(visibility=Post.Visibility.PUBLIC)
            posts = _search_location_terms(
                posts,
                ("body", "place_name", "suburb__name", "suburb__city__name"),
                terms,
            )
            if radius is not None:
                from core.geo import geo_radius_prefilter

                posts = geo_radius_prefilter(
                    posts, latitude, longitude, radius
                )
            for post in posts.select_related("suburb")[:300]:
                add_item(
                    "Post",
                    post,
                    f"Post by {post.author.username}",
                    post.body[:160],
                    post.latitude,
                    post.longitude,
                    post.place_name or (post.suburb.name if post.suburb_id else ""),
                    post.get_absolute_url(),
                )

        if radius is not None:
            map_items.sort(key=lambda item: item["distance_km"])
        context["map_items"] = map_items
        context["map_points"] = [
            {
                "title": item["title"],
                "kind": item["kind"],
                "place": item["place"],
                "latitude": item["latitude"],
                "longitude": item["longitude"],
                "url": item["url"],
                "path_points": item["path_points"],
                "weather": (
                    f'{item["weather"].temperature_c}°C · {item["weather"].condition}'
                    if item["weather"]
                    else ""
                ),
                "weather_alert": (
                    item["weather"].alerts[0].get("title", "")
                    if item["weather"] and item["weather"].alerts
                    else ""
                ),
                "safety_rating": item["safety_rating"],
            }
            for item in map_items
        ]

        if terms:
            from profiles.models import Profile

            location_query = Q()
            for term in terms:
                location_query |= Q(location__icontains=term)
            profiles = Profile.objects.filter(
                location_query,
                user__privacy_setting__visibility="public",
                user__privacy_setting__location_sharing="approximate",
            ).select_related("user", "user__privacy_setting")
            if self.request.user.is_authenticated:
                profiles = profiles.exclude(user=self.request.user)
            profiles = profiles.order_by("user__username")[:200]
            nearby_profiles = []
            for profile in profiles:
                privacy = profile.user.privacy_setting
                categories = privacy.content_visibility_categories or {}
                if (
                    "location" in (privacy.hidden_profile_sections or [])
                    or categories.get("location") != "public"
                    or not profile.location
                ):
                    continue
                nearby_profiles.append(profile)
            context["nearby_profiles"] = nearby_profiles[:20]

        center = (
            f"{latitude},{longitude}"
            if latitude is not None
            else ", ".join(terms) or "South Africa"
        )
        context["map_center"] = center
        context["weather_center"] = (
            {"latitude": str(latitude), "longitude": str(longitude)}
            if latitude is not None
            else None
        )
        context["map_embed_url"] = (
            "https://maps.google.com/maps?"
            + urlencode({"q": center, "output": "embed"})
        )
        return context


map_explorer = MapExplorerView.as_view()


class SuburbListView(ListView):
    model = Suburb
    template_name = "locations/suburb_list.html"
    context_object_name = "suburbs"
    paginate_by = 60

    def get_queryset(self):
        queryset = Suburb.objects.select_related("city", "city__province").order_by(
            "city__name", "name"
        )
        q = self.request.GET.get("q", "").strip()
        if q:
            queryset = queryset.filter(Q(name__icontains=q) | Q(city__name__icontains=q))
        city_id = self.request.GET.get("city", "")
        if city_id:
            queryset = queryset.filter(city_id=city_id)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cities"] = City.objects.order_by("name")
        return context


suburb_list = SuburbListView.as_view()


class SuburbDetailView(DetailView):
    model = Suburb

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        suburb = self.object
        context["venues"] = suburb.venues.order_by("name")
        context["communities"] = suburb.communities.filter(
            community_type="hub"
        ).select_related("city", "province").order_by("name")
        context["area_safety_ratings"] = suburb.safety_ratings.select_related(
            "user"
        )
        context["average_area_safety"] = suburb.safety_ratings.aggregate(
            average=Avg("rating")
        )["average"]
        user_rating = (
            suburb.safety_ratings.filter(user=self.request.user).first()
            if self.request.user.is_authenticated
            else None
        )
        context["area_safety_form"] = SafetyRatingForm(instance=user_rating)
        context["has_area_safety_rating"] = user_rating is not None
        return context


suburb_detail = SuburbDetailView.as_view()


class SuburbCreateView(StaffRequiredMixin, CreateView):
    model = Suburb
    form_class = SuburbForm
    template_name = "locations/suburb_form.html"

    def get_initial(self):
        initial = super().get_initial()
        city_id = self.request.GET.get("city")
        if city_id:
            initial["city"] = city_id
        return initial

    def get_success_url(self):
        return reverse("locations:suburb_detail", kwargs={"pk": self.object.pk})


class SuburbUpdateView(StaffRequiredMixin, UpdateView):
    model = Suburb
    form_class = SuburbForm
    template_name = "locations/suburb_form.html"

    def get_success_url(self):
        return reverse("locations:suburb_detail", kwargs={"pk": self.object.pk})


class SuburbDeleteView(StaffRequiredMixin, DeleteView):
    model = Suburb
    template_name = "locations/suburb_confirm_delete.html"

    def get_success_url(self):
        return reverse("locations:city_detail", kwargs={"pk": self.object.city_id})


suburb_create = SuburbCreateView.as_view()
suburb_update = SuburbUpdateView.as_view()
suburb_delete = SuburbDeleteView.as_view()


class RouteListView(ListView):
    model = Route
    paginate_by = 20

    def get_queryset(self):
        queryset = Route.objects.select_related("owner").annotate(
            average_safety_rating=Avg("safety_ratings__rating"),
            safety_rating_count=Count("safety_ratings"),
        )
        self.filter_form = RouteFilterForm(self.request.GET or None)
        if self.filter_form.is_valid():
            search = self.filter_form.cleaned_data["search"].strip()
            location = self.filter_form.cleaned_data["location"].strip()
            if search:
                queryset = queryset.filter(
                    Q(name__icontains=search) | Q(description__icontains=search)
                )
            if location:
                queryset = queryset.filter(
                    Q(place_name__icontains=location)
                    | Q(name__icontains=location)
                )
        return queryset.order_by("-safety_rating_count", "-average_safety_rating", "name")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class RouteDetailView(DetailView):
    model = Route

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        route = self.object
        context["safety_ratings"] = route.safety_ratings.select_related("user").order_by("-created_at")
        context["average_safety_rating"] = route.safety_ratings.aggregate(
            average=Avg("rating")
        )["average"]
        user_rating = (
            route.safety_ratings.filter(user=self.request.user).first()
            if self.request.user.is_authenticated
            else None
        )
        context["safety_rating_form"] = SafetyRatingForm(instance=user_rating)
        context["can_edit"] = (
            self.request.user.is_authenticated
            and (self.request.user == route.owner or self.request.user.is_staff)
        )
        context["has_safety_rating"] = user_rating is not None
        context["google_maps_api_key"] = settings.GOOGLE_MAPS_API_KEY
        context["path_points"] = route.path_points or []
        return context


route_list = RouteListView.as_view()
route_detail = RouteDetailView.as_view()


class RouteCreateView(LoginRequiredMixin, CreateView):
    model = Route
    form_class = RouteForm
    template_name = "locations/route_form.html"

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, "Training route added.")
        return super().form_valid(form)


class RouteUpdateView(LoginRequiredMixin, UpdateView):
    model = Route
    form_class = RouteForm
    template_name = "locations/route_form.html"

    def get_queryset(self):
        if self.request.user.is_staff:
            return Route.objects.all()
        return Route.objects.filter(owner=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Training route updated.")
        return super().form_valid(form)


class RouteDeleteView(LoginRequiredMixin, DeleteView):
    model = Route
    template_name = "locations/route_confirm_delete.html"
    success_url = reverse_lazy("locations:route_list")

    def get_queryset(self):
        if self.request.user.is_staff:
            return Route.objects.all()
        return Route.objects.filter(owner=self.request.user)

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        delete_route(self.object)
        messages.success(request, "Training route deleted.")
        return redirect(self.get_success_url())


route_delete = RouteDeleteView.as_view()


@login_required
@require_POST
def route_safety_rating(request, slug):
    route = get_object_or_404(Route, slug=slug)
    form = SafetyRatingForm(request.POST)
    if form.is_valid():
        create_route_safety_rating(
            route,
            request.user,
            form.cleaned_data["rating"],
            form.cleaned_data["comment"],
        )
        messages.success(request, "Route safety rating saved.")
    else:
        messages.error(request, "Choose a safety rating from 1 to 5.")
    return redirect(route.get_absolute_url())


@login_required
@require_POST
def area_safety_rating(request, pk):
    suburb = get_object_or_404(Suburb, pk=pk)
    form = SafetyRatingForm(request.POST)
    if form.is_valid():
        upsert_safety_rating(
            suburb,
            request.user,
            form.cleaned_data["rating"],
            form.cleaned_data["comment"],
        )
        messages.success(request, "Neighborhood safety rating saved.")
    else:
        messages.error(request, "Choose a safety rating from 1 to 5.")
    return redirect("locations:suburb_detail", pk=suburb.pk)


class VenueListView(ListView):
    model = Venue
    paginate_by = 20

    def get_queryset(self):
        queryset = Venue.objects.select_related("suburb__city").annotate(
            checkin_count=Count("checkins")
        )
        self.filter_form = VenueFilterForm(self.request.GET or None)
        if self.filter_form.is_valid():
            search = self.filter_form.cleaned_data["search"].strip()
            location = self.filter_form.cleaned_data["location"].strip()
            suburb = self.filter_form.cleaned_data["suburb"]
            venue_type = self.filter_form.cleaned_data["venue_type"]
            if search:
                queryset = queryset.filter(
                    Q(name__icontains=search)
                    | Q(address__icontains=search)
                    | Q(place_name__icontains=search)
                )
            if location:
                queryset = queryset.filter(
                    Q(suburb__name__icontains=location)
                    | Q(suburb__city__name__icontains=location)
                    | Q(place_name__icontains=location)
                )
            if suburb:
                queryset = queryset.filter(suburb=suburb)
            if venue_type:
                queryset = queryset.filter(venue_type=venue_type)
        return queryset.order_by("name")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class VenueDetailView(DetailView):
    model = Venue

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        venue = self.object
        context["weather_snapshot"] = venue.weather_snapshots.first()
        context["checkin_count"] = venue.checkins.count()
        context["has_checked_in"] = (
            self.request.user.is_authenticated
            and venue.checkins.filter(user=self.request.user).exists()
        )
        context["communities"] = venue.communities.filter(
            community_type="hub"
        ).select_related("province", "city", "suburb").order_by("name")
        context["routes"] = Route.objects.filter(
            place_name__icontains=venue.name
        ).order_by("name")
        from django.contrib.contenttypes.models import ContentType
        from reputation.models import Review
        venue_content_type = ContentType.objects.get_for_model(Venue)
        context["reviews"] = Review.objects.filter(
            content_type=venue_content_type,
            object_id=venue.pk,
            is_published=True,
        ).select_related("reviewer").order_by("-created_at")
        return context


class VenueCreateView(StaffRequiredMixin, CreateView):
    model = Venue
    form_class = VenueForm
    success_url = reverse_lazy("locations:venue_list")


class VenueUpdateView(StaffRequiredMixin, UpdateView):
    model = Venue
    form_class = VenueForm
    success_url = reverse_lazy("locations:venue_list")


class VenueDeleteView(StaffRequiredMixin, DeleteView):
    model = Venue
    success_url = reverse_lazy("locations:venue_list")


venue_list = VenueListView.as_view()
venue_detail = VenueDetailView.as_view()
venue_create = VenueCreateView.as_view()
venue_update = VenueUpdateView.as_view()
venue_delete = VenueDeleteView.as_view()


@login_required
@require_POST
def venue_checkin(request, pk):
    venue = get_object_or_404(Venue, pk=pk)
    create_venue_checkin(request.user, venue)
    messages.success(request, f"Checked in at {venue.name}.")
    return redirect(venue.get_absolute_url())
