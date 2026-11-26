from django.db import models
from core.models import TimeStampedModel
from .video import Video


class VideoCaption(TimeStampedModel):
    class Language(models.TextChoices):
        EN_ZA = "en-za", "English (South Africa)"
        AF = "af", "Afrikaans"
        ZU = "zu", "isiZulu"
        XH = "xh", "isiXhosa"

    video = models.ForeignKey(Video, on_delete=models.CASCADE, related_name="captions")
    language = models.CharField(max_length=10, choices=Language.choices)
    vtt_asset = models.ForeignKey(
        "media.MediaAsset", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="video_captions",
    )
    is_default = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["video", "language"], name="uniq_video_caption_lang")]

    def __str__(self):
        return f"{self.video} [{self.language}]"


