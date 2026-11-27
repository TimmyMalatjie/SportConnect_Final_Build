from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.models import TimeStampedModel, VisibilityModel
from jobs.managers import JobListingManager


class JobListing(TimeStampedModel, VisibilityModel):
    objects = JobListingManager()

    class ListingType(models.TextChoices):
        JOB = "job", "Job"
        GIG = "gig", "Gig"
        INTERNSHIP = "internship", "Internship"
        VOLUNTEER = "volunteer", "Volunteer"
        AMBASSADOR = "ambassador", "Ambassador"
        ATHLETE_CONTRACT = "athlete_contract", "Athlete contract"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        FILLED = "filled", "Filled"
        EXPIRED = "expired", "Expired"

    class WorkArrangement(models.TextChoices):
        IN_PERSON = "in_person", "In person"
        REMOTE = "remote", "Remote"
        HYBRID = "hybrid", "Hybrid"

    class ExperienceLevel(models.TextChoices):
        ENTRY = "entry", "Entry level"
        MID = "mid", "Mid level"
        SENIOR = "senior", "Senior"
        EXECUTIVE = "executive", "Executive"

    class CompanySize(models.TextChoices):
        SOLO = "solo", "Solo"
        SMALL = "small", "1–10"
        MEDIUM = "medium", "11–50"
        LARGE = "large", "51–200"
        ENTERPRISE = "enterprise", "200+"

    class EmployerType(models.TextChoices):
        CLUB = "club", "Club"
        ACADEMY = "academy", "Academy"
        SCHOOL = "school", "School"
        FEDERATION = "federation", "Federation"
        CORPORATE = "corporate", "Corporate"
        NONPROFIT = "nonprofit", "Non-profit"
        OTHER = "other", "Other"

    class CompensationStructure(models.TextChoices):
        SALARY = "salary", "Salary"
        HOURLY = "hourly", "Hourly"
        PER_SESSION = "per_session", "Per session"
        PERFORMANCE_BASED = "performance_based", "Performance based"
        VOLUNTEER = "volunteer", "Volunteer"
        OTHER = "other", "Other"

    class GigCategory(models.TextChoices):
        COACHING = "coaching", "Coaching session"
        EVENT_STAFF = "event_staff", "Event staffing"
        CONTENT = "content", "Content creation"
        PHOTOGRAPHY = "photography", "Photography"
        VIDEOGRAPHY = "videography", "Videography"
        SOCIAL_MEDIA = "social_media", "Social media"
        COPYWRITING = "copywriting", "Copywriting"
        SPORTS_MASSAGE = "sports_massage", "Sports massage"
        THERAPY = "therapy", "Therapy"
        NUTRITION = "nutrition", "Nutrition consultation"

    employer = models.ForeignKey(
        "organizations.Organization", on_delete=models.CASCADE,
        related_name="job_listings", null=True, blank=True,
    )
    poster = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="job_listings_posted",
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    listing_type = models.CharField(max_length=20, choices=ListingType.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    description = models.TextField()
    requirements = models.TextField(blank=True)
    location_text = models.CharField(max_length=200, blank=True)
    city = models.ForeignKey(
        "locations.City", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="job_listings",
    )
    salary_min_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    salary_max_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    salary_currency_code = models.CharField(max_length=3, default="ZAR")
    application_email = models.EmailField(blank=True)
    application_url = models.URLField(blank=True)
    closes_on = models.DateField(null=True, blank=True)
    application_count = models.PositiveIntegerField(default=0)
    work_arrangement = models.CharField(
        max_length=10,
        choices=WorkArrangement,
        default=WorkArrangement.IN_PERSON,
    )
    experience_level = models.CharField(
        max_length=10,
        choices=ExperienceLevel,
        default=ExperienceLevel.ENTRY,
    )
    compensation_structure = models.CharField(max_length=200, blank=True, choices=CompensationStructure)
    qualifications = models.TextField(blank=True)
    certifications_required = models.TextField(blank=True)
    benefits = models.TextField(blank=True)
    skills = models.JSONField(default=list, blank=True)
    company_size = models.CharField(max_length=50, blank=True, choices=CompanySize)
    employer_type = models.CharField(max_length=100, blank=True, choices=EmployerType)
    gig_category = models.CharField(
        max_length=30,
        choices=GigCategory,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:200]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("jobs:joblisting_detail", kwargs={"slug": self.slug})

    def __str__(self):
        return self.title


class JobApplication(TimeStampedModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        IN_REVIEW = "in_review", "In review"
        INTERVIEW = "interview", "Interview"
        OFFERED = "offered", "Offered"
        HIRED = "hired", "Hired"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    listing = models.ForeignKey(
        JobListing, on_delete=models.CASCADE, related_name="applications"
    )
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="job_applications",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    cover_letter = models.TextField(blank=True)
    resume_asset = models.ForeignKey(
        "media.MediaAsset", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="job_application_resumes",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="job_applications_reviewed",
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["listing", "applicant"], name="uniq_job_application")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.applicant} -> {self.listing}"


class ApplicationStatusEvent(TimeStampedModel):
    application = models.ForeignKey(
        JobApplication, on_delete=models.CASCADE, related_name="status_events"
    )
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="status_changes_made",
    )
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.application} -> {self.to_status}"


class InterviewSchedule(TimeStampedModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        NO_SHOW = "no_show", "No show"

    application = models.ForeignKey(
        JobApplication, on_delete=models.CASCADE, related_name="interviews"
    )
    interviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="interviews_conducted",
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    location_text = models.CharField(max_length=200, blank=True)
    meeting_url = models.URLField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status,
        default=Status.SCHEDULED,
    )
    feedback = models.TextField(blank=True)

    def __str__(self):
        return f"Interview {self.application} @ {self.starts_at}"


class ReferenceRequest(TimeStampedModel):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        RECEIVED = "received", "Received"
        DECLINED = "declined", "Declined"

    class Relationship(models.TextChoices):
        EMPLOYER = "employer", "Employer"
        COACH = "coach", "Coach"
        COLLEAGUE = "colleague", "Colleague"
        CLIENT = "client", "Client"
        OTHER = "other", "Other"

    application = models.ForeignKey(
        JobApplication, on_delete=models.CASCADE, related_name="reference_requests"
    )
    referee_name = models.CharField(max_length=200)
    referee_email = models.EmailField()
    referee_phone = models.CharField(max_length=30, blank=True)
    relationship = models.CharField(max_length=200, blank=True, choices=Relationship)
    status = models.CharField(
        max_length=20,
        choices=Status,
        default=Status.REQUESTED,
    )
    reference_text = models.TextField(blank=True)

    def __str__(self):
        return f"Reference for {self.application.applicant} from {self.referee_name}"


class JobAlert(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="job_alerts",
    )
    keywords = models.CharField(max_length=300, blank=True)
    city = models.ForeignKey(
        "locations.City", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="job_alerts",
    )
    listing_type = models.CharField(max_length=20, choices=JobListing.ListingType.choices, blank=True)
    is_active = models.BooleanField(default=True)
    work_arrangement = models.CharField(
        max_length=10,
        choices=JobListing.WorkArrangement,
        blank=True,
    )
    experience_level = models.CharField(
        max_length=10,
        choices=JobListing.ExperienceLevel,
        blank=True,
    )
    email_enabled = models.BooleanField(default=True)
    push_enabled = models.BooleanField(default=True)

    def __str__(self):
        return f"Job alert for {self.user}"
