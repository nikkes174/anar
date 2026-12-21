from __future__ import annotations

import concurrent.futures
import tempfile
import unittest
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from werkzeug.security import generate_password_hash

from admin_main import create_admin_app
from backend.db_migrations import migrate_database
from backend.booking.time_utils import local_slot_timestamps
from config import Settings
from database import open_connection
from main import create_public_app


ZONE_NAME = "Europe/Moscow"
ZONE = ZoneInfo(ZONE_NAME)


class BookingSystemTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="anar-test-")
        self.database_path = Path(self.temp_dir.name) / "test.sqlite3"
        self.migration_dir = Path(__file__).resolve().parent.parent / "migrations"
        self.assertEqual(migrate_database(self.database_path, self.migration_dir), ["001"])
        overrides = {
            "APP_ENV": "development",
            "DATABASE_PATH": str(self.database_path),
            "CLINIC_TIMEZONE": ZONE_NAME,
            "SECRET_KEY": "test-only-secret-key-with-enough-length-123456789",
            "PRIVACY_POLICY_URL": "https://privacy.example.test/policy",
            "PRIVACY_POLICY_VERSION": "test-v1",
            "PUBLIC_HOST": "127.0.0.1",
            "ADMIN_HOST": "127.0.0.1",
        }
        self.public_app = create_public_app(overrides)
        self.admin_app = create_admin_app(overrides)
        self.public_app.config.update(TESTING=True)
        self.admin_app.config.update(TESTING=True)
        self.public = self.public_app.test_client()
        self.admin = self.admin_app.test_client()
        now = int(datetime.now(ZONE).timestamp())
        self.first_date = (datetime.now(ZONE).date() + timedelta(days=2)).isoformat()
        self.second_date = (datetime.now(ZONE).date() + timedelta(days=3)).isoformat()
        with open_connection(self.database_path) as connection:
            cursor = connection.execute(
                "INSERT INTO admin_users(username, password_hash, is_active, created_at, updated_at) "
                "VALUES (?, ?, 1, ?, ?)",
                ("test-admin", generate_password_hash("strong-test-password", method="scrypt"), now, now),
            )
            self.admin_id = cursor.lastrowid

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def login(self) -> str:
        csrf_response = self.admin.get("/api/admin/auth/csrf")
        self.assertEqual(csrf_response.status_code, 200)
        login_response = self.admin.post(
            "/api/admin/auth/login",
            json={"username": "test-admin", "password": "strong-test-password"},
            headers={"X-CSRF-Token": csrf_response.json["csrf_token"]},
        )
        self.assertEqual(login_response.status_code, 200, login_response.get_json())
        return login_response.json["csrf_token"]

    def create_slot(self, day: str | None = None, start: str = "10:00", end: str = "10:30") -> int:
        csrf = self.login()
        response = self.admin.post(
            "/api/admin/slots",
            json={"date": day or self.first_date, "start": start, "end": end},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.json["slots"][0]["id"]

    def book(self, slot_id: int, *, key: str | None = None, name: str = "Тестовый пациент", client=None):
        return (client or self.public).post(
            "/api/booking/appointments",
            json={
                "slot_id": slot_id,
                "patient_name": name,
                "patient_phone": "+1 (202) 555-0144",
                "consent": True,
                "idempotency_key": key or str(uuid.uuid4()),
            },
        )

    def test_migrations_create_schema_repeatably_and_preserve_data(self) -> None:
        self.assertEqual(migrate_database(self.database_path, self.migration_dir), [])
        with open_connection(self.database_path) as connection:
            self.assertEqual(connection.execute("SELECT username FROM admin_users").fetchone()[0], "test-admin")
            self.assertEqual(connection.execute("SELECT version FROM schema_migrations").fetchone()[0], "001")
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_public_and_admin_apps_are_separated_and_static_paths_are_restricted(self) -> None:
        public_home = self.public.get("/")
        admin_login = self.admin.get("/login")
        self.assertEqual(public_home.status_code, 200)
        self.assertEqual(admin_login.status_code, 200)
        public_home.close()
        admin_login.close()
        self.assertEqual(self.public.get("/api/admin/auth/me").status_code, 404)
        self.assertEqual(self.admin.get("/api/booking/config").status_code, 404)
        self.assertEqual(self.public.get("/instance/anar.sqlite3").status_code, 404)
        self.assertEqual(self.admin.get("/config.py").status_code, 404)
        for path in ("/uslugi/", "/prajs/", "/obo-mne/", "/zapis/"):
            response = self.public.get(path)
            self.assertEqual(response.status_code, 200, path)
            response.close()

    def test_uninitialized_database_returns_service_errors_not_tracebacks(self) -> None:
        uninitialized_path = Path(self.temp_dir.name) / "uninitialized.sqlite3"
        overrides = {
            "APP_ENV": "development",
            "DATABASE_PATH": str(uninitialized_path),
            "CLINIC_TIMEZONE": ZONE_NAME,
            "SECRET_KEY": "test-only-secret-key-with-enough-length-123456789",
            "PRIVACY_POLICY_URL": "https://privacy.example.test/policy",
            "PRIVACY_POLICY_VERSION": "test-v1",
        }
        public = create_public_app(overrides).test_client()
        admin = create_admin_app(overrides).test_client()
        response = public.get(f"/api/booking/availability?from={self.first_date}&to={self.first_date}")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("Traceback", response.get_data(as_text=True))
        admin.set_cookie("anar_admin_session", "invalid-token")
        admin_response = admin.get("/api/admin/auth/me")
        self.assertEqual(admin_response.status_code, 503)
        self.assertNotIn("Traceback", admin_response.get_data(as_text=True))

    def test_public_configuration_and_availability_are_safe_and_uncached(self) -> None:
        config = self.public.get("/api/booking/config")
        self.assertTrue(config.json["booking_enabled"])
        self.assertEqual(config.json["timezone"], ZONE_NAME)
        self.assertEqual(config.headers["Cache-Control"], "no-store")
        slot_id = self.create_slot()
        availability = self.public.get(f"/api/booking/availability?from={self.first_date}&to={self.first_date}")
        self.assertEqual(availability.status_code, 200)
        self.assertEqual(availability.json["dates"][0]["date"], self.first_date)
        self.assertNotIn("patient_name", str(availability.json))
        slots = self.public.get(f"/api/booking/slots?date={self.first_date}")
        self.assertEqual(slots.json["slots"][0]["id"], slot_id)
        self.assertNotIn("patient_phone", str(slots.json))

    def test_booking_requires_privacy_configuration_and_reopening_a_closed_slot(self) -> None:
        unconfigured = create_public_app({
            "APP_ENV": "development",
            "DATABASE_PATH": str(self.database_path),
            "CLINIC_TIMEZONE": ZONE_NAME,
            "SECRET_KEY": "test-only-secret-key-with-enough-length-123456789",
            "PRIVACY_POLICY_URL": "",
            "PRIVACY_POLICY_VERSION": "",
        }).test_client()
        self.assertFalse(unconfigured.get("/api/booking/config").json["booking_enabled"])
        self.assertEqual(self.book(1, client=unconfigured).status_code, 503)

        slot_id = self.create_slot()
        csrf = self.admin.get("/api/admin/auth/me").json["csrf_token"]
        close = self.admin.patch(
            f"/api/admin/slots/{slot_id}", json={"is_available": False}, headers={"X-CSRF-Token": csrf}
        )
        reopen = self.admin.patch(
            f"/api/admin/slots/{slot_id}", json={"is_available": True}, headers={"X-CSRF-Token": csrf}
        )
        self.assertEqual(close.status_code, 200)
        self.assertEqual(reopen.status_code, 200)
        self.assertTrue(reopen.json["is_available"])

    def test_schedule_single_series_conflicts_and_bulk_atomicity(self) -> None:
        csrf = self.login()
        single = self.admin.post(
            "/api/admin/slots",
            json={"date": self.first_date, "start": "10:00", "end": "10:30"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(single.status_code, 201)
        series = self.admin.post(
            "/api/admin/slots/bulk",
            json={"mode": "series", "dates": [self.second_date], "start": "10:00", "end": "11:00", "duration_minutes": 30},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(series.status_code, 201)
        self.assertEqual(len(series.json["slots"]), 2)
        conflict = self.admin.post(
            "/api/admin/slots/bulk",
            json={"mode": "series", "dates": [self.first_date, self.second_date], "start": "10:00", "end": "11:00", "duration_minutes": 30},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(conflict.status_code, 409)
        schedule = self.admin.get(f"/api/admin/schedule?from={self.first_date}&to={self.second_date}")
        self.assertEqual(schedule.status_code, 200)
        self.assertEqual(len(schedule.json["slots"]), 3)

    def test_admin_rejects_overlap_and_past_slots(self) -> None:
        self.login()
        self.create_slot()
        csrf = self.admin.get("/api/admin/auth/me").json["csrf_token"]
        overlap = self.admin.post(
            "/api/admin/slots",
            json={"date": self.first_date, "start": "10:15", "end": "10:45"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(overlap.status_code, 409)
        past = self.admin.post(
            "/api/admin/slots",
            json={"date": (date.today() - timedelta(days=1)).isoformat(), "start": "10:00", "end": "10:30"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(past.status_code, 400)

    def test_booking_success_idempotency_and_key_payload_conflict(self) -> None:
        slot_id = self.create_slot()
        key = str(uuid.uuid4())
        first = self.book(slot_id, key=key)
        second = self.book(slot_id, key=key)
        changed = self.book(slot_id, key=key, name="Другое имя")
        self.assertEqual(first.status_code, 201, first.get_json())
        self.assertEqual(second.status_code, 200, second.get_json())
        self.assertEqual(first.json["booking_id"], second.json["booking_id"])
        self.assertEqual(changed.status_code, 409)
        self.login()
        dashboard = self.admin.get("/api/admin/dashboard")
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.json["upcoming_appointments"], 1)
        self.assertEqual(dashboard.json["upcoming"][0]["duration_minutes"], 30)
        self.assertEqual(dashboard.json["upcoming"][0]["patient_name"], "Тестовый пациент")
        with open_connection(self.database_path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM appointments").fetchone()[0], 1)

    def test_booking_validation_closed_missing_and_past_slots(self) -> None:
        slot_id = self.create_slot()
        csrf = self.login()
        self.assertEqual(
            self.admin.patch(f"/api/admin/slots/{slot_id}", json={"is_available": False}, headers={"X-CSRF-Token": csrf}).status_code,
            200,
        )
        self.assertEqual(self.book(slot_id).status_code, 409)
        self.assertEqual(self.book(999999).status_code, 409)
        invalid = self.public.post(
            "/api/booking/appointments",
            json={"slot_id": slot_id, "patient_name": "A", "patient_phone": "123", "consent": False, "idempotency_key": "bad"},
        )
        self.assertEqual(invalid.status_code, 400)

        past_day = date.today() - timedelta(days=2)
        starts_at, ends_at = local_slot_timestamps(
            past_day,
            datetime.strptime("10:00", "%H:%M").time(),
            datetime.strptime("10:30", "%H:%M").time(),
            ZONE,
        )
        with open_connection(self.database_path) as connection:
            connection.execute(
                "INSERT INTO appointment_slots(starts_at, ends_at, is_available, created_by_admin_id, created_at, updated_at) "
                "VALUES (?, ?, 1, ?, ?, ?)",
                (starts_at, ends_at, self.admin_id, starts_at, starts_at),
            )
            past_slot_id = connection.execute("SELECT id FROM appointment_slots WHERE starts_at = ?", (starts_at,)).fetchone()[0]
        self.assertEqual(self.book(past_slot_id).status_code, 409)

    def test_parallel_booking_allows_only_one_active_record(self) -> None:
        slot_id = self.create_slot()

        def submit(index: int):
            with self.public_app.test_client() as client:
                return client.post(
                    "/api/booking/appointments",
                    json={
                        "slot_id": slot_id,
                        "patient_name": f"Пациент {index}",
                        "patient_phone": "+12025550144",
                        "consent": True,
                        "idempotency_key": str(uuid.uuid4()),
                    },
                ).status_code

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(submit, (1, 2)))
        self.assertCountEqual(statuses, [201, 409])
        with open_connection(self.database_path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM appointments WHERE status='booked'").fetchone()[0], 1)

    def test_close_slot_and_booking_race_preserves_consistent_result(self) -> None:
        slot_id = self.create_slot()
        csrf = self.login()

        def book_now():
            with self.public_app.test_client() as client:
                return client.post(
                    "/api/booking/appointments",
                    json={"slot_id": slot_id, "patient_name": "Гонка", "patient_phone": "+12025550144", "consent": True, "idempotency_key": str(uuid.uuid4())},
                ).status_code

        def close_now():
            with self.admin_app.test_client() as client:
                client.set_cookie("anar_admin_session", self.admin.get_cookie("anar_admin_session").value)
                return client.patch(
                    f"/api/admin/slots/{slot_id}",
                    json={"is_available": False},
                    headers={"X-CSRF-Token": csrf, "Origin": "http://localhost"},
                ).status_code

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            booking_status, close_status = list(pool.map(lambda fn: fn(), (book_now, close_now)))
        self.assertIn(booking_status, {201, 409})
        self.assertEqual(close_status, 200)
        with open_connection(self.database_path) as connection:
            booked = connection.execute("SELECT COUNT(*) FROM appointments WHERE slot_id = ? AND status='booked'", (slot_id,)).fetchone()[0]
            available = connection.execute("SELECT is_available FROM appointment_slots WHERE id = ?", (slot_id,)).fetchone()[0]
        self.assertLessEqual(booked, 1)
        self.assertEqual(available, 0)
        self.assertEqual(booking_status == 201, booked == 1)

    def test_cancel_retains_history_and_reopening_is_explicit(self) -> None:
        slot_id = self.create_slot()
        booking = self.book(slot_id)
        csrf = self.login()
        appointment_id = self.admin.get("/api/admin/appointments?period=all").json["items"][0]["id"]
        cancelled = self.admin.post(
            f"/api/admin/appointments/{appointment_id}/cancel",
            json={"reopen_slot": True},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.get_json())
        self.assertEqual(cancelled.json["status"], "cancelled")
        cancelled_list = self.admin.get("/api/admin/appointments?period=cancelled&q=Тестовый")
        self.assertEqual(cancelled_list.json["total"], 1)
        self.assertEqual(self.book(slot_id).status_code, 201)
        with open_connection(self.database_path) as connection:
            history = connection.execute("SELECT COUNT(*) FROM appointments WHERE slot_id = ?", (slot_id,)).fetchone()[0]
            self.assertEqual(history, 2)

        closed_slot_id = self.create_slot(day=self.second_date)
        closed_booking = self.book(closed_slot_id)
        csrf = self.admin.get("/api/admin/auth/me").json["csrf_token"]
        closed_appointment_id = next(
            item["id"]
            for item in self.admin.get("/api/admin/appointments?period=all").json["items"]
            if item["booking_id"] == closed_booking.json["booking_id"]
        )
        kept_closed = self.admin.post(
            f"/api/admin/appointments/{closed_appointment_id}/cancel",
            json={"reopen_slot": False},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(kept_closed.status_code, 200)
        with open_connection(self.database_path) as connection:
            self.assertEqual(
                connection.execute("SELECT is_available FROM appointment_slots WHERE id = ?", (closed_slot_id,)).fetchone()[0],
                0,
            )

    def test_admin_auth_csrf_and_session_revocation(self) -> None:
        self.assertEqual(self.admin.get("/api/admin/auth/me").status_code, 401)
        csrf_response = self.admin.get("/api/admin/auth/csrf")
        csrf = csrf_response.json["csrf_token"]
        bad_csrf = self.admin.post(
            "/api/admin/auth/login", json={"username": "test-admin", "password": "strong-test-password"},
        )
        self.assertEqual(bad_csrf.status_code, 403)
        login = self.admin.post(
            "/api/admin/auth/login",
            json={"username": "test-admin", "password": "strong-test-password"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(login.status_code, 200)
        session_cookie = login.headers["Set-Cookie"]
        self.assertIn("HttpOnly", session_cookie)
        self.assertIn("SameSite=Strict", session_cookie)
        csrf = login.json["csrf_token"]
        self.assertEqual(self.admin.get("/api/admin/auth/me").status_code, 200)
        self.assertEqual(self.admin.post("/api/admin/auth/logout", headers={"X-CSRF-Token": "wrong"}).status_code, 403)
        self.assertEqual(self.admin.post("/api/admin/auth/logout", headers={"X-CSRF-Token": csrf}).status_code, 200)
        self.assertEqual(self.admin.get("/api/admin/auth/me").status_code, 401)

    def test_login_rate_limit_and_origin_validation(self) -> None:
        csrf = self.admin.get("/api/admin/auth/csrf").json["csrf_token"]
        for _ in range(5):
            response = self.admin.post(
                "/api/admin/auth/login",
                json={"username": "test-admin", "password": "wrong-password"},
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(response.status_code, 401)
        limited = self.admin.post(
            "/api/admin/auth/login",
            json={"username": "test-admin", "password": "strong-test-password"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(limited.status_code, 429)
        response = self.public.post(
            "/api/booking/appointments",
            json={},
            headers={"Origin": "https://attacker.example"},
        )
        self.assertEqual(response.status_code, 403)

    def test_timezone_rejects_dst_gap_and_ambiguity(self) -> None:
        new_york = ZoneInfo("America/New_York")
        with self.assertRaisesRegex(ValueError, "не существует"):
            local_slot_timestamps(
                date(2026, 3, 8), datetime.strptime("02:30", "%H:%M").time(), datetime.strptime("03:30", "%H:%M").time(), new_york
            )
        with self.assertRaisesRegex(ValueError, "неоднозначно"):
            local_slot_timestamps(
                date(2026, 11, 1), datetime.strptime("01:30", "%H:%M").time(), datetime.strptime("02:30", "%H:%M").time(), new_york
            )

    def test_production_configuration_fails_closed(self) -> None:
        settings = Settings.load({"APP_ENV": "production", "SECRET_KEY": "", "CLINIC_TIMEZONE": "", "PUBLIC_DOMAIN": "", "ADMIN_DOMAIN": ""})
        with self.assertRaisesRegex(ValueError, "Некорректная production-конфигурация"):
            settings.validate_production()


if __name__ == "__main__":
    unittest.main()
