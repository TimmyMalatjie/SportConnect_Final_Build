from django.contrib.auth import get_user_model
from django.test import TestCase

from videos.exceptions import LivestreamStateError
from videos.models import LiveStream, StreamPoll, StreamPollOption
from videos.services import (
    archive_livestream,
    create_livestream,
    create_stream_poll,
    end_livestream,
    start_livestream,
    vote_stream_poll,
)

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
