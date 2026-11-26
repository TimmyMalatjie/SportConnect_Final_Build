from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from videos.models import (
    LiveStream,
    StreamCoHost,
    StreamPoll,
    StreamPollOption,
    StreamPollVote,
)

User = get_user_model()


class LiveStreamPollTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.host = User.objects.create_user("poll_host", password="pw")
        cls.viewer = User.objects.create_user("poll_viewer", password="pw")
        cls.stream = LiveStream.objects.create(
            host=cls.host,
            title="Match day",
            status=LiveStream.Status.LIVE,
            stream_url="https://example.com/s",
        )

    def _poll_url(self):
        return reverse(
            "videos:livestream_poll_create", kwargs={"slug": self.stream.slug}
        )

    def test_host_can_create_poll_with_options(self):
        self.client.force_login(self.host)
        response = self.client.post(
            self._poll_url(),
            {"question": "Best player?", "options": "Alice\nBob\nCarol"},
        )
        self.assertEqual(response.status_code, 302)
        poll = StreamPoll.objects.get(stream=self.stream)
        self.assertEqual(poll.options.count(), 3)
        self.assertTrue(poll.is_active)

    def test_poll_create_rejects_single_option(self):
        self.client.force_login(self.host)
        self.client.post(
            self._poll_url(),
            {"question": "Solo?", "options": "Only one"},
        )
        self.assertFalse(StreamPoll.objects.filter(stream=self.stream).exists())

    def test_viewer_cannot_create_poll(self):
        self.client.force_login(self.viewer)
        response = self.client.post(
            self._poll_url(),
            {"question": "Nope", "options": "A\nB"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(StreamPoll.objects.filter(stream=self.stream).exists())

    def _active_poll(self):
        poll = StreamPoll.objects.create(
            stream=self.stream, question="Pick one", is_active=True
        )
        opt_a = StreamPollOption.objects.create(poll=poll, text="A", position=0)
        opt_b = StreamPollOption.objects.create(poll=poll, text="B", position=1)
        return poll, opt_a, opt_b

    def test_viewer_can_vote_and_results_are_unique(self):
        poll, opt_a, opt_b = self._active_poll()
        self.client.force_login(self.viewer)
        url = reverse(
            "videos:livestream_vote",
            kwargs={"slug": self.stream.slug, "poll_id": poll.pk},
        )
        response = self.client.post(
            url, {"option_id": opt_a.pk}, HTTP_ACCEPT="application/json"
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["user_vote"], opt_a.pk)
        self.assertTrue(
            StreamPollVote.objects.filter(poll=poll, user=self.viewer).exists()
        )
        self.client.post(url, {"option_id": opt_b.pk}, HTTP_ACCEPT="application/json")
        self.assertEqual(
            StreamPollVote.objects.filter(poll=poll, user=self.viewer).count(), 1
        )

    def test_cannot_vote_on_inactive_poll(self):
        poll = StreamPoll.objects.create(
            stream=self.stream, question="Closed", is_active=False
        )
        option = StreamPollOption.objects.create(poll=poll, text="A", position=0)
        self.client.force_login(self.viewer)
        response = self.client.post(
            reverse(
                "videos:livestream_vote",
                kwargs={"slug": self.stream.slug, "poll_id": poll.pk},
            ),
            {"option_id": option.pk},
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(response.status_code, 404)

    def test_host_can_close_poll(self):
        poll, _, _ = self._active_poll()
        self.client.force_login(self.host)
        response = self.client.post(
            reverse(
                "videos:livestream_poll_close",
                kwargs={"slug": self.stream.slug, "poll_id": poll.pk},
            )
        )
        self.assertEqual(response.status_code, 302)
        poll.refresh_from_db()
        self.assertFalse(poll.is_active)

    def test_activity_endpoint_returns_json(self):
        self._active_poll()
        self.client.force_login(self.viewer)
        response = self.client.get(
            reverse("videos:livestream_activity", kwargs={"slug": self.stream.slug})
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], LiveStream.Status.LIVE)
        self.assertIn("viewer_count", data)
        self.assertIn("chat", data)
        self.assertEqual(len(data["polls"]), 1)
        self.assertEqual(data["polls"][0]["options"][0]["text"], "A")


class LiveStreamCoHostTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.host = User.objects.create_user("co_host", password="pw")
        cls.invitee = User.objects.create_user("co_invitee", password="pw")
        cls.stream = LiveStream.objects.create(
            host=cls.host,
            title="Co-hosted",
            status=LiveStream.Status.LIVE,
            stream_url="https://example.com/s",
        )
        cls.cohost = StreamCoHost.objects.create(
            stream=cls.stream, user=cls.invitee, invited_by=cls.host
        )

    def _respond_url(self):
        return reverse(
            "videos:livestream_cohost_respond", kwargs={"slug": self.stream.slug}
        )

    def test_invitee_can_accept_invitation(self):
        self.client.force_login(self.invitee)
        response = self.client.post(self._respond_url(), {"response": "accept"})
        self.assertEqual(response.status_code, 302)
        self.cohost.refresh_from_db()
        self.assertEqual(self.cohost.status, "accepted")

    def test_invitee_can_decline_invitation(self):
        self.client.force_login(self.invitee)
        self.client.post(self._respond_url(), {"response": "decline"})
        self.cohost.refresh_from_db()
        self.assertEqual(self.cohost.status, "declined")

    def test_stranger_cannot_respond(self):
        stranger = User.objects.create_user("co_stranger", password="pw")
        self.client.force_login(stranger)
        self.client.post(self._respond_url(), {"response": "accept"})
        self.cohost.refresh_from_db()
        self.assertEqual(self.cohost.status, "invited")

    def test_user_search_excludes_self(self):
        self.client.force_login(self.host)
        response = self.client.get(
            reverse("videos:user_search"), {"q": "co_"}
        )
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        ids = [r["id"] for r in results]
        self.assertNotIn(self.host.pk, ids)
        self.assertIn(self.invitee.pk, ids)
