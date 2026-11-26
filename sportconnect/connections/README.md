Owns follows, connections, circles, mentors, blocks and mutes:
Follow, ConnectionRequest, Connection, TrainingCircle,
TrainingCircleMember, TrainingPartnerRequest, MentorshipPairing, Block, Mute
and MutedKeyword. Follow.target is generic (user, team, community, hashtag).
Reads from accounts.User only. services.py exposes follow_target,
unfollow_target, are_connected and is_blocked for other apps.
