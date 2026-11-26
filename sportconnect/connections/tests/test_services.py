from django.contrib.auth import get_user_model
from django.test import TestCase

from connections.models import (
    Block,
    Connection,
    ConnectionRequest,
)
from connections.services import (
    accept_connection_request,
    are_connected,
    block_user,
    decline_connection_request,
    is_blocked,
    remove_connection,
    send_connection_request,
)

User = get_user_model()


class ConnectionServiceTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="conn_alice", password="x")
        self.bob = User.objects.create_user(username="conn_bob", password="x")

    def test_send_and_accept_creates_reciprocal_connections(self):
        req = send_connection_request(self.alice, self.bob)
        self.assertIsNotNone(req)
        self.assertEqual(req.status, ConnectionRequest.Status.PENDING)
        self.assertFalse(are_connected(self.alice, self.bob))

        accept_connection_request(req)
        self.assertTrue(are_connected(self.alice, self.bob))
        self.assertEqual(
            Connection.objects.filter(user=self.alice, partner=self.bob).count(), 1
        )
        self.assertEqual(
            Connection.objects.filter(user=self.bob, partner=self.alice).count(), 1
        )

    def test_decline_leaves_unconnected(self):
        req = send_connection_request(self.alice, self.bob)
        decline_connection_request(req)
        self.assertFalse(are_connected(self.alice, self.bob))
        self.assertFalse(
            ConnectionRequest.objects.filter(
                sender=self.alice, recipient=self.bob,
                status=ConnectionRequest.Status.PENDING,
            ).exists()
        )

    def test_duplicate_request_reuses_pending(self):
        first = send_connection_request(self.alice, self.bob)
        second = send_connection_request(self.alice, self.bob)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(
            ConnectionRequest.objects.filter(
                sender=self.alice, recipient=self.bob
            ).count(),
            1,
        )

    def test_cannot_request_self_or_when_connected(self):
        self.assertIsNone(send_connection_request(self.alice, self.alice))
        req = send_connection_request(self.alice, self.bob)
        accept_connection_request(req)
        self.assertIsNone(send_connection_request(self.alice, self.bob))

    def test_block_removes_connection_and_requests(self):
        req = send_connection_request(self.alice, self.bob)
        accept_connection_request(req)
        block_user(self.alice, self.bob)
        self.assertTrue(is_blocked(self.alice, self.bob))
        self.assertFalse(are_connected(self.alice, self.bob))
        self.assertEqual(Connection.objects.count(), 0)
        # New requests are refused while blocked
        self.assertIsNone(send_connection_request(self.bob, self.alice))

    def test_remove_connection_deletes_both_directions(self):
        req = send_connection_request(self.alice, self.bob)
        accept_connection_request(req)
        remove_connection(self.alice, self.bob)
        self.assertFalse(are_connected(self.alice, self.bob))
        self.assertEqual(Connection.objects.count(), 0)
