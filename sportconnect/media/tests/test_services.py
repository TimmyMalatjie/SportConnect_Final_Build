from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from media.models import MediaAsset, MediaProcessingJob
from media.services import cleanup_stale_media
from profiles.models import Profile

User = get_user_model()


def _asset(user, name="x.png", age_days=40):
    asset = MediaAsset.objects.create(owner=user, file=f"media/{name}")
    MediaAsset.objects.filter(pk=asset.pk).update(
        created_at=timezone.now() - timedelta(days=age_days)
    )
    return asset


def _job(asset, age_hours=48):
    job = MediaProcessingJob.objects.create(
        asset=asset, kind="thumbnail", status=MediaProcessingJob.Status.UPLOADED
    )
    MediaProcessingJob.objects.filter(pk=job.pk).update(
        created_at=timezone.now() - timedelta(hours=age_hours)
    )
    return job


class CleanupStaleMediaTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="uploader", password="pw")
        self.profile = Profile.objects.get(user=self.user)

    def test_stale_jobs_marked_failed(self):
        asset = _asset(self.user)
        job = _job(asset)
        cleanup_stale_media()
        job.refresh_from_db()
        self.assertEqual(job.status, MediaProcessingJob.Status.FAILED)
        self.assertEqual(job.error_message, "Timed out")

    def test_fresh_jobs_untouched(self):
        asset = _asset(self.user)
        job = _job(asset, age_hours=1)
        cleanup_stale_media()
        job.refresh_from_db()
        self.assertEqual(job.status, MediaProcessingJob.Status.UPLOADED)

    def test_orphan_asset_deleted_referenced_kept(self):
        orphan = _asset(self.user, "orphan.png")
        referenced = _asset(self.user, "avatar.png")
        self.profile.avatar = referenced
        self.profile.save(update_fields=["avatar"])

        result = cleanup_stale_media()
        self.assertFalse(MediaAsset.objects.filter(pk=orphan.pk).exists())
        self.assertTrue(MediaAsset.objects.filter(pk=referenced.pk).exists())
        self.assertEqual(result["assets_deleted"], 1)

    def test_asset_with_processing_job_is_kept(self):
        asset = _asset(self.user)
        _job(asset)
        cleanup_stale_media()
        # The job references the asset even though it was just failed.
        self.assertTrue(MediaAsset.objects.filter(pk=asset.pk).exists())

    def test_dry_run_changes_nothing(self):
        asset = _asset(self.user)
        job = _job(asset)
        result = cleanup_stale_media(dry_run=True)
        self.assertEqual(result["jobs_failed"], 1)
        job.refresh_from_db()
        self.assertEqual(job.status, MediaProcessingJob.Status.UPLOADED)
        self.assertTrue(MediaAsset.objects.filter(pk=asset.pk).exists())
