"""
Media forms module.

Forms for MediaAsset, MediaRendition, and MediaProcessingJob models.
"""

from django import forms

from media.models import MediaAsset, MediaRendition, MediaProcessingJob


class MediaAssetForm(forms.ModelForm):
    """Form for creating and updating MediaAsset objects."""
    
    class Meta:
        model = MediaAsset
        fields = ["file", "alt_text"]
        widgets = {
            "file": forms.FileInput(attrs={
                "class": "sc-input",
                "accept": "image/*,video/*,audio/*,.pdf,.doc,.docx",
            }),
            "alt_text": forms.Textarea(attrs={
                "class": "sc-input",
                "placeholder": "Describe the content for accessibility",
                "rows": 3,
                "maxlength": "300",
            }),
        }


class MediaAssetUploadForm(forms.Form):
    """Form for uploading new media files."""
    
    file = forms.FileField(
        widget=forms.FileInput(attrs={
            "class": "sc-input",
            "accept": "image/*,video/*,audio/*,.pdf,.doc,.docx",
        })
    )
    
    alt_text = forms.CharField(
        required=False,
        max_length=300,
        widget=forms.Textarea(attrs={
            "class": "sc-input",
            "placeholder": "Describe the content for accessibility",
            "rows": 3,
        })
    )
    
    def clean_file(self):
        """Validate uploaded file."""
        file = self.cleaned_data.get("file")
        
        if file:
            # File size validation (default 50MB)
            max_size = 50 * 1024 * 1024  # 50MB
            if file.size > max_size:
                raise forms.ValidationError(
                    f"File size exceeds maximum allowed ({max_size / (1024*1024):.0f}MB)"
                )
        
        return file


class MediaAssetUpdateForm(forms.ModelForm):
    """Form for updating media asset metadata."""
    
    class Meta:
        model = MediaAsset
        fields = ["alt_text"]
        widgets = {
            "alt_text": forms.Textarea(attrs={
                "class": "sc-input",
                "placeholder": "Describe the content for accessibility",
                "rows": 3,
                "maxlength": "300",
            }),
        }


class MediaAssetFilterForm(forms.Form):
    """Form for filtering media assets."""
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "Search by alt text...",
        })
    )
    
    mime_type = forms.ChoiceField(
        required=False,
        choices=[
            ("", "All types"),
            ("image/", "Images"),
            ("video/", "Videos"),
            ("audio/", "Audio"),
            ("application/pdf", "PDFs"),
        ],
        widget=forms.Select(attrs={
            "class": "sc-input",
        })
    )


class MediaRenditionForm(forms.ModelForm):
    """Form for creating media renditions."""
    
    class Meta:
        model = MediaRendition
        fields = ["variant", "file", "width", "height"]
        widgets = {
            "variant": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "e.g., thumbnail, medium, large",
                "maxlength": "50",
            }),
            "file": forms.FileInput(attrs={
                "class": "sc-input",
                "accept": "image/*,video/*",
            }),
            "width": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Width in pixels",
                "min": "1",
            }),
            "height": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Height in pixels",
                "min": "1",
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["width"].required = False
        self.fields["height"].required = False


class MediaRenditionUpdateForm(forms.ModelForm):
    """Form for updating media rendition metadata."""
    
    class Meta:
        model = MediaRendition
        fields = ["width", "height"]
        widgets = {
            "width": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Width in pixels",
                "min": "1",
            }),
            "height": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Height in pixels",
                "min": "1",
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["width"].required = False
        self.fields["height"].required = False


class MediaProcessingJobForm(forms.ModelForm):
    """Form for creating media processing jobs."""
    
    class Meta:
        model = MediaProcessingJob
        fields = ["kind"]
        widgets = {
            "kind": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "e.g., thumbnail, transcode, optimize",
                "maxlength": "50",
            }),
        }


class MediaProcessingJobStatusForm(forms.Form):
    """Form for updating media processing job status."""
    
    STATUS_CHOICES = [
        ("uploaded", "Uploaded"),
        ("processing", "Processing"),
        ("ready", "Ready"),
        ("failed", "Failed"),
    ]
    
    status = forms.ChoiceField(
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={
            "class": "sc-input",
        })
    )
    
    error_message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "class": "sc-input",
            "placeholder": "Error message (if status is failed)",
            "rows": 3,
        })
    )


class BulkMediaAssetDeleteForm(forms.Form):
    """Form for deleting multiple media assets."""
    
    confirm = forms.BooleanField(
        required=True,
        widget=forms.CheckboxInput(attrs={
            "class": "sc-input",
        }),
        label="I understand this action cannot be undone"
    )


class MediaAssetSearchForm(forms.Form):
    """Form for searching media assets."""
    
    query = forms.CharField(
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "Search media by alt text...",
            "autocomplete": "off",
        })
    )
