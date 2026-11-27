from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from analytics.models import ContentImpression
from core.db_routers import ReplicaReadRouter
from posts.models import Post


class ReplicaReadRouterTests(SimpleTestCase):
    def setUp(self):
        self.router = ReplicaReadRouter()

    @override_settings(REPLICA_READ_APPS=["analytics"])
    def test_replica_app_reads_route_to_replica(self):
        with patch.dict(
            "django.conf.settings.DATABASES", {"replica": {"ENGINE": "x"}}
        ):
            self.assertEqual(
                self.router.db_for_read(ContentImpression), "replica"
            )

    @override_settings(REPLICA_READ_APPS=["analytics"])
    def test_non_replica_app_reads_stay_on_default(self):
        with patch.dict(
            "django.conf.settings.DATABASES", {"replica": {"ENGINE": "x"}}
        ):
            self.assertIsNone(self.router.db_for_read(Post))

    @override_settings(REPLICA_READ_APPS=["analytics"])
    def test_no_replica_configured_returns_none(self):
        self.assertIsNone(self.router.db_for_read(ContentImpression))

    @override_settings(REPLICA_READ_APPS=["analytics"])
    def test_writes_and_migrations_stay_on_default(self):
        with patch.dict(
            "django.conf.settings.DATABASES", {"replica": {"ENGINE": "x"}}
        ):
            self.assertIsNone(self.router.db_for_write(ContentImpression))
            self.assertFalse(
                self.router.allow_migrate("replica", "analytics")
            )
            self.assertTrue(
                self.router.allow_migrate("default", "analytics")
            )
