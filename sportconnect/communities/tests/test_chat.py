from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from communities.models import Community
from communities.services import join_community
from messaging.models import Conversation
from messaging.services import get_or_create_community_conversation

User = get_user_model()


class CommunityChatTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="cowner", password="pw")
        self.member = User.objects.create_user(username="cmember", password="pw")
        self.outsider = User.objects.create_user(username="coutsider", password="pw")
        self.community = Community.objects.create(
            name="Trail Talk", community_type="location",
            join_policy="public", owner=self.owner,
        )
        join_community(self.member, self.community)

    def test_member_gets_or_creates_conversation(self):
        conv1 = get_or_create_community_conversation(self.community, self.member)
        conv2 = get_or_create_community_conversation(self.community, self.owner)
        self.assertEqual(conv1.pk, conv2.pk)
        self.assertEqual(conv1.community, self.community)
        self.assertEqual(conv1.kind, Conversation.Kind.GROUP)

    def test_outsider_denied(self):
        with self.assertRaises(PermissionError):
            get_or_create_community_conversation(self.community, self.outsider)

    def test_chat_view_redirects_member(self):
        self.client.force_login(self.member)
        response = self.client.get(
            reverse("communities:community_chat", kwargs={"slug": self.community.slug})
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/messaging/", response.url)

    def test_chat_view_denies_outsider(self):
        self.client.force_login(self.outsider)
        response = self.client.get(
            reverse("communities:community_chat", kwargs={"slug": self.community.slug})
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(self.community.slug, response.url)
