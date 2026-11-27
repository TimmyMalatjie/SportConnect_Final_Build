"""Read-replica router.

Routes read queries for lag-tolerant apps to the ``replica`` database
when ``DATABASE_REPLICA_URL`` is configured. Writes and migrations always
go to ``default``. Apps opt in via ``REPLICA_READ_APPS`` — only add apps
whose reads tolerate replication lag (analytics, logs, impressions).
Never add apps with read-after-write consistency requirements
(bookings, payments, auth, messaging).
"""
from django.conf import settings


class ReplicaReadRouter:
    def _replica_apps(self):
        return set(getattr(settings, "REPLICA_READ_APPS", ()))

    def db_for_read(self, model, **hints):
        if "replica" in getattr(settings, "DATABASES", {}) \
                and model._meta.app_label in self._replica_apps():
            return "replica"
        return None

    def db_for_write(self, model, **hints):
        return None

    def allow_relation(self, obj1, obj2, **hints):
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        return db == "default"
