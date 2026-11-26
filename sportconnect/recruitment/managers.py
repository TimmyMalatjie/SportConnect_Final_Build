from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class RecruitmentPostQuerySet(VisibilityQuerySet):
    owner_field = "posted_by"


class RecruitmentPostManager(models.Manager.from_queryset(RecruitmentPostQuerySet)):
    pass
