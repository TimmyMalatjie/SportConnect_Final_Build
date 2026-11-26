"""
Reusable validation rules.
Function names follow the validate_<rule> pattern from Section 7.
"""
from django.core.exceptions import ValidationError
from django.utils import timezone

from .constants import MAX_BIO_LENGTH, MAX_IMAGE_UPLOAD_MB, MAX_VIDEO_UPLOAD_MB


def validate_not_past(value):
    """Raise ValidationError if the datetime is in the past."""
    if value and value < timezone.now():
        raise ValidationError("This date and time cannot be in the past.")


def validate_ends_after_starts(starts_at, ends_at):
    """Raise ValidationError if ends_at is not after starts_at."""
    if starts_at and ends_at and ends_at <= starts_at:
        raise ValidationError("End time must be after start time.")


def validate_bio_length(value):
    """Raise ValidationError if bio exceeds MAX_BIO_LENGTH."""
    if value and len(value) > MAX_BIO_LENGTH:
        raise ValidationError(f"Bio cannot exceed {MAX_BIO_LENGTH} characters.")


def validate_image_size(file):
    """Raise ValidationError if image file exceeds MAX_IMAGE_UPLOAD_MB."""
    limit = MAX_IMAGE_UPLOAD_MB * 1024 * 1024
    if file and hasattr(file, "size") and file.size > limit:
        raise ValidationError(f"Image must be smaller than {MAX_IMAGE_UPLOAD_MB} MB.")


def validate_video_size(file):
    """Raise ValidationError if video file exceeds MAX_VIDEO_UPLOAD_MB."""
    limit = MAX_VIDEO_UPLOAD_MB * 1024 * 1024
    if file and hasattr(file, "size") and file.size > limit:
        raise ValidationError(f"Video must be smaller than {MAX_VIDEO_UPLOAD_MB} MB.")


def validate_rating(value):
    """Raise ValidationError if rating is not between 1 and 5."""
    if value is not None and not (1 <= value <= 5):
        raise ValidationError("Rating must be between 1 and 5.")


def validate_positive_amount(value):
    """Raise ValidationError if a monetary amount is not positive."""
    if value is not None and value <= 0:
        raise ValidationError("Amount must be greater than zero.")


def validate_slug_chars(value):
    """Raise ValidationError if slug contains uppercase or spaces."""
    if value and (value != value.lower() or " " in value):
        raise ValidationError("Slug must be lowercase with no spaces.")


def validate_zar_currency(value):
    """Raise ValidationError if currency code is not a 3-letter ISO code."""
    if value and len(value) != 3:
        raise ValidationError("Currency code must be exactly 3 characters (e.g. ZAR).")


def validate_future_date(value):
    """Raise ValidationError if a date is not in the future."""
    if value and value < timezone.localdate():
        raise ValidationError("Date must be in the future.")


def validate_email_address(value):
    """Raise ValidationError if value is not a deliverable-looking email."""
    if not value:
        return
    import email_validator

    try:
        email_validator.validate_email(value, check_deliverability=False)
    except email_validator.EmailNotValidError as exc:
        raise ValidationError(str(exc)) from exc


def normalize_phone_number(value, region="ZA"):
    """Parse a phone number and return E.164, or None if unparseable."""
    import phonenumbers

    if not value:
        return None
    try:
        parsed = phonenumbers.parse(str(value), region)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def validate_phone_number(value, region="ZA"):
    """Raise ValidationError unless value parses to a valid phone number."""
    if not value:
        return
    if normalize_phone_number(value, region) is None:
        raise ValidationError("Enter a valid phone number (e.g. +27 82 123 4567).")
