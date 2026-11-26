Owns private and group chat: Conversation, ConversationParticipant,
Message, MessageAttachment and MessageRequest. Conversations and messages
expose public_id UUIDs for URLs. Challenge and event chats hold a foreign
key to Conversation from their own apps; livestream chat is public and
belongs to videos.StreamChatMessage. Reads from accounts.User,
communities.Community, events.Event, challenges.Challenge and
media.MediaAsset.
