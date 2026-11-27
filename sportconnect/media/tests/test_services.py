from datetime import timedelta
from unittest import mock

from botocore.exceptions import ClientError
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from media.models import MediaAsset, MediaProcessingJob
from media.services import (
    cleanup_stale_media,
    confirm_presigned_upload,
    create_presigned_upload,
    s3_direct_upload_enabled,
)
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


class PresignedUploadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="uploader2", password="pw")

    def test_disabled_without_s3_bucket(self):
        self.assertFalse(s3_direct_upload_enabled())
        with self.assertRaises(ValidationError):
            create_presigned_upload(self.user, "x.png")

    @mock.patch("media.services._s3_client")
    @mock.patch("media.services.s3_direct_upload_enabled", return_value=True)
    @override_settings(AWS_STORAGE_BUCKET_NAME="test-bucket")
    def test_create_returns_post_and_placeholder_asset(
        self, _enabled, s3_client
    ):
        s3_client.return_value.generate_presigned_post.return_value = {
            "url": "https://s3.example.com/bucket",
            "fields": {"key": "k", "policy": "p", "x-amz-signature": "s"},
        }
        result = create_presigned_upload(
            self.user, "clip.mp4", content_type="video/mp4", size_bytes=1024
        )
        asset = MediaAsset.objects.get(pk=result["asset_id"])
        self.assertEqual(asset.owner, self.user)
        self.assertTrue(asset.file.name.startswith("media/mediaasset/"))
        self.assertEqual(result["upload_url"], "https://s3.example.com/bucket")
        self.assertIn("policy", result["fields"])
        call = s3_client.return_value.generate_presigned_post.call_args
        self.assertEqual(call.kwargs["Bucket"], "test-bucket")
        self.assertTrue(call.kwargs["Key"].endswith(".mp4"))
        # No processing job until the upload is confirmed.
        self.assertFalse(asset.processing_jobs.exists())

    @mock.patch("media.services._s3_client")
    @mock.patch("media.services.s3_direct_upload_enabled", return_value=True)
    @override_settings(AWS_STORAGE_BUCKET_NAME="test-bucket")
    def test_confirm_queues_processing_job(self, _enabled, s3_client):
        s3_client.return_value.generate_presigned_post.return_value = {
            "url": "u", "fields": {},
        }
        s3_client.return_value.head_object.return_value = {
            "ContentType": "video/mp4", "ContentLength": 2048,
        }
        result = create_presigned_upload(self.user, "clip.mp4")
        asset = confirm_presigned_upload(
            MediaAsset.objects.get(pk=result["asset_id"])
        )
        asset.refresh_from_db()
        self.assertEqual(asset.mime_type, "video/mp4")
        job = asset.processing_jobs.get()
        self.assertEqual(job.kind, "video")
        self.assertEqual(job.status, MediaProcessingJob.Status.UPLOADED)

    @mock.patch("media.services._s3_client")
    @mock.patch("media.services.s3_direct_upload_enabled", return_value=True)
    @override_settings(AWS_STORAGE_BUCKET_NAME="test-bucket")
    def test_confirm_missing_object_raises(self, _enabled, s3_client):
        s3_client.return_value.generate_presigned_post.return_value = {
            "url": "u", "fields": {},
        }
        s3_client.return_value.head_object.side_effect = ClientError(
            {"Error": {"Code": "404"}}, "HeadObject"
        )
        result = create_presigned_upload(self.user, "clip.mp4")
        asset = MediaAsset.objects.get(pk=result["asset_id"])
        with self.assertRaises(FileNotFoundError):
            confirm_presigned_upload(asset)
        self.assertFalse(asset.processing_jobs.exists())
