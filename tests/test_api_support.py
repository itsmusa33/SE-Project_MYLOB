import unittest
from datetime import datetime, timedelta, timezone

from mylob.api.security import JwtTokenService
from mylob.api.settings import Settings
from mylob.application.errors import Unauthorized

SECRET = "x" * 40


class JwtTests(unittest.TestCase):
    def test_round_trip(self):
        svc = JwtTokenService(SECRET, 5)
        self.assertEqual(svc.verify(svc.create_token(42)), 42)
        claims = svc.verify_claims(svc.create_token(42))
        self.assertEqual(claims.user_id, 42)
        self.assertFalse(claims.is_admin)
        admin_claims = svc.verify_claims(svc.create_token(7, role="admin"))
        self.assertEqual(admin_claims.user_id, 7)
        self.assertTrue(admin_claims.is_admin)

    def test_expired_token_rejected(self):
        svc = JwtTokenService(SECRET, 5)
        old = svc.create_token(1, now=datetime.now(timezone.utc) - timedelta(hours=2))
        with self.assertRaises(Unauthorized):
            svc.verify(old)

    def test_tampered_or_foreign_token_rejected(self):
        a, b = JwtTokenService(SECRET), JwtTokenService("y" * 40)
        with self.assertRaises(Unauthorized):
            a.verify(b.create_token(1))
        with self.assertRaises(Unauthorized):
            a.verify("garbage.token.value")

    def test_short_secret_refused(self):
        with self.assertRaises(ValueError):
            JwtTokenService("short")


class SettingsTests(unittest.TestCase):
    def test_defaults_match_srs(self):
        s = Settings.from_env({})
        w = s.feed.weights
        self.assertEqual((w.w_interest, w.w_recency, w.w_engagement, w.w_follow), (0.40, 0.25, 0.20, 0.15))
        self.assertEqual(s.feed.half_life_hours, 48)
        self.assertEqual(s.feed.cache_ttl_seconds, 60)

    def test_invalid_weights_fail_at_startup(self):                 # FR-15
        with self.assertRaises(ValueError):
            Settings.from_env({"MYLOB_W_INTEREST": "0.9"})

    def test_production_requires_secret_and_disables_debug(self):
        with self.assertRaises(RuntimeError):
            Settings.from_env({"MYLOB_ENV": "production"})
        s = Settings.from_env({"MYLOB_ENV": "production", "MYLOB_JWT_SECRET": "z" * 40})
        self.assertFalse(s.allow_feed_debug)

    def test_database_url_fallback_and_driver_normalization(self):
        s_pg = Settings.from_env({"DATABASE_URL": "postgresql://u:p@h:5432/db"})
        self.assertEqual(s_pg.database_url, "postgresql+psycopg://u:p@h:5432/db")

        s_short = Settings.from_env({"DATABASE_URL": "postgres://u:p@h:5432/db"})
        self.assertEqual(s_short.database_url, "postgresql+psycopg://u:p@h:5432/db")

        s_override = Settings.from_env({
            "DATABASE_URL": "postgres://ignored:p@h:5432/db",
            "MYLOB_DATABASE_URL": "postgresql+psycopg://winner:p@h:5432/db",
        })
        self.assertEqual(s_override.database_url, "postgresql+psycopg://winner:p@h:5432/db")


if __name__ == "__main__":
    unittest.main()
