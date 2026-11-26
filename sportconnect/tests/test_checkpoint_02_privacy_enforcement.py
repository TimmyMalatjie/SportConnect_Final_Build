"""
Checkpoint 02 – Privacy Enforcement
Verifies that private data is never exposed to the wrong user.
Covers: bookings (owner isolation), profiles
"""
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

from django.test import TestCase
from django.urls import reverse

from tests.helpers import make_booking, make_service, make_user


class PrivacyEnforcementTests(TestCase):
    def test_booking_detail_hidden_from_other_user(self):
        owner = make_user("alice")
        other = make_user("bob")
        service = make_service(owner)
        booking = make_booking(owner, service)
        self.client.force_login(other)
        self.assertEqual(self.client.get(booking.get_absolute_url()).status_code, 404)

    def test_booking_list_excludes_other_users_bookings(self):
        alice = make_user("alice2")
        bob = make_user("bob2")
        carol = make_user("carol2")
        service = make_service(carol)
        make_booking(bob, service)
        self.client.force_login(alice)
        response = self.client.get(reverse("bookings:booking_list"))
        self.assertEqual(list(response.context["booking_list"]), [])

    def test_anonymous_user_cannot_access_booking_list(self):
        response = self.client.get(reverse("bookings:booking_list"))
        self.assertEqual(response.status_code, 302)


class PostVisibilityMatrixTests(TestCase):
    """Public/Connections/Circle/Private x owner/connection/circle/stranger/blocked."""

    def setUp(self):
        from connections.models import (
            Block,
            Connection,
            TrainingCircle,
            TrainingCircleMember,
        )
        from core.managers import visible_to_user
        from posts.models import Post

        self.visible_to_user = visible_to_user
        self.Post = Post
        self.owner = make_user("vis_owner")
        self.connection = make_user("vis_conn")
        self.circle_mate = make_user("vis_circle")
        self.stranger = make_user("vis_stranger")
        self.blocked = make_user("vis_blocked")

        # owner <-> connection (reciprocal, as accept_connection_request does)
        Connection.objects.create(user=self.owner, partner=self.connection)
        Connection.objects.create(user=self.connection, partner=self.owner)

        # owner and circle_mate share a training circle
        circle = TrainingCircle.objects.create(name="Track Club", owner=self.owner)
        for user in (self.owner, self.circle_mate):
            TrainingCircleMember.objects.create(
                circle=circle, user=user,
                status=TrainingCircleMember.Status.ACTIVE,
            )

        # stranger blocked the owner
        Block.objects.create(blocker=self.stranger, blocked=self.owner)

        self.posts = {
            vis: Post.objects.create(
                author=self.owner,
                body=f"{vis} post",
                post_type=Post.PostType.MOTIVATION,
                status=Post.Status.PUBLISHED,
                visibility=vis,
            )
            for vis in (
                Post.Visibility.PUBLIC,
                Post.Visibility.CONNECTIONS,
                Post.Visibility.CIRCLE,
                Post.Visibility.PRIVATE,
            )
        }

    def _visible_bodies(self, user):
        qs = self.visible_to_user(
            self.Post.objects.all(), user, owner_field="author"
        )
        return {p.visibility for p in qs}

    def test_owner_sees_everything(self):
        self.assertEqual(
            self._visible_bodies(self.owner),
            set(self.posts.keys()),
        )

    def test_connection_sees_public_and_connections_only(self):
        self.assertEqual(
            self._visible_bodies(self.connection),
            {
                self.Post.Visibility.PUBLIC,
                self.Post.Visibility.CONNECTIONS,
            },
        )

    def test_circle_mate_sees_public_and_circle_only(self):
        self.assertEqual(
            self._visible_bodies(self.circle_mate),
            {
                self.Post.Visibility.PUBLIC,
                self.Post.Visibility.CIRCLE,
            },
        )

    def test_stranger_sees_public_only_and_block_excludes(self):
        # stranger blocked owner -> even the public post is hidden
        self.assertEqual(self._visible_bodies(self.stranger), set())

    def test_unblocked_stranger_sees_public_only(self):
        from connections.models import Block

        Block.objects.filter(blocker=self.stranger).delete()
        self.assertEqual(
            self._visible_bodies(self.stranger),
            {self.Post.Visibility.PUBLIC},
        )

    def test_anonymous_sees_public_only(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertEqual(
            self._visible_bodies(AnonymousUser()),
            {self.Post.Visibility.PUBLIC},
        )
