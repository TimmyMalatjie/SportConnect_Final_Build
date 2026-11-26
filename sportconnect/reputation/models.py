from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from core.models import TimeStampedModel


class Endorsement(TimeStampedModel):
    class Skill(models.TextChoices):
        COACHING = "coaching", "Coaching"
        TRAINING = "training", "Training"
        OFFICIATING = "officiating", "Officiating"
        VOLUNTEERING = "volunteering", "Volunteering"
        MENTORSHIP = "mentorship", "Mentorship"
        LEADERSHIP = "leadership", "Leadership"
        SPEED = "speed", "Speed"
        STRENGTH = "strength", "Strength"
        ENDURANCE = "endurance", "Endurance"
        TECHNIQUE = "technique", "Technique"
        RELIABILITY = "reliability", "Reliability"
        MOTIVATIONAL = "motivational", "Motivational"
        SUPPORTIVE = "supportive", "Supportive"
        DEDICATED = "dedicated", "Dedicated"
        SPORTS_MASSAGE = "sports_massage", "Sports massage"
        NUTRITION_PLANNING = "nutrition_planning", "Nutrition planning"
        INJURY_REHABILITATION = "injury_rehabilitation", "Injury rehabilitation"

    endorser = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="endorsements_given",
    )
    endorsee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="endorsements_received",
    )
    skill = models.CharField(max_length=30, choices=Skill.choices)
    comment = models.TextField(blank=True)
    category = models.CharField(
        max_length=30,
        choices=[
            ("athletic", "Athletic skill"),
            ("professional", "Professional quality"),
            ("personal", "Personal attribute"),
            ("specialized", "Specialized skill"),
        ],
        default="athletic",
    )
    mutual_visible = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["endorser", "endorsee", "skill"], name="uniq_endorsement")
        ]

    def __str__(self):
        return f"{self.endorser} -> {self.endorsee} ({self.skill})"


class Review(TimeStampedModel):
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews_written"
    )
    reviewee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews_received"
    )
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    target = GenericForeignKey("content_type", "object_id")
    rating = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=150, blank=True)
    body = models.TextField()
    is_published = models.BooleanField(default=True)
    is_verified = models.BooleanField(default=False)
    verification_kind = models.CharField(
        max_length=30,
        choices=[
            ("purchase", "Verified purchase"),
            ("participation", "Verified participation"),
            ("booking", "Verified booking"),
            ("professional", "Verified professional"),
        ],
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["reviewer", "reviewee"], name="uniq_review_pair")
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reviewer} rated {self.reviewee} {self.rating}"


class ReviewResponse(TimeStampedModel):
    review = models.OneToOneField(Review, on_delete=models.CASCADE, related_name="response")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="review_responses"
    )
    body = models.TextField()

    def __str__(self):
        return f"Response to review {self.review_id}"


class Testimonial(TimeStampedModel):
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="testimonials"
    )
    subject = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="testimonials_received",
    )
    body = models.TextField()
    is_public = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Testimonial by {self.author} for {self.subject}"


class ReputationScore(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reputation_score"
    )
    score = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    review_count = models.PositiveIntegerField(default=0)
    endorsement_count = models.PositiveIntegerField(default=0)
    last_calculated_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user}: {self.score}"
