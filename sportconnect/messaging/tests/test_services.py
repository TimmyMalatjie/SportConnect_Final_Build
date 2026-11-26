"""Service and view tests for conversation membership and message lifecycle."""

import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from connections.models import Connection, Follow
from messaging.models import (
    Conversation,
    ConversationParticipant,
    MessageRequest,
)
from messaging.services import (
    can_message_directly,
    create_conversation,
    edit_message,
    leave_conversation,
    request_message,
    send_message,
    update_group_conversation,
)

User = get_user_model()


class ConversationMembershipTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice", password="x")
        self.bob = User.objects.create_user(username="bob", password="x")
        self.carol = User.objects.create_user(username="carol", password="x")
        self.group = create_conversation(
            Conversation.Kind.GROUP, self.alice, [self.bob, self.carol],
            title="Crew",
        )

    def test_leave_marks_participant_left(self):
        leave_conversation(self.bob, self.group)
        participant = self.group.participants.get(user=self.bob)
        self.assertIsNotNone(participant.left_at)

    def test_leave_promotes_new_admin(self):
        leave_conversation(self.alice, self.group)
        heir = self.group.participants.get(user=self.bob)
        self.assertEqual(heir.role, ConversationParticipant.Role.ADMIN)

    def test_update_group_renames_and_syncs_members(self):
        dave = User.objects.create_user(username="dave", password="x")
        update_group_conversation(
            self.group, self.alice, title="New name",
            add_users=[dave], remove_users=[self.carol],
        )
        self.group.refresh_from_db()
        self.assertEqual(self.group.title, "New name")
        self.assertTrue(
            self.group.participants.get(user=dave).is_active
        )
        self.assertFalse(
            self.group.participants.get(user=self.carol).is_active
        )

    def test_update_group_requires_admin(self):
        with self.assertRaises(PermissionError):
            update_group_conversation(
                self.group, self.bob, title="Hijack",
                add_users=[], remove_users=[],
            )


class MessageRequestGateTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice2", password="x")
        self.bob = User.objects.create_user(username="bob2", password="x")

    def test_strangers_cannot_dm_directly(self):
        self.assertFalse(can_message_directly(self.alice, self.bob))

    def test_connected_users_can_dm(self):
        Connection.objects.create(user=self.alice, partner=self.bob)
        self.assertTrue(can_message_directly(self.alice, self.bob))

    def test_follow_either_direction_allows_dm(self):
        from django.contrib.contenttypes.models import ContentType
        ct = ContentType.objects.get_for_model(User)
        Follow.objects.create(user=self.bob, content_type=ct, object_id=self.alice.pk)
        self.assertTrue(can_message_directly(self.alice, self.bob))

    def test_request_message_is_idempotent(self):
        first = request_message(self.alice, self.bob, message="hi")
        second = request_message(self.alice, self.bob, message="hi again")
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(
            MessageRequest.objects.filter(
                sender=self.alice, recipient=self.bob
            ).count(),
            1,
        )
        self.assertEqual(second.status, MessageRequest.Status.PENDING)


class ConversationViewTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="v_alice", password="x")
        self.bob = User.objects.create_user(username="v_bob", password="x")
        self.conversation = create_conversation(
            Conversation.Kind.DIRECT, self.alice, [self.bob]
        )
        self.message = send_message(self.alice, self.conversation, body="hey")

    def test_list_requires_login(self):
        response = self.client.get(reverse("messaging:conversation_list"))
        self.assertEqual(response.status_code, 302)

    def test_list_shows_unread_and_preview(self):
        self.client.force_login(self.bob)
        response = self.client.get(reverse("messaging:conversation_list"))
        row = response.context["conversation_rows"][0]
        self.assertEqual(row["unread_count"], 1)
        self.assertEqual(row["last_message"].body, "hey")

    def test_read_marks_conversation_read(self):
        self.client.force_login(self.bob)
        self.client.get(self.conversation.get_absolute_url())
        participant = self.conversation.participants.get(user=self.bob)
        self.assertIsNotNone(participant.last_read_at)

    def test_sender_can_delete_own_message(self):
        self.client.force_login(self.alice)
        url = reverse(
            "messaging:message_delete", kwargs={"public_id": self.message.public_id}
        )
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.message.refresh_from_db()
        self.assertIsNotNone(self.message.deleted_at)

    def test_non_sender_cannot_delete_message(self):
        self.client.force_login(self.bob)
        url = reverse(
            "messaging:message_delete", kwargs={"public_id": self.message.public_id}
        )
        self.client.post(url)
        self.message.refresh_from_db()
        self.assertIsNone(self.message.deleted_at)

    def test_participant_can_leave(self):
        self.client.force_login(self.bob)
        url = reverse(
            "messaging:conversation_leave",
            kwargs={"public_id": self.conversation.public_id},
        )
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        participant = self.conversation.participants.get(user=self.bob)
        self.assertIsNotNone(participant.left_at)
        # Conversation no longer visible to bob
        response = self.client.get(self.conversation.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_new_message_to_stranger_creates_request(self):
        stranger = User.objects.create_user(username="stranger", password="x")
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse("messaging:conversation_create"),
            {"recipient": stranger.pk, "message": "hello?"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            MessageRequest.objects.filter(
                sender=self.alice, recipient=stranger
            ).exists()
        )


class GroupUpdateViewTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="g_alice", password="x")
        self.bob = User.objects.create_user(username="g_bob", password="x")
        self.carol = User.objects.create_user(username="g_carol", password="x")
        self.group = create_conversation(
            Conversation.Kind.GROUP, self.alice, [self.bob, self.carol],
            title="Crew",
        )
        self.url = reverse(
            "messaging:conversation_update",
            kwargs={"public_id": self.group.public_id},
        )

    def test_admin_can_open_update_page(self):
        self.client.force_login(self.alice)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_member_cannot_open_update_page(self):
        self.client.force_login(self.bob)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_update_group(self):
        self.client.force_login(self.alice)
        response = self.client.post(self.url, {
            "title": "Renamed",
            "add_members": [],
            "remove_members": [self.carol.pk],
        })
        self.assertEqual(response.status_code, 302)
        self.group.refresh_from_db()
        self.assertEqual(self.group.title, "Renamed")
        self.assertFalse(
            self.group.participants.get(user=self.carol).is_active
        )


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class MessageContentTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="m_alice", password="x")
        self.bob = User.objects.create_user(username="m_bob", password="x")
        self.conversation = create_conversation(
            Conversation.Kind.DIRECT, self.alice, [self.bob]
        )
        self.message = send_message(
            self.alice, self.conversation, body="original"
        )

    def test_sender_can_edit_message(self):
        edit_message(self.alice, self.message, "edited body")
        self.message.refresh_from_db()
        self.assertEqual(self.message.body, "edited body")
        self.assertIsNotNone(self.message.edited_at)

    def test_non_sender_cannot_edit_message(self):
        with self.assertRaises(PermissionError):
            edit_message(self.bob, self.message, "hijack")

    def test_edit_view_updates_message(self):
        self.client.force_login(self.alice)
        url = reverse(
            "messaging:message_edit",
            kwargs={"public_id": self.message.public_id},
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.client.post(url, {"body": "via view"})
        self.message.refresh_from_db()
        self.assertEqual(self.message.body, "via view")

    def test_post_with_attachment_creates_message_attachment(self):
        self.client.force_login(self.alice)
        upload = SimpleUploadedFile(
            "photo.png", b"\x89PNG" + b"0" * 100,
            content_type="image/png",
        )
        self.client.post(
            self.conversation.get_absolute_url(),
            {"body": "look", "attachments": upload},
        )
        message = self.conversation.messages.latest("created_at")
        self.assertEqual(message.attachments.count(), 1)
        self.assertTrue(message.attachments.first().media.is_image)

    def test_post_with_only_attachment_sends_message(self):
        self.client.force_login(self.alice)
        upload = SimpleUploadedFile(
            "doc.pdf", b"%PDF-1.4 fake", content_type="application/pdf"
        )
        self.client.post(
            self.conversation.get_absolute_url(),
            {"body": "", "attachments": upload},
        )
        message = self.conversation.messages.latest("created_at")
        self.assertEqual(message.body, "")
        self.assertEqual(message.attachments.count(), 1)

    def test_voice_endpoint_creates_voice_note(self):
        self.client.force_login(self.alice)
        audio = SimpleUploadedFile(
            "voice-note.webm", b"\x1a\x45\xdf\xa3" + b"0" * 2000,
            content_type="audio/webm",
        )
        url = reverse(
            "messaging:conversation_send_voice",
            kwargs={"public_id": self.conversation.public_id},
        )
        response = self.client.post(url, {"audio": audio})
        self.assertEqual(response.status_code, 302)
        message = self.conversation.messages.latest("created_at")
        self.assertEqual(message.kind, "voice_note")
        self.assertIsNotNone(message.voice_note)
        self.assertTrue(message.voice_note.is_audio or message.voice_note.mime_type.startswith("audio/"))

    def test_user_picker_excludes_self_and_filters(self):
        self.client.force_login(self.alice)
        url = reverse("messaging:conversation_create")
        response = self.client.get(url)
        ids = [u.pk for u in response.context["form"].fields["recipient"].queryset]
        self.assertNotIn(self.alice.pk, ids)
        self.assertIn(self.bob.pk, ids)
        response = self.client.get(url, {"q": "m_bob"})
        ids = [u.pk for u in response.context["form"].fields["recipient"].queryset]
        self.assertEqual(ids, [self.bob.pk])
