from __future__ import annotations

import unittest
import tempfile
import hashlib
import hmac
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import httpx
from sqlalchemy.dialects import postgresql
from fastapi.testclient import TestClient
from fastapi import HTTPException
from starlette.responses import Response

from miniapp.api import create_app
from miniapp.auth import require_accompaniment, require_cabinet
from miniapp.booking import ConsentSelection, CreateOrderPayload, _order_fingerprint
from miniapp.config import CoreSettings
from miniapp.migrate import _dsn, migration_files
from miniapp.models import BookingReservation, Order
from miniapp.security import verify_telegram_init_data
from miniapp.worker import claim_job, finish_job


class MiniAppConfigurationTestCase(unittest.TestCase):
    def test_admin_ids_are_parsed_from_optional_comma_separated_adm_ids(self) -> None:
        settings = CoreSettings.load({
            "APP_ENV": "testing",
            "ADM_IDS": "123456789, 987654321",
        })
        self.assertEqual(settings.admin_telegram_ids, (123456789, 987654321))

        no_admins = CoreSettings.load({"APP_ENV": "testing", "ADM_IDS": ""})
        self.assertEqual(no_admins.admin_telegram_ids, ())
        no_admins.validate_for_runtime()

        production_without_admin_ids = CoreSettings.load({
            "APP_ENV": "production",
            "MINIAPP_DATABASE_URL": "postgresql+asyncpg://synthetic:synthetic@127.0.0.1:5432/anar_test_config",
            "SECRET_KEY": "synthetic-production-secret-with-more-than-32-bytes",
            "TELEGRAM_BOT_TOKEN": "synthetic-token",
            "MINIAPP_URL": "https://miniapp.example.test",
            "MINIAPP_SESSION_COOKIE_SECURE": "true",
            "ADM_IDS": "",
        })
        production_without_admin_ids.validate_for_runtime()

    def test_postgres_url_is_normalized_for_async_driver(self) -> None:
        settings = CoreSettings.load({
            "APP_ENV": "testing",
            "MINIAPP_DATABASE_URL": "postgresql://synthetic:synthetic@localhost:5432/miniapp_test",
        })

        self.assertEqual(
            settings.database_url,
            "postgresql+asyncpg://synthetic:synthetic@localhost:5432/miniapp_test",
        )
        settings.validate_for_runtime()

    def test_invalid_database_driver_fails_closed(self) -> None:
        settings = CoreSettings.load({
            "APP_ENV": "testing",
            "MINIAPP_DATABASE_URL": "mysql://invalid/miniapp_test",
        })

        with self.assertRaisesRegex(ValueError, "PostgreSQL"):
            settings.validate_for_runtime()

    def test_production_requires_database_bot_https_and_secure_cookie(self) -> None:
        settings = CoreSettings.load({
            "APP_ENV": "production",
            "SECRET_KEY": "synthetic-production-test-secret-long-enough",
            "TELEGRAM_BOT_TOKEN": "123456:synthetic-production-test-token",
            "MINIAPP_URL": "https://example.test/miniapp/",
            "MINIAPP_SESSION_COOKIE_SECURE": "true",
            "MINIAPP_DATABASE_URL": "",
        })

        with self.assertRaisesRegex(ValueError, "MINIAPP_DATABASE_URL"):
            settings.validate_for_runtime()

    def test_ttl_values_are_bounded(self) -> None:
        with self.assertRaisesRegex(ValueError, "TELEGRAM_INIT_DATA_TTL_SECONDS"):
            CoreSettings.load({
                "APP_ENV": "testing",
                "TELEGRAM_INIT_DATA_TTL_SECONDS": "5",
            })


class MiniAppHealthTestCase(unittest.TestCase):
    def setUp(self) -> None:
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": ""})
        self.client = TestClient(create_app(settings))

    def test_liveness_does_not_require_postgres(self) -> None:
        response = self.client.get("/health/live")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_readiness_fails_closed_when_postgres_is_not_configured(self) -> None:
        response = self.client.get("/health/ready")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "PostgreSQL не настроен")

    def test_fastapi_serves_both_frontends_and_allows_telegram_sdk(self) -> None:
        miniapp = self.client.get("/miniapp/")
        admin = self.client.get("/admin/")
        login = self.client.get("/admin/login")
        asset = self.client.get("/miniapp/assets/theme.css")
        admin_script = self.client.get("/admin/assets/admin.js")
        console_script = self.client.get("/admin/assets/admin-console.js")
        login_script = self.client.get("/admin/assets/login.js")

        self.assertEqual(miniapp.status_code, 200)
        self.assertEqual(admin.status_code, 200)
        self.assertEqual(login.status_code, 200)
        self.assertEqual(asset.status_code, 200)
        self.assertEqual(admin_script.status_code, 200)
        self.assertEqual(console_script.status_code, 200)
        self.assertEqual(login_script.status_code, 200)
        for page, prefix in ((miniapp, "/miniapp/assets"), (admin, "/admin/assets")):
            csp = page.headers["content-security-policy"]
            self.assertIn("script-src 'self'", csp)
            self.assertIn("font-src 'self'", csp)
            self.assertNotIn("fonts.googleapis.com", csp)
            self.assertNotIn("fonts.gstatic.com", csp)
            self.assertNotIn("https://telegram.org/js/", page.text)
            self.assertRegex(page.text, rf"{prefix}/[a-f0-9]{{64}}/telegram-web-app\.js")
            self.assertEqual(page.headers["cache-control"], "no-store")
            version = re.search(rf"{prefix}/([a-f0-9]{{64}})/telegram-web-app\.js", page.text).group(1)
            font = self.client.get(f"{prefix}/{version}/manrope-cyrillic.woff2")
            self.assertEqual(font.status_code, 200)
            self.assertEqual(font.headers["content-type"], "font/woff2")
            self.assertIn("immutable", font.headers["cache-control"])
        self.assertRegex(miniapp.text, r"/miniapp/assets/[a-f0-9]{64}/dna-background\.js")
        self.assertIn('window.location.assign("/miniapp/")', admin_script.text)
        self.assertIn('window.location.assign("/miniapp/")', console_script.text)
        self.assertEqual(self.client.get("/admin/login", follow_redirects=False).headers["location"], "/miniapp/")
        self.assertNotIn('window.location.assign("/login")', console_script.text)
        self.assertIn('window.location.assign("/admin/")', login_script.text)


class MiniAppMigrationHelperTestCase(unittest.TestCase):
    def test_dsn_removes_sqlalchemy_async_driver_marker(self) -> None:
        self.assertEqual(
            _dsn("postgresql+asyncpg://synthetic:synthetic@localhost/miniapp_test"),
            "postgresql://synthetic:synthetic@localhost/miniapp_test",
        )

    def test_dsn_accepts_plain_postgres_url(self) -> None:
        value = "postgresql://synthetic:synthetic@localhost/miniapp_test"

        self.assertEqual(_dsn(value), value)

    def test_dsn_rejects_non_postgres_url(self) -> None:
        with self.assertRaisesRegex(ValueError, "PostgreSQL"):
            _dsn("mysql://invalid/miniapp_test")

    def test_migration_files_are_ordered_and_invalid_names_are_ignored(self) -> None:
        with tempfile.TemporaryDirectory(prefix="miniapp-migrations-test-") as temp_dir:
            directory = Path(temp_dir)
            expected = [directory / "001_initial.sql", directory / "010_payments.sql"]
            for path in (directory / "010_payments.sql", directory / "001_initial.sql"):
                path.write_text("SELECT 1;\n", encoding="utf-8")
            (directory / "not_a_migration.sql").write_text("ignored", encoding="utf-8")
            (directory / "011_Uppercase.sql").write_text("ignored", encoding="utf-8")
            (directory / "012_suffix.sql.bak").write_text("ignored", encoding="utf-8")
            (directory / "013_directory.sql").mkdir()

            self.assertEqual(migration_files(directory), expected)

    def test_migration_files_reject_duplicate_versions(self) -> None:
        with tempfile.TemporaryDirectory(prefix="miniapp-migrations-test-") as temp_dir:
            directory = Path(temp_dir)
            (directory / "001_initial.sql").write_text("SELECT 1;\n", encoding="utf-8")
            (directory / "001_duplicate.sql").write_text("SELECT 2;\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "повторяющиеся версии"):
                migration_files(directory)


class MiniAppSchemaInvariantTestCase(unittest.TestCase):
    def test_partial_refund_is_an_allowed_order_state_in_migration(self) -> None:
        migration = (Path(__file__).resolve().parents[1] / "miniapp" / "migrations" / "001_initial.sql").read_text(encoding="utf-8")
        order_table = migration.split("CREATE TABLE orders", 1)[1].split("CREATE TABLE payment_attempts", 1)[0]

        self.assertIn("payment_state TEXT NOT NULL DEFAULT 'unpaid'", order_table)
        self.assertIn("'partial_refund'", order_table)
        self.assertIn("'refunded'", order_table)

    def test_reservations_allow_multiple_historical_rows_per_order(self) -> None:
        table = BookingReservation.__table__
        unique_column_sets = {
            tuple(column.name for column in constraint.columns)
            for constraint in table.constraints
            if constraint.__class__.__name__ == "UniqueConstraint"
        }
        migration = (Path(__file__).resolve().parents[1] / "miniapp" / "migrations" / "001_initial.sql").read_text(encoding="utf-8")
        reservation_table = migration.split("CREATE TABLE booking_reservations", 1)[1].split("CREATE TABLE consultations", 1)[0]

        self.assertNotIn(("order_id",), unique_column_sets)
        self.assertIn("idx_booking_reservations_order", {index.name for index in table.indexes})
        self.assertNotIn("UNIQUE (order_id)", reservation_table)
        self.assertIn("CREATE INDEX idx_booking_reservations_order ON booking_reservations(order_id)", migration)


def signed_init_data(bot_token: str, *, auth_date: int, user_id: int = 123456) -> str:
    values = {
        "auth_date": str(auth_date),
        "query_id": "synthetic-query-id",
        "user": json.dumps({"id": user_id, "first_name": "Test", "username": "synthetic"}, separators=(",", ":")),
    }
    check_string = "\n".join(f"{key}={values[key]}" for key in sorted(values))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    values["hash"] = hmac.new(secret_key, check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    return urlencode(values)


class MiniAppTelegramVerificationTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.bot_token = "synthetic-bot-token:123456"
        self.now = 1_700_000_000

    def test_valid_signature_returns_telegram_identity(self) -> None:
        raw = signed_init_data(self.bot_token, auth_date=self.now)

        identity = verify_telegram_init_data(raw, self.bot_token, now=self.now)

        self.assertEqual(identity.user_id, 123456)
        self.assertEqual(identity.first_name, "Test")
        self.assertEqual(identity.username, "synthetic")
        self.assertEqual(identity.auth_date, self.now)

    def test_changed_user_data_is_rejected(self) -> None:
        raw = signed_init_data(self.bot_token, auth_date=self.now).replace("123456", "654321")

        with self.assertRaisesRegex(ValueError, "Подпись Telegram"):
            verify_telegram_init_data(raw, self.bot_token, now=self.now)

    def test_stale_and_far_future_auth_dates_are_rejected(self) -> None:
        stale = signed_init_data(self.bot_token, auth_date=self.now - 301)
        future = signed_init_data(self.bot_token, auth_date=self.now + 31)

        with self.subTest("stale"), self.assertRaisesRegex(ValueError, "Срок входа"):
            verify_telegram_init_data(stale, self.bot_token, now=self.now, max_age_seconds=300)
        with self.subTest("future"), self.assertRaisesRegex(ValueError, "Срок входа"):
            verify_telegram_init_data(future, self.bot_token, now=self.now, future_skew_seconds=30)

    def test_duplicate_query_key_is_rejected(self) -> None:
        raw = signed_init_data(self.bot_token, auth_date=self.now) + "&auth_date=1700000000"

        with self.assertRaisesRegex(ValueError, "Некорректные данные"):
            verify_telegram_init_data(raw, self.bot_token, now=self.now)


class MiniAppOrderFingerprintTestCase(unittest.TestCase):
    def test_consent_order_does_not_change_order_fingerprint(self) -> None:
        first = CreateOrderPayload(
            service_id=5,
            slot_id=12,
            timezone="Europe/Moscow",
            age_confirmed=True,
            consents=[ConsentSelection(document_id=1, version="v1"), ConsentSelection(document_id=2, version="v3")],
        )
        second = CreateOrderPayload(
            service_id=5,
            slot_id=12,
            timezone="Europe/Moscow",
            age_confirmed=True,
            consents=[ConsentSelection(document_id=2, version="v3"), ConsentSelection(document_id=1, version="v1")],
        )

        self.assertEqual(_order_fingerprint(first), _order_fingerprint(second))

    def test_changed_slot_changes_order_fingerprint(self) -> None:
        first = CreateOrderPayload(
            service_id=5,
            slot_id=12,
            timezone="Europe/Moscow",
            age_confirmed=True,
            consents=[ConsentSelection(document_id=1, version="v1")],
        )
        second = CreateOrderPayload(
            service_id=5,
            slot_id=13,
            timezone="Europe/Moscow",
            age_confirmed=True,
            consents=[ConsentSelection(document_id=1, version="v1")],
        )

        self.assertNotEqual(_order_fingerprint(first), _order_fingerprint(second))


class MiniAppAccessGateTestCase(unittest.IsolatedAsyncioTestCase):
    def make_session(self, grants: list[str]) -> AsyncMock:
        session = AsyncMock()
        session.scalar.return_value = 1 if "cabinet" in grants else None
        return session

    async def test_cabinet_requires_active_cabinet_grant(self) -> None:
        user = SimpleNamespace(id=17)

        with self.assertRaises(HTTPException) as raised:
            await require_cabinet(user, self.make_session(["consultation"]))

        self.assertEqual(raised.exception.status_code, 403)

    async def test_consultation_grant_allows_cabinet_but_not_accompaniment(self) -> None:
        user = SimpleNamespace(id=17)
        session = self.make_session(["cabinet", "consultation"])

        await require_cabinet(user, session)
        with patch("miniapp.auth.paid_programs", new_callable=AsyncMock, return_value=[]) as paid:
            with self.assertRaises(HTTPException) as raised:
                await require_accompaniment(user, session)
            paid.assert_awaited_once_with(session, user.id, lock=False)

        self.assertEqual(raised.exception.status_code, 403)
        session.scalar.assert_awaited_once()

    async def test_current_paid_program_allows_accompaniment(self) -> None:
        session = self.make_session(["cabinet", "accompaniment"])
        with patch("miniapp.auth.paid_programs", new_callable=AsyncMock, return_value=[object()]) as paid:
            self.assertEqual(len(await require_accompaniment(SimpleNamespace(id=17), session)), 1)
            paid.assert_awaited_once_with(session, 17, lock=False)


class _AsyncTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, _exc_type, _exc, _traceback):
        return False


_USE_JOB = object()


class _FakeWorkerSession:
    def __init__(self, job, *, scalar_result=_USE_JOB) -> None:
        self.job = job
        self.scalar_result = scalar_result
        self.statement = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, _exc_type, _exc, _traceback):
        return False

    def begin(self):
        return _AsyncTransaction()

    async def scalar(self, statement):
        self.statement = statement
        return self.job if self.scalar_result is _USE_JOB else self.scalar_result


class MiniAppWorkerClaimTestCase(unittest.IsolatedAsyncioTestCase):
    fixed_now = datetime(2025, 5, 6, 12, 0, tzinfo=timezone.utc)

    def make_job(self, **overrides):
        fields = {
            "id": uuid.uuid4(),
            "status": "pending",
            "attempts": 0,
            "max_attempts": 5,
            "lock_token": None,
            "locked_until": None,
            "job_type": "notification",
            "payload": {"user_id": 8, "text": "Synthetic notification"},
            "run_at": self.fixed_now - timedelta(seconds=1),
            "next_attempt_at": None,
            "created_at": self.fixed_now - timedelta(minutes=1),
            "updated_at": self.fixed_now - timedelta(minutes=1),
            "completed_at": None,
            "last_error": None,
        }
        fields.update(overrides)
        return SimpleNamespace(**fields)

    def make_factory(self, job):
        sessions: list[_FakeWorkerSession] = []

        def factory():
            session = _FakeWorkerSession(job)
            sessions.append(session)
            return session

        return factory, sessions

    async def test_claim_persists_bounded_lease_and_uses_skip_locked(self) -> None:
        job = self.make_job()
        factory, sessions = self.make_factory(job)

        with patch("miniapp.worker._utcnow", return_value=self.fixed_now):
            claimed = await claim_job(factory, lease_seconds=45)

        self.assertIsNotNone(claimed)
        self.assertEqual(job.status, "running")
        self.assertEqual(job.attempts, 1)
        self.assertEqual(job.locked_until, self.fixed_now + timedelta(seconds=45))
        self.assertEqual(job.lock_token, claimed["lock_token"])
        self.assertEqual(claimed["payload"], {"user_id": 8, "text": "Synthetic notification"})
        self.assertTrue(sessions[0].statement._for_update_arg.skip_locked)

    async def test_expired_running_lease_can_be_reclaimed(self) -> None:
        expired_token = uuid.uuid4()
        job = self.make_job(
            status="running",
            attempts=1,
            lock_token=expired_token,
            locked_until=self.fixed_now - timedelta(seconds=1),
        )
        factory, _ = self.make_factory(job)

        with patch("miniapp.worker._utcnow", return_value=self.fixed_now):
            claimed = await claim_job(factory, lease_seconds=120)

        self.assertIsNotNone(claimed)
        self.assertEqual(job.attempts, 2)
        self.assertNotEqual(claimed["lock_token"], expired_token)
        self.assertEqual(job.locked_until, self.fixed_now + timedelta(seconds=120))

    async def test_claim_exhausted_job_marks_failed_without_running_it(self) -> None:
        job = self.make_job(attempts=5, max_attempts=5)
        factory, _ = self.make_factory(job)

        with patch("miniapp.worker._utcnow", return_value=self.fixed_now):
            claimed = await claim_job(factory)

        self.assertIsNone(claimed)
        self.assertEqual(job.status, "failed")
        self.assertEqual(job.attempts, 5)
        self.assertIsNone(job.lock_token)


class MiniAppWorkerFinishTestCase(unittest.IsolatedAsyncioTestCase):
    fixed_now = datetime(2025, 5, 6, 12, 0, tzinfo=timezone.utc)

    def make_factory(self, job):
        session = _FakeWorkerSession(job)
        return lambda: session

    async def test_success_finishes_only_job_owned_by_current_lock_token(self) -> None:
        token = uuid.uuid4()
        job = SimpleNamespace(
            id=uuid.uuid4(), status="running", lock_token=token, locked_until=self.fixed_now + timedelta(seconds=60),
            updated_at=None, completed_at=None, last_error="old error", attempts=1, max_attempts=5,
            next_attempt_at=None,
        )

        with patch("miniapp.worker._utcnow", return_value=self.fixed_now):
            finished = await finish_job(self.make_factory(job), job.id, token)

        self.assertTrue(finished)
        self.assertEqual(job.status, "done")
        self.assertEqual(job.completed_at, self.fixed_now)
        self.assertIsNone(job.lock_token)
        self.assertIsNone(job.locked_until)
        self.assertIsNone(job.last_error)

    async def test_stale_worker_token_cannot_finish_reclaimed_job(self) -> None:
        current_token = uuid.uuid4()
        stale_token = uuid.uuid4()
        job = SimpleNamespace(
            id=uuid.uuid4(), status="running", lock_token=current_token, locked_until=self.fixed_now,
            updated_at=None, completed_at=None, last_error=None, attempts=2, max_attempts=5,
            next_attempt_at=None,
        )

        session = _FakeWorkerSession(job, scalar_result=None)
        finished = await finish_job(lambda: session, job.id, stale_token)

        self.assertFalse(finished)
        self.assertIn(stale_token, session.statement.compile(dialect=postgresql.dialect()).params.values())
        self.assertEqual(job.status, "running")
        self.assertEqual(job.lock_token, current_token)

    async def test_failed_job_uses_deterministic_bounded_backoff(self) -> None:
        token = uuid.uuid4()
        job = SimpleNamespace(
            id=uuid.uuid4(), status="running", lock_token=token, locked_until=self.fixed_now,
            updated_at=None, completed_at=None, last_error=None, attempts=2, max_attempts=5,
            next_attempt_at=None,
        )

        with patch("miniapp.worker._utcnow", return_value=self.fixed_now):
            finished = await finish_job(self.make_factory(job), job.id, token, error="temporary provider outage")

        self.assertTrue(finished)
        self.assertEqual(job.status, "retry")
        self.assertEqual(job.last_error, "temporary provider outage")
        self.assertEqual(job.next_attempt_at, self.fixed_now + timedelta(seconds=20))
        self.assertIsNone(job.lock_token)

    async def test_failure_at_max_attempts_is_terminal_and_error_is_bounded(self) -> None:
        token = uuid.uuid4()
        job = SimpleNamespace(
            id=uuid.uuid4(), status="running", lock_token=token, locked_until=self.fixed_now,
            updated_at=None, completed_at=None, last_error=None, attempts=5, max_attempts=5,
            next_attempt_at=None,
        )

        with patch("miniapp.worker._utcnow", return_value=self.fixed_now):
            finished = await finish_job(self.make_factory(job), job.id, token, error="x" * 450)

        self.assertTrue(finished)
        self.assertEqual(job.status, "failed")
        self.assertEqual(job.last_error, "x" * 400)
        self.assertIsNone(job.lock_token)


class MiniAppRetiredPaymentRoutesTestCase(unittest.TestCase):
    def test_payment_and_webhook_routes_are_absent(self) -> None:
        app = create_app(CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": ""}))
        paths = list(app.openapi()["paths"])
        manual_period_payment = "/api/admin/programs/{program_id}/periods/{period_id}/payment"
        manual_consultation_payment = "/api/admin/consultations/{consultation_id}/payment"
        payment_paths = [path for path in paths if "/payment" in path]
        self.assertCountEqual(payment_paths, [manual_period_payment, manual_consultation_payment])
        for path in payment_paths:
            self.assertEqual(set(app.openapi()["paths"][path]), {"patch"})
        self.assertFalse(any("/yookassa" in path or "/refund" in path or "/webhook" in path for path in paths), paths)


if __name__ == "__main__":
    unittest.main()
