from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from media.models import MediaAsset, MediaProcessingJob, MediaRendition

User = get_user_model()


class MediaAssetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="uploader1", password="pw")
        self.asset = MediaAsset.objects.create(
            owner=self.user,
            file=SimpleUploadedFile("photo.jpg", b"fake-image", content_type="image/jpeg"),
            alt_text="Finish line photo",
            mime_type="image/jpeg",
        )

    def test_media_asset_file_path_uses_uuid(self):
        self.assertIn("media/mediaasset/", self.asset.file.name)
        self.assertTrue(self.asset.file.name.endswith(".jpg"))

    def test_media_asset_str(self):
        self.assertIn("MediaAsset", str(self.asset))


class MediaRenditionTests(TestCase):
    def test_rendition_unique_per_variant(self):
        user = User.objects.create_user(username="u2", password="pw")
        asset = MediaAsset.objects.create(
            owner=user, file=SimpleUploadedFile("a.png", b"x", content_type="image/png")
        )
        MediaRendition.objects.create(
            asset=asset, variant="thumbnail",
            file=SimpleUploadedFile("t.png", b"x", content_type="image/png"),
        )
        with self.assertRaises(Exception):
            MediaRendition.objects.create(
                asset=asset, variant="thumbnail",
                file=SimpleUploadedFile("t2.png", b"x", content_type="image/png"),
            )


class MediaProcessingJobTests(TestCase):
    def test_mark_ready_updates_status(self):
        user = User.objects.create_user(username="u3", password="pw")
        asset = MediaAsset.objects.create(
            owner=user, file=SimpleUploadedFile("v.mp4", b"x", content_type="video/mp4")
        )
        job = MediaProcessingJob.objects.create(asset=asset, kind="transcode")
        job.mark_ready()
        job.refresh_from_db()
        self.assertEqual(job.status, MediaProcessingJob.Status.READY)

    def test_mark_failed_records_error(self):
        user = User.objects.create_user(username="u4", password="pw")
        asset = MediaAsset.objects.create(
            owner=user, file=SimpleUploadedFile("v2.mp4", b"x", content_type="video/mp4")
        )
        job = MediaProcessingJob.objects.create(asset=asset, kind="transcode")
        job.mark_failed("codec unsupported")
        job.refresh_from_db()
        self.assertEqual(job.status, MediaProcessingJob.Status.FAILED)
        self.assertEqual(job.error_message, "codec unsupported")
