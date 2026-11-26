from django import forms

from .models import FeedPreference, SavedSearch


class FeedFilterForm(forms.Form):
    """Lightweight filter bar shown at the top of the feed."""
    sport = forms.ModelChoiceField(
        queryset=None,  # set in __init__
        required=False,
        empty_label="All sports",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    interest = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label="All interests",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    content_type_filter = forms.ChoiceField(
        required=False,
        label="Content type",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    topic = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Topic"}),
    )
    suburb = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label="All areas",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from taxonomy.models import Interest, Sport
        from posts.models import Post
        from locations.models import Suburb
        self.fields["sport"].queryset = Sport.objects.order_by("name")
        self.fields["interest"].queryset = Interest.objects.order_by("category", "name")
        self.fields["suburb"].queryset = Suburb.objects.select_related(
            "city"
        ).order_by("name")
        self.fields["content_type_filter"].choices = [
            ("", "All types"),
        ] + list(Post.PostType.choices)

class SearchForm(forms.Form):
    CATEGORY_CHOICES = [
        ("", "All"),
        ("users", "People"),
        ("posts", "Posts"),
        ("communities", "Communities"),
        ("events", "Events"),
        ("hashtags", "Hashtags & Topics"),
        ("interests", "Interests"),
        ("performance", "Performance"),
    ]

    q = forms.CharField(
        max_length=300, label="",
        widget=forms.TextInput(attrs={"placeholder": "Search SportConnect…", "class": "sc-input", "autofocus": True}),
    )
    category = forms.ChoiceField(
        choices=CATEGORY_CHOICES, required=False, label="Category",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    sport = forms.CharField(
        max_length=100, required=False, label="Sport",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Running", "class": "sc-input"}),
    )
    interest = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label="Any interest",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    location = forms.CharField(
        max_length=150, required=False, label="Location",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Cape Town", "class": "sc-input"}),
    )
    metric_name = forms.CharField(
        max_length=100, required=False, label="Metric",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Marathon time", "class": "sc-input"}),
    )
    metric_op = forms.ChoiceField(
        choices=[("lte", "≤"), ("gte", "≥"), ("exact", "=")],
        required=False, label="",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    metric_value = forms.DecimalField(
        max_digits=10, decimal_places=3, required=False, label="Value",
        widget=forms.NumberInput(attrs={"placeholder": "e.g. 180", "class": "sc-input", "step": "any"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from taxonomy.models import Interest

        self.fields["interest"].queryset = Interest.objects.order_by(
            "category", "name"
        )


class SavedSearchForm(forms.ModelForm):
    """Saved search with structured filters matching the discovery search params.

    Filters are stored as JSON on ``SavedSearch.filters`` using the same keys
    as ``SearchForm`` (category, sport, interest, location, metric_*). Note:
    ``alert_enabled`` alerts still match on the ``query`` text only.
    """

    category = forms.ChoiceField(
        choices=SearchForm.CATEGORY_CHOICES,
        required=False,
        label="Category",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    sport = forms.CharField(
        max_length=100,
        required=False,
        label="Sport",
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "e.g. Running"}),
    )
    interest = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label="Any interest",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    location = forms.CharField(
        max_length=150,
        required=False,
        label="Location",
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "e.g. Cape Town"}),
    )
    metric_name = forms.CharField(
        max_length=100,
        required=False,
        label="Metric",
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "e.g. Marathon time"}),
    )
    metric_op = forms.ChoiceField(
        choices=[("", "—"), ("lte", "≤"), ("gte", "≥"), ("exact", "=")],
        required=False,
        label="",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    metric_value = forms.DecimalField(
        max_digits=10,
        decimal_places=3,
        required=False,
        label="Value",
        widget=forms.NumberInput(attrs={"class": "sc-input", "step": "any"}),
    )

    _FILTER_KEYS = (
        "category",
        "sport",
        "interest",
        "location",
        "metric_name",
        "metric_op",
        "metric_value",
    )

    class Meta:
        model = SavedSearch
        fields = ["name", "query", "alert_enabled"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from taxonomy.models import Interest

        self.fields["interest"].queryset = Interest.objects.order_by(
            "category", "name"
        )
        filters = self.instance.filters if self.instance and self.instance.pk else {}
        if isinstance(filters, dict):
            for key in self._FILTER_KEYS:
                if key == "interest" and filters.get("interest"):
                    self.fields[key].initial = filters["interest"]
                elif key in filters:
                    self.fields[key].initial = filters[key]

    def save(self, commit=True):
        instance = super().save(commit=False)
        filters = {}
        for key in self._FILTER_KEYS:
            value = self.cleaned_data.get(key)
            if key == "interest":
                if value:
                    filters["interest"] = value.pk
            elif value not in (None, ""):
                filters[key] = str(value)
        instance.filters = filters
        if commit:
            instance.save()
        return instance


class FeedPreferenceForm(forms.ModelForm):
    followed_topics = forms.CharField(
        required=False,
        label="Topics you follow",
        help_text="Comma-separated topics, for example running, cycling, nutrition",
        widget=forms.TextInput(attrs={"class": "sc-input"}),
    )
    class Meta:
        model = FeedPreference
        fields = [
            "interests_weight",
            "following_weight",
            "recency_weight",
            "default_sport",
            "default_content_type_filter",
            "suburb",
        ]
        widgets = {
            "interests_weight": forms.NumberInput(attrs={"class": "sc-input", "min": 0, "max": 100}),
            "following_weight": forms.NumberInput(attrs={"class": "sc-input", "min": 0, "max": 100}),
            "recency_weight": forms.NumberInput(attrs={"class": "sc-input", "min": 0, "max": 100}),
            "default_sport": forms.Select(attrs={"class": "sc-input"}),
            "default_content_type_filter": forms.Select(attrs={"class": "sc-input"}),
            "suburb": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from posts.models import Post
        if self.instance and self.instance.pk:
            self.fields["followed_topics"].initial = ", ".join(
                self.instance.followed_topics or []
            )
        self.fields["default_content_type_filter"] = forms.ChoiceField(
            choices=[("" , "All types")] + list(Post.PostType.choices),
            required=False,
            label="Default content type",
            widget=forms.Select(attrs={"class": "sc-input"}),
        )
        if self.instance and self.instance.pk:
            self.fields["default_content_type_filter"].initial = self.instance.default_content_type_filter

    def save(self, commit=True):
        preference = super().save(commit=False)
        preference.followed_topics = [
            value.strip()
            for value in self.cleaned_data.get("followed_topics", "").split(",")
            if value.strip()
        ]
        if commit:
            preference.save()
        return preference
