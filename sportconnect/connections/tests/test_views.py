from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from connections.models import Connection, ConnectionRequest, TrainingCircle

User = get_user_model()


def make_user(username, first_name="", last_name=""):
    return User.objects.create_user(
        username=username,
        password="pw",
        first_name=first_name,
        last_name=last_name,
    )


class ConnectionListViewTests(TestCase):
    def setUp(self):
        self.user = make_user("owner", first_name="Sam", last_name="Owner")
        self.partner_a = make_user("alice", first_name="Alice", last_name="Runner")
        self.partner_b = make_user("bob", first_name="Bob", last_name="Cyclist")
        self.stranger = make_user("stranger", first_name="Alice", last_name="Stranger")
        self.client.force_login(self.user)
        Connection.objects.create(user=self.user, partner=self.partner_a)
        Connection.objects.create(user=self.user, partner=self.partner_b)
        Connection.objects.create(user=self.stranger, partner=self.partner_a)

    def test_connection_list_shows_own_connections_only(self):
        response = self.client.get(reverse("connections:connection_list"))
        self.assertEqual(response.status_code, 200)
        partners = {c.partner.username for c in response.context["connection_list"]}
        self.assertEqual(partners, {"alice", "bob"})

    def test_connection_list_filters_by_q_username(self):
        response = self.client.get(
            reverse("connections:connection_list"), {"q": "alice"}
        )
        partners = {c.partner.username for c in response.context["connection_list"]}
        self.assertEqual(partners, {"alice"})

    def test_connection_list_filters_by_q_first_name(self):
        response = self.client.get(
            reverse("connections:connection_list"), {"q": "bob"}
        )
        partners = {c.partner.username for c in response.context["connection_list"]}
        self.assertEqual(partners, {"bob"})

    def test_connection_list_no_match_returns_empty(self):
        response = self.client.get(
            reverse("connections:connection_list"), {"q": "zzz-no-match"}
        )
        self.assertEqual(len(response.context["connection_list"]), 0)

    def test_connection_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("connections:connection_list"))
        self.assertEqual(response.status_code, 302)


class ConnectionRequestListFilterTests(TestCase):
    def setUp(self):
        self.user = make_user("me")
        self.alice = make_user("alice_req", first_name="Alice")
        self.bob = make_user("bob_req", first_name="Bob")
        self.client.force_login(self.user)
        ConnectionRequest.objects.create(sender=self.alice, recipient=self.user)
        ConnectionRequest.objects.create(sender=self.bob, recipient=self.user)

    def test_request_list_filters_by_counterparty_q(self):
        response = self.client.get(
            reverse("connections:connectionrequest_list"), {"q": "alice"}
        )
        senders = {r.sender.username for r in response.context["connectionrequest_list"]}
        self.assertEqual(senders, {"alice_req"})


class TrainingCircleListFilterTests(TestCase):
    def setUp(self):
        self.user = make_user("owner2")
        TrainingCircle.objects.create(
            name="Cape Town Runners", owner=self.user, visibility="public"
        )
        TrainingCircle.objects.create(
            name="Joburg Cyclists", owner=self.user, visibility="public"
        )
        self.client.force_login(self.user)

    def test_circle_list_filters_by_q(self):
        response = self.client.get(
            reverse("connections:trainingcircle_list"), {"q": "runners"}
        )
        names = {c.name for c in response.context["trainingcircle_list"]}
        self.assertEqual(names, {"Cape Town Runners"})
