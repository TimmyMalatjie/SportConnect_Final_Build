from django import forms

from .models import Community, CommunityAnnouncement, CommunityResource, CommunityTrainingPlan, DiscussionReply, DiscussionThread


class CommunityForm(forms.ModelForm):
    class Meta:
        model = Community
        fields = [
            "name",
            "community_type",
            "join_policy",
            "description",
            "visibility",
            "sport",
            "interests",
            "province",
            "city",
            "suburb",
            "venue",
            "place_name",
            "latitude",
            "longitude",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "community_type": forms.Select(attrs={"class": "sc-input"}),
            "join_policy": forms.Select(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "interests": forms.SelectMultiple(attrs={"class": "sc-input", "size": 6}),
            "province": forms.Select(attrs={"class": "sc-input"}),
            "city": forms.Select(attrs={"class": "sc-input"}),
            "suburb": forms.Select(attrs={"class": "sc-input"}),
            "venue": forms.Select(attrs={"class": "sc-input"}),
            "place_name": forms.TextInput(attrs={"class": "sc-input"}),
            "latitude": forms.NumberInput(attrs={"class": "sc-input", "step": "any"}),
            "longitude": forms.NumberInput(attrs={"class": "sc-input", "step": "any"}),
        }


class CommunityFilterForm(forms.Form):
    q = forms.CharField(
        required=False, label="",
        widget=forms.TextInput(attrs={"placeholder": "Search communities…", "class": "sc-input"}),
    )
    community_type = forms.ChoiceField(
        required=False,
        choices=[("" , "All types")] + list(Community.CommunityType.choices),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    sport = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All sports",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    interest = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All interests",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    join_policy = forms.ChoiceField(
        required=False,
        choices=[("" , "Any membership")] + list(Community.JoinPolicy.choices),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    province = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All provinces",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    city = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All cities",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    suburb = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All suburbs",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    venue = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All venues",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from taxonomy.models import Interest, Sport
        from locations.models import City, Province, Suburb, Venue
        self.fields["sport"].queryset = Sport.objects.order_by("name")
        self.fields["interest"].queryset = Interest.objects.order_by("category", "name")
        self.fields["province"].queryset = Province.objects.order_by("name")
        self.fields["city"].queryset = City.objects.select_related("province").order_by("province__name", "name")
        self.fields["suburb"].queryset = Suburb.objects.select_related("city").order_by("city__name", "name")
        self.fields["venue"].queryset = Venue.objects.select_related("suburb").order_by("name")


class CommunityAnnouncementForm(forms.ModelForm):
    class Meta:
        model = CommunityAnnouncement
        fields = ["title", "body", "is_pinned"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "body": forms.Textarea(attrs={"rows": 5, "class": "sc-input"}),
        }


class DiscussionThreadForm(forms.ModelForm):
    class Meta:
        model = DiscussionThread
        fields = ["title", "body"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input", "placeholder": "Thread title"}),
            "body": forms.Textarea(attrs={"rows": 5, "class": "sc-input", "placeholder": "Start the discussion…"}),
        }


class DiscussionReplyForm(forms.ModelForm):
    class Meta:
        model = DiscussionReply
        fields = ["body"]
        widgets = {
            "body": forms.Textarea(attrs={"rows": 3, "class": "sc-input", "placeholder": "Write a reply…"}),
        }


class CommunityResourceForm(forms.ModelForm):
    class Meta:
        model = CommunityResource
        fields = ["title", "url", "media", "description"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "url": forms.URLInput(attrs={"class": "sc-input", "placeholder": "https://…"}),
            "media": forms.Select(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
        }


class CommunityTrainingPlanForm(forms.ModelForm):
    class Meta:
        model = CommunityTrainingPlan
        fields = ["training_plan", "description"]
        widgets = {
            "training_plan": forms.Select(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
        }

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from training.models import TrainingPlan
        self.fields["training_plan"].queryset = TrainingPlan.objects.filter(
            profile__user=user
        )
