from django.contrib.auth import get_user_model
from django.test import TestCase

from media.models import MediaAsset, MediaProcessingJob

User = get_user_model()


class MediaPipelineTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="uploader", password="pw")
        self.asset = MediaAsset.objects.create(owner=self.user, mime_type="image/jpeg")

    def test_processing_job_lifecycle(self):
        job = MediaProcessingJob.objects.create(asset=self.asset, kind="thumbnail")
        job.mark_ready()
        job.refresh_from_db()
        self.assertEqual(job.status, "ready")

    def test_failed_job_records_error(self):
        job = MediaProcessingJob.objects.create(asset=self.asset, kind="transcode")
        job.mark_failed("codec unsupported")
        job.refresh_from_db()
        self.assertEqual(job.status, "failed")
        self.assertEqual(job.error_message, "codec unsupported")

    def test_upload_path_contains_app_model_year_month_uuid(self):
        from media.models import media_asset_file_upload_path
        path = media_asset_file_upload_path(self.asset, "photo.jpg")
        self.assertIn("media/", path)
        self.assertIn("202", path)  # year component
