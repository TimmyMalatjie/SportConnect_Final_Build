from django.contrib.auth import get_user_model
from django.test import TestCase

from videos.exceptions import LivestreamStateError, StreamChatRateLimitError
from videos.models import LiveStream, StreamChatMessage, StreamPoll, StreamPollOption, Video, VideoCaption
from videos.services import (
    STREAM_CHAT_RATE_LIMIT,
    add_video_caption,
    archive_livestream,
    create_livestream,
    create_stream_poll,
    end_livestream,
    post_stream_chat,
    promote_recording_to_replay,
    remove_video_caption,
    set_default_video_caption,
    start_livestream,
    vote_stream_poll,
)
from media.models import MediaAsset

User = get_user_model()


class LivestreamServiceTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(username="stream_host", password="x")
        self.viewer = User.objects.create_user(username="stream_viewer", password="x")
        self.stream = create_livestream(
            self.host, title="Live Q&A", status=LiveStream.Status.SCHEDULED
        )

    def test_lifecycle_scheduled_live_ended_archived(self):
        start_livestream(self.stream)
        self.stream.refresh_from_db()
        self.assertEqual(self.stream.status, LiveStream.Status.LIVE)
        self.assertIsNotNone(self.stream.started_at)

        end_livestream(self.stream)
        self.stream.refresh_from_db()
        # auto_archive defaults True -> already archived
        self.assertEqual(self.stream.status, LiveStream.Status.ARCHIVED)
        self.assertIsNotNone(self.stream.ended_at)

    def test_invalid_transitions_raise(self):
        with self.assertRaises(LivestreamStateError):
            end_livestream(self.stream)  # still scheduled
        with self.assertRaises(LivestreamStateError):
            archive_livestream(self.stream)  # not ended
        start_livestream(self.stream)
        with self.assertRaises(LivestreamStateError):
            start_livestream(self.stream)  # already live

    def test_archive_requires_ended(self):
        stream = create_livestream(
            self.host, title="No archive", status=LiveStream.Status.SCHEDULED,
            auto_archive=False,
        )
        start_livestream(stream)
        end_livestream(stream)
        stream.refresh_from_db()
        self.assertEqual(stream.status, LiveStream.Status.ENDED)
        archive_livestream(stream)
        stream.refresh_from_db()
        self.assertEqual(stream.status, LiveStream.Status.ARCHIVED)

    def test_poll_creation_and_voting(self):
        start_livestream(self.stream)
        poll = create_stream_poll(
            self.stream, "Best sport?", ["Running", "Cycling", ""]
        )
        options = list(poll.options.order_by("position"))
        self.assertEqual(len(options), 2)  # blank option skipped
        vote = vote_stream_poll(poll, self.viewer, options[0])
        self.assertEqual(vote.option, options[0])
        # re-vote updates rather than duplicates
        other = list(StreamPollOption.objects.filter(poll=poll))[1]
        vote = vote_stream_poll(poll, self.viewer, other)
        self.assertEqual(vote.option, other)
        self.assertEqual(poll.votes.count(), 1)

    def test_go_live_notifies_host_followers(self):
        from connections.models import Follow
        from django.contrib.contenttypes.models import ContentType
        from notifications.models import Notification

        Follow.objects.create(
            user=self.viewer,
            content_type=ContentType.objects.get_for_model(User),
            object_id=self.host.pk,
        )
        start_livestream(self.stream)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.viewer, kind="livestream"
            ).exists()
        )


class StreamChatServiceTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        self.host = User.objects.create_user(username="chat_host", password="x")
        self.viewer = User.objects.create_user(username="chat_viewer", password="x")
        self.stream = create_livestream(
            self.host, title="Chatty", status=LiveStream.Status.LIVE
        )

    def test_post_creates_message(self):
        msg = post_stream_chat(self.stream, self.viewer, "hello")
        self.assertEqual(msg.author, self.viewer)
        self.assertEqual(msg.body, "hello")

    def test_rate_limit_enforced(self):
        for i in range(STREAM_CHAT_RATE_LIMIT):
            post_stream_chat(self.stream, self.viewer, f"msg {i}")
        with self.assertRaises(StreamChatRateLimitError):
            post_stream_chat(self.stream, self.viewer, "one too many")
        # Other users are unaffected.
        post_stream_chat(self.stream, self.host, "host can still talk")

    def test_closed_stream_rejects_chat(self):
        stream = create_livestream(
            self.host, title="Done", status=LiveStream.Status.ENDED
        )
        with self.assertRaises(LivestreamStateError):
            post_stream_chat(stream, self.viewer, "too late")


class VideoCaptionServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="captioner", password="x")
        self.video = Video.objects.create(uploader=self.user, title="How to punt")
        self.asset = MediaAsset.objects.create(
            owner=self.user, file="media/captions/en.vtt"
        )

    def test_add_caption_and_language_replacement(self):
        cap = add_video_caption(
            self.video, "en-za", vtt_asset=self.asset, is_default=True
        )
        self.assertEqual(cap.language, "en-za")
        self.assertTrue(cap.is_default)
        # Same language replaces rather than duplicates.
        other = MediaAsset.objects.create(
            owner=self.user, file="media/captions/en2.vtt"
        )
        add_video_caption(self.video, "en-za", vtt_asset=other)
        self.assertEqual(self.video.captions.count(), 1)
        cap.refresh_from_db()
        self.assertEqual(cap.vtt_asset, other)

    def test_default_is_exclusive(self):
        en = add_video_caption(self.video, "en-za", is_default=True)
        af = add_video_caption(self.video, "af", is_default=True)
        en.refresh_from_db()
        af.refresh_from_db()
        self.assertFalse(en.is_default)
        self.assertTrue(af.is_default)
        set_default_video_caption(self.video, en)
        af.refresh_from_db()
        self.assertFalse(af.is_default)
        self.assertTrue(en.is_default)

    def test_remove_caption(self):
        cap = add_video_caption(self.video, "zu")
        remove_video_caption(cap)
        self.assertEqual(self.video.captions.count(), 0)


class RecordingPromotionTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(username="rec_host", password="x")
        self.stream = create_livestream(
            self.host,
            title="Match day",
            status=LiveStream.Status.ENDED,
            recording_enabled=True,
        )

    def test_promotion_creates_replay_video_and_url(self):
        promote_recording_to_replay(self.stream, "https://cdn.example.com/rec.m3u8")
        self.stream.refresh_from_db()
        self.assertEqual(
            self.stream.recording_url, "https://cdn.example.com/rec.m3u8"
        )
        self.assertIsNotNone(self.stream.replay_video_id)
        replay = self.stream.replay_video
        self.assertEqual(replay.uploader, self.host)
        self.assertEqual(replay.status, Video.Status.DRAFT)
        self.assertIn("Match day", replay.title)

    def test_promotion_idempotent(self):
        promote_recording_to_replay(self.stream, "https://a.example.com/1.m3u8")
        first = self.stream.replay_video_id
        promote_recording_to_replay(self.stream, "https://b.example.com/2.m3u8")
        self.stream.refresh_from_db()
        self.assertEqual(self.stream.replay_video_id, first)
        self.assertEqual(self.stream.recording_url, "https://b.example.com/2.m3u8")

    def test_recording_disabled_skips_video(self):
        self.stream.recording_enabled = False
        self.stream.save(update_fields=["recording_enabled"])
        promote_recording_to_replay(self.stream, "https://a.example.com/1.m3u8")
        self.stream.refresh_from_db()
        self.assertIsNone(self.stream.replay_video_id)
        self.assertEqual(self.stream.recording_url, "https://a.example.com/1.m3u8")
