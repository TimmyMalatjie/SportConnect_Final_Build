from django.contrib.auth import get_user_model
from django.test import TestCase

from messaging.models import Conversation, ConversationParticipant
from teams.models import Team, TeamMembership
from teams.services import (
    add_member,
    get_or_create_team_conversation,
    join_team,
    leave_team,
    revoke_membership,
)

User = get_user_model()


class TeamConversationTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="coach", password="pw")
        self.player = User.objects.create_user(username="player", password="pw")
        self.team = Team.objects.create(
            name="Harbour Runners", manager=self.manager, visibility="public"
        )

    def test_add_member_creates_team_conversation(self):
        membership = add_member(self.team, self.player, actor=self.manager)
        self.assertEqual(membership.status, TeamMembership.Status.ACTIVE)

        conversation = self.team.conversations.get(kind=Conversation.Kind.GROUP)
        self.assertEqual(conversation.title, "Harbour Runners chat")
        participant_users = set(
            conversation.participants.values_list("user_id", flat=True)
        )
        self.assertEqual(
            participant_users, {self.manager.pk, self.player.pk}
        )

    def test_get_or_create_team_conversation_is_idempotent(self):
        add_member(self.team, self.player)
        first = get_or_create_team_conversation(self.team)
        second = get_or_create_team_conversation(self.team)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(self.team.conversations.count(), 1)

    def test_leave_team_marks_chat_participant_left(self):
        add_member(self.team, self.player)
        conversation = self.team.conversations.get()
        leave_team(self.player, self.team)

        participant = ConversationParticipant.objects.get(
            conversation=conversation, user=self.player
        )
        self.assertIsNotNone(participant.left_at)
        self.team.refresh_from_db()
        self.assertEqual(self.team.member_count, 0)

    def test_rejoin_restores_chat_participant(self):
        add_member(self.team, self.player)
        leave_team(self.player, self.team)
        join_team(self.player, self.team)

        conversation = self.team.conversations.get()
        participant = ConversationParticipant.objects.get(
            conversation=conversation, user=self.player
        )
        self.assertIsNone(participant.left_at)

    def test_revoke_membership_removed_decrements_count(self):
        membership = add_member(self.team, self.player)
        self.team.refresh_from_db()
        self.assertEqual(self.team.member_count, 1)

        revoke_membership(membership, TeamMembership.Status.REMOVED)
        self.team.refresh_from_db()
        self.assertEqual(self.team.member_count, 0)
        membership.refresh_from_db()
        self.assertEqual(membership.status, TeamMembership.Status.REMOVED)

        # Second revoke on a non-active membership must not decrement again.
        revoke_membership(membership, TeamMembership.Status.BANNED)
        self.team.refresh_from_db()
        self.assertEqual(self.team.member_count, 0)

    def test_revoke_membership_rejects_invalid_status(self):
        membership = add_member(self.team, self.player)
        with self.assertRaises(ValueError):
            revoke_membership(membership, TeamMembership.Status.ACTIVE)
