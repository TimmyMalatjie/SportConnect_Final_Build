from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .recruitmentapplication import RecruitmentApplication
from .trialsession import TrialSession


class TrialInvitation(TimeStampedModel):
    application = models.ForeignKey(
        RecruitmentApplication, on_delete=models.CASCADE, related_name="invitations"
    )
    trial_session = models.ForeignKey(
        TrialSession, on_delete=models.CASCADE, related_name="invitations"
    )
    status = models.CharField(
        max_length=20,
        choices=[("invited", "Invited"), ("accepted", "Accepted"), ("declined", "Declined"), ("attended", "Attended"), ("no_show", "No show")],
        default="invited",
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="trial_invitations_sent",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["application", "trial_session"], name="uniq_invitation_application_session"
            )
        ]

    def __str__(self):
        return f"{self.application.applicant} @ {self.trial_session.title}"


