from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

from .legaldocument import LegalDocument


class LegalAcceptance(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="legal_acceptances",
    )
    document = models.ForeignKey(
        LegalDocument, on_delete=models.CASCADE, related_name="acceptances"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "document"], name="uniq_legalacceptance_user_doc"
            )
        ]

    def __str__(self):
        return f"{self.user} accepted {self.document}"
