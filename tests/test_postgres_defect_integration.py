from __future__ import annotations

import os
import unittest
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import AsyncMock, Mock, patch

import asyncpg

from miniapp.admin import ScheduleOrderPayload, financials, resume_program, schedule_order
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import _dsn, apply_migrations
from miniapp.models import AdminUser
from miniapp.payments import YooKassaError, verify_and_apply_refund
from miniapp.worker import _send_admin_alert, execute_job, finish_job


class PostgreSQLDefectIntegrationTestCase(unittest.IsolatedAsyncioTestCase):
    """Regression coverage for the reported defects against an isolated PostgreSQL database."""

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

    async def _seed_order(
        self,
        service_type: str,
        *,
        payment_state: str,
        service_state: str,
        amount_cents: int,
        attempt_status: str = "pending",
    ) -> dict[str, object]:
        client_id = uuid.uuid4().int % 2_000_000_000 + 100_000
        order_id = uuid.uuid4()
        attempt_id = uuid.uuid4()
        provider_payment_id = f"synthetic-payment-{uuid.uuid4()}"
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            service_id = await connection.fetchval(
                "SELECT id FROM services WHERE service_type=$1 ORDER BY id LIMIT 1", service_type
            )
            if service_id is None:
                self.fail(f"Test service {service_type!r} was not installed by migrations")
            await connection.execute(
                "INSERT INTO users(id,telegram_user_id,first_name) VALUES($1,$2,'Synthetic')",
                client_id, client_id,
            )
            await connection.execute(
                "INSERT INTO orders(id,client_id,service_id,service_version,payment_state,service_state,amount_cents,currency,terms_version,idempotency_key,request_fingerprint) "
                "VALUES($1,$2,$3,1,$4,$5,$6,'RUB','synthetic-v1',$7,$8)",
                order_id, client_id, service_id, payment_state, service_state, amount_cents,
                f"integration:{order_id}", "d" * 64,
            )
            await connection.execute(
                "INSERT INTO payment_attempts(id,order_id,idempotence_key,provider_payment_id,status,amount_cents,currency) "
                "VALUES($1,$2,$3,$4,$5,$6,'RUB')",
                attempt_id, order_id, uuid.uuid4(), provider_payment_id, attempt_status, amount_cents,
            )
        finally:
            await connection.close()
        return {
            "client_id": client_id,
            "service_id": service_id,
            "order_id": order_id,
            "attempt_id": attempt_id,
            "provider_payment_id": provider_payment_id,
        }

    async def _seed_admin(self) -> int:
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            return await connection.fetchval(
                "INSERT INTO admin_users(username,password_hash,role,is_active) VALUES($1,'synthetic-hash','owner',TRUE) RETURNING id",
                f"integration-owner-{uuid.uuid4()}",
            )
        finally:
            await connection.close()

    def _settings(self, *, yookassa: bool = False) -> CoreSettings:
        values: dict[str, str] = {
            "APP_ENV": "testing",
            "MINIAPP_DATABASE_URL": self.database_url,
        }
        if yookassa:
            values.update({"YOOKASSA_SHOP_ID": "synthetic-shop", "YOOKASSA_SECRET_KEY": "synthetic-secret"})
        return CoreSettings.load(values)

    async def _factory(self, *, yookassa: bool = False):
        engine = create_engine(self._settings(yookassa=yookassa))
        factory = create_session_factory(engine)
        self.assertIsNotNone(factory)
        return engine, factory

    async def test_full_accompaniment_refund_uses_a_postgresql_allowed_program_status(self) -> None:
        seeded = await self._seed_order(
            "accompaniment", payment_state="paid", service_state="active", amount_cents=2_000_000,
        )
        program_id = uuid.uuid4()
        refund_id = uuid.uuid4()
        provider_refund_id = f"synthetic-refund-{uuid.uuid4()}"
        today = datetime.now(timezone.utc).date()
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            await connection.execute(
                "INSERT INTO programs(id,order_id,client_id,status,duration_days,starts_on,ends_on) "
                "VALUES($1,$2,$3,'active',30,$4,$5)",
                program_id, seeded["order_id"], seeded["client_id"], today, today + timedelta(days=29),
            )
            await connection.execute(
                "INSERT INTO refunds(id,order_id,payment_attempt_id,idempotence_key,provider_refund_id,amount_cents,currency,status) "
                "VALUES($1,$2,$3,$4,$5,2000000,'RUB','pending')",
                refund_id, seeded["order_id"], seeded["attempt_id"], uuid.uuid4(), provider_refund_id,
            )
        finally:
            await connection.close()

        engine, factory = await self._factory(yookassa=True)
        provider = Mock()
        provider.get_refund = AsyncMock(return_value={
            "id": provider_refund_id,
            "payment_id": seeded["provider_payment_id"],
            "status": "succeeded",
            "amount": {"value": "20000.00", "currency": "RUB"},
        })
        try:
            with patch("miniapp.payments.YooKassaClient", return_value=provider):
                async with factory() as session:
                    result = await verify_and_apply_refund(self._settings(yookassa=True), session, refund_id, "integration.refund")
            self.assertEqual(result, "succeeded")
            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                self.assertEqual(await connection.fetchval("SELECT payment_state FROM orders WHERE id=$1", seeded["order_id"]), "refunded")
                self.assertEqual(await connection.fetchval("SELECT service_state FROM orders WHERE id=$1", seeded["order_id"]), "terminated")
                self.assertEqual(await connection.fetchval("SELECT status FROM programs WHERE id=$1", program_id), "terminated")
            finally:
                await connection.close()
        finally:
            await engine.dispose()

    async def test_admin_alert_delivery_is_deduplicated_separately_per_admin(self) -> None:
        first_telegram_id = uuid.uuid4().int % 2_000_000_000 + 100_000
        second_telegram_id = first_telegram_id + 1
        job_id = uuid.uuid4()
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            await connection.execute(
                "INSERT INTO background_jobs(id,job_type,payload,run_at,idempotency_key) VALUES($1,'admin_late_payment','{}'::jsonb,$2,$3)",
                job_id, datetime.now(timezone.utc), f"integration:admin-alert:{job_id}",
            )
        finally:
            await connection.close()

        engine, factory = await self._factory()
        bot = Mock()
        bot.send_message = AsyncMock(side_effect=[Mock(message_id=71), Mock(message_id=72)])
        job = {"id": job_id, "job_type": "admin_late_payment", "payload": {}}
        try:
            await _send_admin_alert(factory, bot, job, first_telegram_id, "Синтетическое уведомление")
            await _send_admin_alert(factory, bot, job, second_telegram_id, "Синтетическое уведомление")
            await _send_admin_alert(factory, bot, job, first_telegram_id, "Синтетическое уведомление")
            self.assertEqual(bot.send_message.await_count, 2)

            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                rows = await connection.fetch(
                    "SELECT admin_telegram_id,channel,status FROM notification_deliveries WHERE job_id=$1 ORDER BY admin_telegram_id", job_id
                )
                self.assertEqual([row["admin_telegram_id"] for row in rows], [first_telegram_id, second_telegram_id])
                self.assertTrue(all(row["channel"] == "telegram" and row["status"] == "sent" for row in rows))
            finally:
                await connection.close()
        finally:
            await engine.dispose()

    async def test_resume_on_pause_start_day_closes_a_valid_pause_interval(self) -> None:
        seeded = await self._seed_order(
            "accompaniment", payment_state="paid", service_state="paused", amount_cents=2_000_000,
        )
        admin_id = await self._seed_admin()
        program_id = uuid.uuid4()
        pause_id = uuid.uuid4()
        today = datetime.now(timezone.utc).date()
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            await connection.execute(
                "INSERT INTO programs(id,order_id,client_id,status,duration_days,starts_on,ends_on) "
                "VALUES($1,$2,$3,'paused',30,$4,$5)",
                program_id, seeded["order_id"], seeded["client_id"], today, today + timedelta(days=29),
            )
            await connection.execute(
                "INSERT INTO pause_intervals(id,program_id,starts_on,created_by_admin_id) VALUES($1,$2,$3,$4)",
                pause_id, program_id, today, admin_id,
            )
        finally:
            await connection.close()

        engine, factory = await self._factory()
        try:
            async with factory() as session:
                admin = await session.get(AdminUser, admin_id)
                self.assertIsNotNone(admin)
                result = await resume_program(program_id, admin=admin, session=session)
                self.assertEqual(result["status"], "active")
            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                interval = await connection.fetchrow("SELECT starts_on,ends_on FROM pause_intervals WHERE id=$1", pause_id)
                self.assertIsNotNone(interval["ends_on"])
                self.assertGreaterEqual(interval["ends_on"], interval["starts_on"])
                self.assertEqual(await connection.fetchval("SELECT status FROM programs WHERE id=$1", program_id), "active")
            finally:
                await connection.close()
        finally:
            await engine.dispose()

    async def test_admin_financials_count_successful_events_from_each_confirmation_source(self) -> None:
        source_types = ("integration.webhook", "integration.worker", "integration.admin")
        seeded_orders = [
            await self._seed_order(
                "consultation", payment_state="paid", service_state="scheduled", amount_cents=700_000,
                attempt_status="succeeded",
            )
            for _ in source_types
        ]
        finance_day = datetime.now(timezone.utc).date() + timedelta(days=10_000 + uuid.uuid4().int % 100_000)
        event_time = datetime.combine(finance_day, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=12)
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            for source, seeded in zip(source_types, seeded_orders, strict=True):
                await connection.execute(
                    "INSERT INTO payment_events(id,payment_attempt_id,provider_event_id,event_type,provider_status,amount_cents,currency,occurred_at) "
                    "VALUES($1,$2,$3,$4,'succeeded',700000,'RUB',$5)",
                    uuid.uuid4(), seeded["attempt_id"], f"integration:financial:{uuid.uuid4()}", source, event_time,
                )
        finally:
            await connection.close()

        engine, factory = await self._factory()
        try:
            async with factory() as session:
                owner = AdminUser(id=1, username="synthetic-owner", role="owner", is_active=True)
                summary = await financials(finance_day, finance_day, admin=owner, session=session)
            self.assertEqual(summary["confirmed_receipts_cents"], 3 * 700_000)
            self.assertEqual(summary["paid_orders"], 3)
        finally:
            await engine.dispose()

    async def test_admin_initial_and_repeat_assignment_refresh_booking_and_reminders(self) -> None:
        seeded = await self._seed_order(
            "consultation", payment_state="paid", service_state="awaiting_booking", amount_cents=700_000,
        )
        admin_id = await self._seed_admin()
        slot_day = datetime.now(timezone.utc).date() + timedelta(days=10_000 + uuid.uuid4().int % 100_000)
        first_start = datetime.combine(slot_day, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=10)
        second_start = first_start + timedelta(days=5)
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            first_slot_id = await connection.fetchval(
                "INSERT INTO availability_slots(specialist_id,starts_at,ends_at,status) VALUES(1,$1,$2,'free') RETURNING id",
                first_start, first_start + timedelta(hours=1),
            )
            second_slot_id = await connection.fetchval(
                "INSERT INTO availability_slots(specialist_id,starts_at,ends_at,status) VALUES(1,$1,$2,'free') RETURNING id",
                second_start, second_start + timedelta(hours=1),
            )
        finally:
            await connection.close()

        engine, factory = await self._factory()
        try:
            async with factory() as session:
                admin = await session.get(AdminUser, admin_id)
                first = await schedule_order(
                    seeded["order_id"], ScheduleOrderPayload(slot_id=first_slot_id), admin=admin, session=session,
                )
                consultation_id = uuid.UUID(first["consultation_id"])
                first_reservation_id = uuid.UUID(first["reservation_id"])
            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                first_reminders = await connection.fetch(
                    "SELECT id,status FROM background_jobs WHERE job_type='consultation_reminder' AND payload->>'consultation_id'=$1",
                    str(consultation_id),
                )
                self.assertEqual(len(first_reminders), 2)
            finally:
                await connection.close()

            async with factory() as session:
                admin = await session.get(AdminUser, admin_id)
                second = await schedule_order(
                    seeded["order_id"], ScheduleOrderPayload(slot_id=second_slot_id), admin=admin, session=session,
                )
                second_reservation_id = uuid.UUID(second["reservation_id"])
            self.assertNotEqual(first_reservation_id, second_reservation_id)

            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                self.assertIn(
                    await connection.fetchval("SELECT status FROM booking_reservations WHERE id=$1", first_reservation_id),
                    {"canceled", "released"},
                )
                self.assertEqual(
                    await connection.fetchval("SELECT count(*) FROM background_jobs WHERE job_type='consultation_reminder' AND payload->>'consultation_id'=$1 AND status='canceled'", str(consultation_id)),
                    2,
                )
                self.assertEqual(
                    await connection.fetchval("SELECT count(*) FROM background_jobs WHERE job_type='consultation_reminder' AND payload->>'consultation_id'=$1 AND status IN ('pending','retry')", str(consultation_id)),
                    2,
                )
                self.assertEqual(
                    await connection.fetchval("SELECT reservation_id FROM consultations WHERE id=$1", consultation_id),
                    second_reservation_id,
                )
            finally:
                await connection.close()
        finally:
            await engine.dispose()

    async def test_yookassa_unavailable_during_reservation_expiry_keeps_job_retryable(self) -> None:
        seeded = await self._seed_order(
            "consultation", payment_state="unpaid", service_state="awaiting_booking", amount_cents=700_000,
        )
        reservation_id = uuid.uuid4()
        reservation_job_id = uuid.uuid4()
        lock_token = uuid.uuid4()
        starts_at = datetime.now(timezone.utc) + timedelta(days=10_000 + uuid.uuid4().int % 100_000)
        starts_at = starts_at.replace(hour=10, minute=0, second=0, microsecond=0)
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            await connection.execute(
                "INSERT INTO booking_reservations(id,order_id,client_id,specialist_id,starts_at,ends_at,status,expires_at) "
                "VALUES($1,$2,$3,1,$4,$5,'reserved',$6)",
                reservation_id, seeded["order_id"], seeded["client_id"], starts_at, starts_at + timedelta(hours=1),
                datetime.now(timezone.utc) - timedelta(minutes=5),
            )
            await connection.execute(
                "INSERT INTO background_jobs(id,job_type,payload,run_at,status,attempts,lock_token,locked_until,idempotency_key) "
                "VALUES($1,'reservation_expire',$2::jsonb,$3,'running',1,$4,$5,$6)",
                reservation_job_id, f'{{"reservation_id":"{reservation_id}"}}',
                datetime.now(timezone.utc) - timedelta(minutes=1), lock_token,
                datetime.now(timezone.utc) + timedelta(minutes=1), f"integration:reservation-expiry:{reservation_job_id}",
            )
        finally:
            await connection.close()

        engine, factory = await self._factory(yookassa=True)
        settings = self._settings(yookassa=True)
        provider = Mock()
        provider.get_payment = AsyncMock(side_effect=YooKassaError("synthetic temporary outage"))
        job = {
            "id": reservation_job_id,
            "lock_token": lock_token,
            "job_type": "reservation_expire",
            "payload": {"reservation_id": str(reservation_id)},
            "attempts": 1,
        }
        try:
            with patch("miniapp.payments.YooKassaClient", return_value=provider):
                try:
                    await execute_job(factory, Mock(), settings, job)
                except Exception as error:
                    await finish_job(factory, reservation_job_id, lock_token, error=str(error))
                else:
                    await finish_job(factory, reservation_job_id, lock_token)

            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                self.assertEqual(await connection.fetchval("SELECT status FROM background_jobs WHERE id=$1", reservation_job_id), "retry")
                self.assertEqual(await connection.fetchval("SELECT status FROM booking_reservations WHERE id=$1", reservation_id), "reserved")
                attempt = await connection.fetchrow(
                    "SELECT status,next_reconcile_at FROM payment_attempts WHERE id=$1", seeded["attempt_id"]
                )
                self.assertEqual(attempt["status"], "reconciliation")
                self.assertIsNotNone(attempt["next_reconcile_at"])
            finally:
                await connection.close()
        finally:
            await engine.dispose()


class MiniAppRenewalFilterTestCase(unittest.TestCase):
    def test_accompaniment_renewal_filter_and_heading_use_service_type(self) -> None:
        source = (Path(__file__).resolve().parents[1] / "fronted" / "miniapp" / "app.js").read_text(encoding="utf-8")
        self.assertIn('state.serviceTypeFilter = "accompaniment"', source)
        self.assertIn('state.serviceTypeFilter === "accompaniment" ? "Продление сопровождения"', source)
        self.assertIn('service.type === state.serviceTypeFilter', source)
        self.assertNotIn('state.serviceTypeFilter = "program"', source)
        self.assertNotIn('state.serviceTypeFilter === "program"', source)


if __name__ == "__main__":
    unittest.main()
