# releases

Owns the platform changelog ("What's new"). `ReleaseNote` records are
created and published by staff via `/releases/new/` (or Django admin) and
listed publicly at `/releases/`. `ReleaseNoteView` tracks which users have
opened each note and drives the unread badge on the `whats_new` nav link.

Every merged feature branch should add a ReleaseNote describing the
user-visible change.
