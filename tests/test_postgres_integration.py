from __future__ import annotations

import asyncio
import json
import os
import unittest
import uuid
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import asyncpg
from httpx import ASGITransport, AsyncClient
from unittest.mock import AsyncMock, Mock, patch

from miniapp.api import create_app
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import _dsn, apply_migrations, migration_files
from miniapp.cabinet import ConsultationChangePayload, request_consultation_change
from tests.test_miniapp_core import signed_init_data
from miniapp.worker import expire_due_programs


class PostgreSQLIntegrationTestCase(unittest.IsolatedAsyncioTestCase):
    """Real PostgreSQL checks run only against an explicitly isolated anar_test_* database."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        database_url = os.getenv("TEST_DATABASE_URL", "").strip()
        database_name = urlsplit(database_url.replace("postgresql+asyncpg://", "postgresql://", 1)).path.lstrip("/")
        if os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or not database_name.startswith("anar_test_"):
            raise unittest.SkipTest("Set TEST_DATABASE_URL to a dedicated anar_test_* database and ANAR_TEST_DATABASE_ISOLATED=1")
        cls.database_url = database_url

    async def asyncSetUp(self) -> None:
        await apply_migrations(self.database_url)

    async def test_migrations_are_applied_once_to_postgresql(self) -> None:
        self.assertEqual(await apply_migrations(self.database_url), [])
        self.assertEqual(await apply_migrations(self.database_url), [])
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            names = await connection.fetchval("SELECT count(*) FROM schema_migrations")
            self.assertEqual(names, len(migration_files()))
            self.assertTrue(await connection.fetchval(
                "SELECT EXISTS(SELECT 1 FROM schema_migrations WHERE name='006_consultation_intake.sql')"
            ))
            self.assertTrue(await connection.fetchval("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname='btree_gist')"))
            self.assertTrue(await connection.fetchval(
                "SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_name='consultation_change_requests')"
            ))
        finally:
            await connection.close()

    async def test_schedule_create_edit_conflict_and_client_visibility(self) -> None:
        telegram_id = uuid.uuid4().int % (2**52) + 1
        token = "123456:synthetic-schedule-test"
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url,
                                      "TELEGRAM_BOT_TOKEN": token, "ADM_IDS": str(telegram_id)})
        app = create_app(settings)
        day = (datetime.now(timezone.utc) + timedelta(days=100 + telegram_id % 1000)).date().isoformat()
        other_day = (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat()
        ids = []
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                login = await client.post("/api/miniapp/auth/telegram", json={"init_data": signed_init_data(token, auth_date=int(datetime.now(timezone.utc).timestamp()), user_id=telegram_id)})
                self.assertEqual(login.status_code, 200)
                self.assertEqual((await client.get("/api/miniapp/bootstrap")).status_code, 200)
                csrf = (await client.get("/api/admin/auth/me")).json()["csrf_token"]
                headers = {"X-CSRF-Token": csrf}
                payload = {"mode": "series", "dates": [day, other_day], "start": "10:00", "end": "11:00", "duration_minutes": 30}
                response = await client.post("/api/admin/slots/bulk", json=payload, headers=headers)
                self.assertEqual(response.status_code, 201, response.text)
                ids = [slot["id"] for slot in response.json()["slots"]]
                self.assertEqual(len(ids), 4)
                self.assertEqual((await client.post("/api/admin/slots/bulk", json=payload, headers=headers)).status_code, 409)
                visible = await client.get("/api/miniapp/slots", params={"date": day})
                self.assertEqual(len(visible.json()["slots"]), 2)
                endpoint = f"/api/admin/slots/{ids[0]}"
                for patch in ({"is_available": False}, {"is_available": True}, {"date": day, "start": "11:00", "end": "11:30"}):
                    result = await client.patch(endpoint, json=patch, headers=headers)
                    self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual((await client.delete(endpoint, headers=headers)).status_code, 204)
                self.assertEqual((await client.post("/api/admin/slots/bulk", json={"mode": "single", "date": "2000-01-01", "start": "10:00", "end": "11:00"}, headers=headers)).status_code, 400)
        finally:
            await app.state.engine.dispose()
            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                await connection.execute("DELETE FROM availability_slots WHERE id = ANY($1::bigint[])", ids)
            finally:
                await connection.close()

    async def test_schedule_cannot_move_over_unlinked_booking(self) -> None:
        telegram_id = uuid.uuid4().int % (2**52) + 1
        token = "123456:synthetic-conflict-test"
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url,
                                      "TELEGRAM_BOT_TOKEN": token, "ADM_IDS": str(telegram_id)})
        app = create_app(settings)
        connection = await asyncpg.connect(_dsn(self.database_url))
        reservation_id = uuid.uuid4()
        slot_id = None
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                await client.post("/api/miniapp/auth/telegram", json={
                    "init_data": signed_init_data(token, auth_date=int(datetime.now(timezone.utc).timestamp()), user_id=telegram_id)})
                await client.get("/api/miniapp/bootstrap")
                headers = {"X-CSRF-Token": (await client.get("/api/admin/auth/me")).json()["csrf_token"]}
                day = "2048-04-05"
                payload = {"mode": "single", "dates": [day], "start": "10:00", "end": "11:00"}
                response = await client.post("/api/admin/slots/bulk", json=payload, headers=headers)
                self.assertEqual(response.status_code, 201, response.text)
                slot_id = response.json()["slots"][0]["id"]
                await connection.execute(
                    "INSERT INTO booking_reservations (id, starts_at, ends_at, status) VALUES ($1,$2,$3,'booked')",
                    reservation_id, datetime(2048, 4, 5, 9, tzinfo=timezone.utc), datetime(2048, 4, 5, 10, tzinfo=timezone.utc))
                moved = await client.patch(f"/api/admin/slots/{slot_id}", headers=headers,
                                           json={"date": day, "start": "12:00", "end": "13:00"})
                self.assertEqual(moved.status_code, 409)
                self.assertEqual((await client.post("/api/admin/slots/bulk", headers=headers,
                    json={**payload, "start": "12:00", "end": "13:00"})).status_code, 409)
        finally:
            await connection.execute("DELETE FROM booking_reservations WHERE id=$1", reservation_id)
            if slot_id is not None:
                await connection.execute("DELETE FROM availability_slots WHERE id=$1", slot_id)
            await connection.close()
            await app.state.engine.dispose()

    async def test_schedule_uses_configured_clinic_timezone(self) -> None:
        telegram_id = uuid.uuid4().int % (2**52) + 1
        token = "123456:synthetic-timezone-test"
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url,
                                      "TELEGRAM_BOT_TOKEN": token, "ADM_IDS": str(telegram_id)})
        app = create_app(settings)
        connection = await asyncpg.connect(_dsn(self.database_url))
        original = await connection.fetchval("SELECT setting_value::text FROM app_settings WHERE setting_key='clinic.timezone'")
        slot_id = None
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                login = await client.post("/api/miniapp/auth/telegram", json={
                    "init_data": signed_init_data(token, auth_date=int(datetime.now(timezone.utc).timestamp()), user_id=telegram_id)})
                self.assertEqual(login.status_code, 200)
                self.assertEqual((await client.get("/api/miniapp/bootstrap")).status_code, 200)
                csrf = (await client.get("/api/admin/auth/me")).json()["csrf_token"]
                headers = {"X-CSRF-Token": csrf}
                self.assertEqual((await client.patch("/api/admin/settings", json={"clinic_timezone": "Asia/Yekaterinburg"}, headers=headers)).status_code, 200)
                self.assertEqual((await client.get("/api/admin/auth/me")).json()["timezone"], "Asia/Yekaterinburg")
                response = await client.post("/api/admin/slots/bulk", json={
                    "mode": "single", "dates": ["2047-02-03"], "start": "10:00", "end": "11:00"}, headers=headers)
                self.assertEqual(response.status_code, 201, response.text)
                slot_id = response.json()["slots"][0]["id"]
                starts = await connection.fetchval("SELECT starts_at FROM availability_slots WHERE id=$1", slot_id)
                self.assertEqual(starts, datetime(2047, 2, 3, 5, tzinfo=timezone.utc))
                schedule = await client.get("/api/admin/schedule", params={"from": "2047-02-03", "to": "2047-02-03"})
                self.assertEqual(schedule.json()["slots"][0]["start"], "10:00")
        finally:
            if slot_id is not None:
                await connection.execute("DELETE FROM availability_slots WHERE id=$1", slot_id)
            if original is None:
                await connection.execute("DELETE FROM app_settings WHERE setting_key='clinic.timezone'")
            else:
                await connection.execute("UPDATE app_settings SET setting_value=$1::jsonb WHERE setting_key='clinic.timezone'", original)
            await connection.close()
            await app.state.engine.dispose()

    async def test_telegram_admin_session_and_revocation_use_postgresql(self) -> None:
        admin_id = uuid.uuid4().int % (2**52) + 1
        client_id = uuid.uuid4().int % (2**52) + 1
        bot_token = "123456:synthetic-test-token"

        settings = CoreSettings.load({
            "APP_ENV": "testing",
            "SECRET_KEY": "synthetic-admin-test-secret-that-is-long-enough",
            "MINIAPP_DATABASE_URL": self.database_url,
            "TELEGRAM_BOT_TOKEN": bot_token,
            "ADM_IDS": str(admin_id),
        })
        app = create_app(settings)
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                denied = await client.get("/api/admin/consultation-change-requests")
                self.assertEqual(denied.status_code, 401)

                now = int(datetime.now(timezone.utc).timestamp())
                async def login(telegram_id: int) -> None:
                    response = await client.post("/api/miniapp/auth/telegram", json={
                        "init_data": signed_init_data(bot_token, auth_date=now, user_id=telegram_id)
                    })
                    self.assertEqual(response.status_code, 200)

                await login(client_id)
                self.assertFalse((await client.get("/api/miniapp/bootstrap")).json()["is_admin"])
                self.assertEqual((await client.get("/api/admin/auth/me")).status_code, 401)
                client.cookies.clear()
                await login(admin_id)
                bootstrap = await client.get("/api/miniapp/bootstrap")
                self.assertTrue(bootstrap.json()["is_admin"])
                self.assertIn("anar_core_admin_session", client.cookies)
                self.assertEqual((await client.get("/api/admin/auth/me")).status_code, 200)

                admin_response = await client.get("/api/admin/consultation-change-requests")
                self.assertEqual(admin_response.status_code, 200)
                requests = admin_response.json()["requests"]
                self.assertIsInstance(requests, list)
                self.assertTrue(all(item["status"] == "pending" for item in requests))
                app.state.settings = replace(settings, admin_telegram_ids=())
                self.assertFalse((await client.get("/api/miniapp/bootstrap")).json()["is_admin"])
                self.assertEqual((await client.get("/api/admin/auth/me")).status_code, 403)
        finally:
            await app.state.engine.dispose()
            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                await connection.execute("DELETE FROM admin_users WHERE telegram_user_id=$1", admin_id)
                await connection.execute("DELETE FROM users WHERE telegram_user_id = ANY($1::bigint[])", [admin_id, client_id])
            finally:
                await connection.close()

    async def test_concurrent_overlapping_reservations_have_one_winner(self) -> None:
        first_id = uuid.uuid4()
        second_id = uuid.uuid4()
        starts_at = datetime.now(timezone.utc) + timedelta(days=45, seconds=uuid.uuid4().int % 5000)
        ends_at = starts_at + timedelta(minutes=30)
        connection_one = await asyncpg.connect(_dsn(self.database_url))
        connection_two = await asyncpg.connect(_dsn(self.database_url))
        insert_sql = (
            "INSERT INTO booking_reservations(id, specialist_id, starts_at, ends_at, status) "
            "VALUES($1, 7001, $2, $3, 'reserved')"
        )
        try:
            await connection_one.execute("BEGIN")
            await connection_one.execute(insert_sql, first_id, starts_at, ends_at)
            second_insert = asyncio.create_task(connection_two.execute(insert_sql, second_id, starts_at, ends_at))
            await asyncio.sleep(0.1)
            await connection_one.execute("COMMIT")
            with self.assertRaises(asyncpg.ExclusionViolationError):
                await second_insert
            count = await connection_one.fetchval(
                "SELECT count(*) FROM booking_reservations WHERE id = ANY($1::uuid[])", [first_id, second_id]
            )
            self.assertEqual(count, 1)
        finally:
            await connection_one.execute(
                "DELETE FROM booking_reservations WHERE id = ANY($1::uuid[])", [first_id, second_id]
            )
            await connection_one.close()
            await connection_two.close()

    async def test_consultation_change_request_is_idempotent_and_keeps_booking_unchanged(self) -> None:
        client_id, order_id, _attempt_id, _provider_id = await self._seed_consultation_order(payment_state="paid")
        consultation_id = uuid.uuid4()
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            reservation_id = await connection.fetchval(
                "SELECT id FROM booking_reservations WHERE order_id=$1 ORDER BY created_at DESC LIMIT 1",
                order_id,
            )
            await connection.execute("UPDATE booking_reservations SET status='booked', expires_at=NULL WHERE id=$1", reservation_id)
            await connection.execute("UPDATE orders SET service_state='scheduled' WHERE id=$1", order_id)
            await connection.execute(
                "INSERT INTO access_grants(id,order_id,client_id,grant_type,status) "
                "VALUES($1,$2,$3,'cabinet','active'),($4,$2,$3,'consultation','active')",
                uuid.uuid4(), order_id, client_id, uuid.uuid4(),
            )
            await connection.execute(
                "INSERT INTO consultations(id,order_id,reservation_id,client_id,status,source) VALUES($1,$2,$3,$4,'scheduled','telegram')",
                consultation_id, order_id, reservation_id, client_id,
            )
        finally:
            await connection.close()
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url})
        engine = create_engine(settings)
        factory = create_session_factory(engine)
        user = type("Client", (), {"id": client_id})()
        payload = ConsultationChangePayload(request_type="reschedule")
        try:
            async with factory() as session:
                first = await request_consultation_change(consultation_id, payload, user, session)
                second = await request_consultation_change(consultation_id, payload, user, session)
            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                self.assertFalse(first["reused"])
                self.assertTrue(second["reused"])
                self.assertEqual(first["id"], second["id"])
                self.assertEqual(await connection.fetchval(
                    "SELECT status FROM consultations WHERE id=$1", consultation_id
                ), "scheduled")
                self.assertEqual(await connection.fetchval(
                    "SELECT count(*) FROM consultation_change_requests WHERE consultation_id=$1 AND status='pending'",
                    consultation_id,
                ), 1)
            finally:
                await connection.close()
        finally:
            await engine.dispose()

    async def test_worker_expires_program_and_cancels_its_future_reminder(self) -> None:
        client_id = uuid.uuid4().int % 2_000_000_000 + 100_000
        order_id = uuid.uuid4()
        program_id = uuid.uuid4()
        job_id = uuid.uuid4()
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            await connection.execute(
                "INSERT INTO users(id,telegram_user_id,first_name) VALUES($1,$2,'Synthetic')",
                client_id, client_id,
            )
            await connection.execute(
                "INSERT INTO orders(id,client_id,service_id,service_version,payment_state,service_state,amount_cents,currency,terms_version,idempotency_key,request_fingerprint) "
                "VALUES($1,$2,2,1,'paid','active',2000000,'RUB','synthetic-v1',$3,$4)",
                order_id, client_id, f"integration:{order_id}", "d" * 64,
            )
            await connection.execute(
                "INSERT INTO access_grants(id,order_id,client_id,grant_type,status) VALUES($1,$2,$3,'accompaniment','active')",
                uuid.uuid4(), order_id, client_id,
            )
            today = datetime.now(timezone.utc).date()
            await connection.execute(
                "INSERT INTO programs(id,order_id,client_id,status,duration_days,starts_on,ends_on) VALUES($1,$2,$3,'active',30,$4,$5)",
                program_id, order_id, client_id, today - timedelta(days=31), today - timedelta(days=1),
            )
            await connection.execute(
                "INSERT INTO background_jobs(id,job_type,payload,run_at,idempotency_key) "
                "VALUES($1,'program_weekly_reminder',$2::jsonb,$3,$4)",
                job_id, json.dumps({"program_id": str(program_id)}),
                datetime.now(timezone.utc) + timedelta(days=1), f"integration:program-reminder:{program_id}",
            )
        finally:
            await connection.close()
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url})
        engine = create_engine(settings)
        factory = create_session_factory(engine)
        try:
            self.assertEqual(await expire_due_programs(factory, "UTC"), 1)
            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                self.assertEqual(await connection.fetchval("SELECT status FROM programs WHERE id=$1", program_id), "completed")
                self.assertEqual(await connection.fetchval("SELECT service_state FROM orders WHERE id=$1", order_id), "completed")
                self.assertEqual(await connection.fetchval("SELECT status FROM background_jobs WHERE id=$1", job_id), "canceled")
            finally:
                await connection.close()
        finally:
            await engine.dispose()

    async def _seed_consultation_order(self, *, payment_state: str = "unpaid") -> tuple[int, uuid.UUID, uuid.UUID, str]:
        client_id = uuid.uuid4().int % 2_000_000_000 + 100_000
        order_id = uuid.uuid4()
        attempt_id = uuid.uuid4()
        provider_id = f"synthetic-payment-{uuid.uuid4()}"
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            await connection.execute(
                "INSERT INTO users(id,telegram_user_id,first_name) VALUES($1,$2,'Synthetic')",
                client_id, client_id,
            )
            await connection.execute(
                "INSERT INTO orders(id,client_id,service_id,service_version,payment_state,service_state,amount_cents,currency,terms_version,idempotency_key,request_fingerprint) "
                "VALUES($1,$2,1,1,$3,'awaiting_booking',700000,'RUB','synthetic-v1',$4,$5)",
                order_id, client_id, payment_state, f"integration:{order_id}", "a" * 64,
            )
            await connection.execute(
                "INSERT INTO payment_attempts(id,order_id,idempotence_key,provider_payment_id,status,amount_cents,currency) "
                "VALUES($1,$2,$3,$4,'pending',700000,'RUB')",
                attempt_id, order_id, uuid.uuid4(), provider_id,
            )
            starts_at = datetime.now(timezone.utc) + timedelta(days=90, seconds=uuid.uuid4().int % 2000)
            reservation_id = uuid.uuid4()
            await connection.execute(
                "INSERT INTO booking_reservations(id,order_id,client_id,specialist_id,starts_at,ends_at,status,expires_at) "
                "VALUES($1,$2,$3,$4,$5,$6,'reserved',$7)",
                reservation_id, order_id, client_id, client_id, starts_at, starts_at + timedelta(hours=1), starts_at - timedelta(days=1),
            )
        finally:
            await connection.close()
        return client_id, order_id, attempt_id, provider_id


if __name__ == "__main__":
    unittest.main()
