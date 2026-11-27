from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.models import SeoModel, TimeStampedModel


class Profile(TimeStampedModel, SeoModel):
    class Gender(models.TextChoices):
        MALE = "male", "Male"
        FEMALE = "female", "Female"
        PREFER_NOT_TO_SAY = "prefer_not_to_say", "Prefer not to say"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    bio = models.TextField(blank=True)
    gender = models.CharField(
        max_length=20, choices=Gender.choices, blank=True
    )
    location = models.CharField(max_length=150, blank=True)
    suburb = models.ForeignKey(
        "locations.Suburb",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="profiles",
    )
    birth_date = models.DateField(null=True, blank=True)
    slug = models.SlugField(unique=True)
    avatar = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="profile_avatars",
    )
    cover_image = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="profile_cover_images",
    )
    training_facilities = models.ManyToManyField(
        "locations.Venue",
        blank=True,
        related_name="member_profiles",
    )
    availability = models.CharField(max_length=300, blank=True)
    goal_alignment_summary = models.TextField(blank=True)
    personality_fit = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["user__username"]

    def __str__(self):
        return f"{self.user.username}'s profile"

    @property
    def display_name(self):
        return self.user.display_name

    def get_absolute_url(self):
        return reverse("profiles:profile_detail", kwargs={"slug": self.slug})


class AthleteProfile(TimeStampedModel):
    class DominantSide(models.TextChoices):
        RIGHT = "right", "Right"
        LEFT = "left", "Left"
        BOTH = "both", "Both"

    profile = models.OneToOneField(
        Profile, on_delete=models.CASCADE, related_name="athlete_profile"
    )
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="athlete_profiles",
    )
    height_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    body_fat_percent = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    reach_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    wingspan_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    dominant_side = models.CharField(
        max_length=5, choices=DominantSide, blank=True
    )
    training_focus = models.TextField(blank=True)

    def __str__(self):
        return f"Athlete: {self.profile.user.username}"


class ProfessionalProfile(TimeStampedModel):
    class ProfessionalType(models.TextChoices):
        COACH = "coach", "Coach"
        PHYSIO = "physio", "Physiotherapist"
        NUTRITIONIST = "nutritionist", "Nutritionist"
        PERSONAL_TRAINER = "personal_trainer", "Personal Trainer"
        THERAPIST = "therapist", "Therapist"
        OTHER = "other", "Other"

    class ConsultationMode(models.TextChoices):
        IN_PERSON = "in_person", "In person"
        ONLINE = "online", "Online"
        HYBRID = "hybrid", "Hybrid"

    class DietarySpecialization(models.TextChoices):
        SPORTS_NUTRITION = "sports_nutrition", "Sports nutrition"
        WEIGHT_MANAGEMENT = "weight_management", "Weight management"
        PLANT_BASED = "plant_based", "Plant-based nutrition"
        CLINICAL_NUTRITION = "clinical_nutrition", "Clinical nutrition"
        PERFORMANCE_FUELING = "performance_fueling", "Performance fueling"

    class NutritionOffering(models.TextChoices):
        MEAL_PLANNING = "meal_planning", "Meal planning"
        NUTRITION_COACHING = "nutrition_coaching", "Nutrition coaching"
        SUPPLEMENT_GUIDANCE = "supplement_guidance", "Supplement guidance"
        BODY_COMPOSITION = "body_composition", "Body composition analysis"
        HYDRATION_PLANNING = "hydration_planning", "Hydration planning"

    class TreatmentModality(models.TextChoices):
        MANUAL_THERAPY = "manual_therapy", "Manual therapy"
        REHABILITATION = "rehabilitation", "Rehabilitation"
        EXERCISE_THERAPY = "exercise_therapy", "Exercise therapy"
        DRY_NEEDLING = "dry_needling", "Dry needling"
        TAPING = "taping", "Taping"
        TELEMEDICINE = "telemedicine", "Telemedicine"

    class ServiceSpecialization(models.TextChoices):
        SPORTS_INJURY = "sports_injury", "Sports injuries"
        REHABILITATION = "rehabilitation", "Rehabilitation"
        RUNNING_ANALYSIS = "running_analysis", "Running analysis"
        POSTOPERATIVE_RECOVERY = "postoperative_recovery", "Postoperative recovery"
        CHRONIC_PAIN = "chronic_pain", "Chronic pain"

    profile = models.OneToOneField(
        Profile, on_delete=models.CASCADE, related_name="professional_profile"
    )
    professional_type = models.CharField(
        max_length=20, choices=ProfessionalType, default=ProfessionalType.COACH
    )
    headline = models.CharField(max_length=200, blank=True)
    years_experience = models.PositiveIntegerField(null=True, blank=True)
    languages = models.CharField(max_length=200, blank=True)
    consultation_modes = models.JSONField(default=list, blank=True)
    is_bookable = models.BooleanField(default=True)
    dietary_specializations = models.JSONField(default=list, blank=True)
    nutrition_offerings = models.JSONField(default=list, blank=True)
    treatment_modalities = models.JSONField(default=list, blank=True)
    service_specializations = models.JSONField(default=list, blank=True)
    clinic_name = models.CharField(max_length=200, blank=True)
    clinic_address = models.CharField(max_length=255, blank=True)
    clinic_phone = models.CharField(max_length=50, blank=True)
    clinic_email = models.EmailField(blank=True)
    insurance_information = models.TextField(blank=True)

    def __str__(self):
        return f"Professional: {self.profile.user.username}"


class Qualification(TimeStampedModel):
    profile = models.ForeignKey(
        Profile, on_delete=models.CASCADE, related_name="qualifications"
    )
    name = models.CharField(max_length=200)
    issuer = models.CharField(max_length=200, blank=True)
    year_obtained = models.PositiveIntegerField(null=True, blank=True)
    certificate_asset = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="qualification_certificates",
    )

    class Meta:
        ordering = ["-year_obtained", "name"]

    def __str__(self):
        return self.name


class Specialization(TimeStampedModel):
    profile = models.ForeignKey(
        Profile, on_delete=models.CASCADE, related_name="specializations"
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Achievement(TimeStampedModel):
    profile = models.ForeignKey(
        Profile, on_delete=models.CASCADE, related_name="achievements"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    achieved_on = models.DateField()
    is_featured = models.BooleanField(default=False)
    highlight_media = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="achievement_highlights",
    )
    external_video_url = models.URLField(blank=True)

    class Meta:
        ordering = ["-achieved_on"]

    def __str__(self):
        return self.title
