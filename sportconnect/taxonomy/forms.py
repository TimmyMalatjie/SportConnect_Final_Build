"""
Taxonomy forms module.

Forms for Sport, Interest, UserInterest, and Hashtag models.
"""

from django import forms

from taxonomy.models import Sport, Interest, UserInterest, Hashtag


class SportForm(forms.ModelForm):
    """Form for creating and updating Sport objects."""
    
    class Meta:
        model = Sport
        fields = ["name", "description", "is_adaptive"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Sport name",
                "maxlength": "100",
            }),
            "description": forms.Textarea(attrs={
                "class": "sc-input",
                "placeholder": "Sport description",
                "rows": 4,
            }),
        }


class SportFilterForm(forms.Form):
    """Form for filtering Sports in list views."""
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "Search sports...",
        })
    )


class InterestForm(forms.ModelForm):
    """Form for creating and updating Interest objects."""
    
    class Meta:
        model = Interest
        fields = ["name", "category", "description"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Interest name",
                "maxlength": "100",
            }),
            "category": forms.Select(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={
                "class": "sc-input",
                "placeholder": "Interest description",
                "rows": 4,
            }),
        }


class InterestFilterForm(forms.Form):
    """Form for filtering Interests in list views."""
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "Search interests...",
        })
    )
    category = forms.ChoiceField(
        required=False,
        choices=[("", "All categories")] + list(Interest.Category.choices),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )


class UserInterestForm(forms.ModelForm):
    """Form for adding interests to a user profile."""
    
    class Meta:
        model = UserInterest
        fields = ["interest", "sport"]
        widgets = {
            "interest": forms.Select(attrs={
                "class": "sc-input",
            }),
            "sport": forms.Select(attrs={
                "class": "sc-input",
            }),
        }


class UserInterestCreateForm(forms.ModelForm):
    """Form for creating a new user interest."""
    
    class Meta:
        model = UserInterest
        fields = ["interest", "sport"]
        widgets = {
            "interest": forms.Select(attrs={
                "class": "sc-input",
                "required": True,
            }),
            "sport": forms.Select(attrs={
                "class": "sc-input",
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make sport optional but display nicely
        self.fields["sport"].required = False


class UserInterestFilterForm(forms.Form):
    """Form for filtering user interests."""
    
    sport = forms.ModelChoiceField(
        queryset=Sport.objects.all(),
        required=False,
        widget=forms.Select(attrs={
            "class": "sc-input",
        })
    )
    
    interest = forms.ModelChoiceField(
        queryset=Interest.objects.all(),
        required=False,
        widget=forms.Select(attrs={
            "class": "sc-input",
        })
    )


class HashtagForm(forms.ModelForm):
    """Form for creating and updating Hashtag objects."""
    
    class Meta:
        model = Hashtag
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "#hashtag_name",
                "maxlength": "100",
            }),
        }
    
    def clean_name(self):
        """Clean and normalize hashtag name."""
        name = self.cleaned_data.get("name", "").strip()
        # Remove leading # if present
        if name.startswith("#"):
            name = name[1:]
        
        # Ensure name is not empty
        if not name:
            raise forms.ValidationError("Hashtag name cannot be empty")
        
        return name


class HashtagFilterForm(forms.Form):
    """Form for filtering hashtags in list views."""
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "Search hashtags...",
        })
    )


class HashtagSearchForm(forms.Form):
    """Form for searching hashtags (simple search)."""
    
    query = forms.CharField(
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "Search hashtags...",
            "autocomplete": "off",
        })
    )
