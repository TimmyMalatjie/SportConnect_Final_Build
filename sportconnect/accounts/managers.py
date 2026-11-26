from django.contrib.auth.models import UserManager as DjangoUserManager
from django.utils import timezone


class UserManager(DjangoUserManager):
    """Accounts created programmatically (tests, scripts, createsuperuser)
    are provisioned as already-onboarded; only the web signup form leaves
    ``onboarding_completed_at`` NULL so the wizard gate applies."""

    def create_user(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("onboarding_completed_at", timezone.now())
        return super().create_user(
            username, email=email, password=password, **extra_fields
        )

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("onboarding_completed_at", timezone.now())
        return super().create_superuser(
            username, email=email, password=password, **extra_fields
        )
