from __future__ import annotations

import json
import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

import asyncpg

from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.jobs import enqueue_job as enqueue_job_impl
from miniapp.migrate import _dsn, apply_migrations
from miniapp.payments import verify_and_apply_payment
from miniapp.worker import execute_job


class RetryableTelegramError(Exception):
    """A deterministic stand-in for TelegramRetryAfter in worker retry tests."""


class PostgreSQLAdminNotificationIntegrationTestCase(unittest.IsolatedAsyncioTestCase):
    """Admin booking notifications are tested against a disposable PostgreSQL database."""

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

    async def _seed_consultation_order(self) -> tuple[int, uuid.UUID, uuid.UUID, str]:
        client_id = uuid.uuid4().int % 2_000_000_000 + 100_000
        order_id = uuid.uuid4()
        attempt_id = uuid.uuid4()
        provider_id = f"synthetic-payment-{uuid.uuid4()}"
        starts_at = datetime.now(timezone.utc) + timedelta(days=60, seconds=uuid.uuid4().int % 1800)
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            await connection.execute(
                "INSERT INTO users(id,telegram_user_id,first_name,username) VALUES($1,$2,'Synthetic Client',$3)",
                client_id,
                client_id,
                f"synthetic_{client_id}",
            )
            await connection.execute(
                "INSERT INTO orders(id,client_id,service_id,service_version,payment_state,service_state,amount_cents,currency,terms_version,idempotency_key,request_fingerprint) "
                "VALUES($1,$2,1,1,'unpaid','awaiting_booking',700000,'RUB','synthetic-v1',$3,$4)",
                order_id,
                client_id,
                f"integration:{order_id}",
                "e" * 64,
            )
            await connection.execute(
                "INSERT INTO payment_attempts(id,order_id,idempotence_key,provider_payment_id,status,amount_cents,currency) "
                "VALUES($1,$2,$3,$4,'pending',700000,'RUB')",
                attempt_id,
                order_id,
                str(uuid.uuid4()),
                provider_id,
            )
            await connection.execute(
                "INSERT INTO booking_reservations(id,order_id,client_id,specialist_id,starts_at,ends_at,status,expires_at) "
                "VALUES($1,$2,$3,$4,$5,$6,'reserved',$7)",
                uuid.uuid4(),
                order_id,
                client_id,
                client_id % 2_000_000_000,
                starts_at,
                starts_at + timedelta(hours=1),
                starts_at - timedelta(days=1),
            )
        finally:
            await connection.close()
        return client_id, order_id, attempt_id, provider_id

    def _settings(self, admin_ids: str | None) -> CoreSettings:
        values = {
            "APP_ENV": "testing",
            "MINIAPP_DATABASE_URL": self.database_url,
            "MINIAPP_URL": "https://miniapp.example.test",
            "YOOKASSA_SHOP_ID": "synthetic-shop",
            "YOOKASSA_SECRET_KEY": "synthetic-secret",
            "CLINIC_TIMEZONE": "Asia/Bangkok",
        }
        if admin_ids is not None:
            values["ADM_IDS"] = admin_ids
            return CoreSettings.load(values)
        with tempfile.TemporaryDirectory() as project_root, patch.dict(os.environ, {}, clear=True):
            return CoreSettings.load(values, project_root=Path(project_root))

    async def _confirm_payment(
        self, settings: CoreSettings, order_id: uuid.UUID, attempt_id: uuid.UUID, provider_id: str
    ) -> None:
        engine = create_engine(settings)
        factory = create_session_factory(engine)
        provider = Mock()
        provider.get_payment = AsyncMock(return_value={
            "id": provider_id,
            "status": "succeeded",
            "amount": {"value": "7000.00", "currency": "RUB"},
            "metadata": {"order_id": str(order_id)},
        })
        try:
            with patch("miniapp.payments.YooKassaClient", return_value=provider):
                async with factory() as session:
                    result = await verify_and_apply_payment(settings, session, attempt_id, "integration.admin-booking")
            self.assertEqual(result, "succeeded")
        finally:
            await engine.dispose()

    async def test_payment_confirmation_enqueues_one_admin_job_and_duplicate_webhook_is_idempotent(self) -> None:
        _client_id, order_id, attempt_id, provider_id = await self._seed_consultation_order()
        settings = self._settings("123456789,987654321")
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            self.assertEqual(await connection.fetchval(
                "SELECT count(*) FROM background_jobs WHERE idempotency_key=$1", f"admin-consultation-booked:{order_id}"
            ), 0, "an unpaid reservation must not notify administrators")
        finally:
            await connection.close()

        await self._confirm_payment(settings, order_id, attempt_id, provider_id)
        await self._confirm_payment(settings, order_id, attempt_id, provider_id)

        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            order = await connection.fetchrow("SELECT payment_state,service_state FROM orders WHERE id=$1", order_id)
            self.assertEqual((order["payment_state"], order["service_state"]), ("paid", "scheduled"))
            self.assertEqual(await connection.fetchval("SELECT status FROM consultations WHERE order_id=$1", order_id), "scheduled")
            self.assertEqual(await connection.fetchval(
                "SELECT status FROM booking_reservations WHERE order_id=$1", order_id
            ), "booked")
            rows = await connection.fetch(
                "SELECT job_type,payload FROM background_jobs WHERE idempotency_key=$1",
                f"admin-consultation-booked:{order_id}",
            )
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["job_type"], "admin_consultation_booked")
            payload = rows[0]["payload"]
            if isinstance(payload, str):
                payload = json.loads(payload)
            self.assertEqual(payload, {"order_id": str(order_id)})
            self.assertEqual(await connection.fetchval("SELECT count(*) FROM payment_events WHERE payment_attempt_id=$1", attempt_id), 1)
        finally:
            await connection.close()

    async def test_worker_delivers_to_each_admin_and_retries_only_temporary_failure(self) -> None:
        _client_id, order_id, attempt_id, provider_id = await self._seed_consultation_order()
        settings = self._settings("111111111,222222222,333333333")
        await self._confirm_payment(settings, order_id, attempt_id, provider_id)
        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            await connection.execute(
                "UPDATE consultations SET patient_name='Synthetic private name',contact_phone='+70000000000' WHERE order_id=$1",
                order_id,
            )
            job = await connection.fetchrow(
                "SELECT id,job_type,payload FROM background_jobs WHERE idempotency_key=$1",
                f"admin-consultation-booked:{order_id}",
            )
            self.assertIsNotNone(job)
            payload = job["payload"]
            if isinstance(payload, str):
                payload = json.loads(payload)
            job_data = {"id": job["id"], "job_type": job["job_type"], "payload": payload}
        finally:
            await connection.close()

        engine = create_engine(settings)
        factory = create_session_factory(engine)
        bot = Mock()
        bot.send_message = AsyncMock(side_effect=[Mock(message_id=10), RetryableTelegramError(), Mock(message_id=30), Mock(message_id=20)])
        try:
            with patch("miniapp.worker.TelegramRetryAfter", RetryableTelegramError):
                with self.assertRaises(RuntimeError):
                    await execute_job(factory, bot, settings, job_data)
                await execute_job(factory, bot, settings, job_data)
            self.assertEqual(bot.send_message.await_count, 4)
            self.assertEqual([call.args[0] for call in bot.send_message.await_args_list], [111111111, 222222222, 333333333, 222222222])

            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                appointment = await connection.fetchrow(
                    "SELECT r.starts_at,v.title FROM booking_reservations r JOIN orders o ON o.id=r.order_id "
                    "JOIN service_versions v ON v.service_id=o.service_id AND v.version=o.service_version WHERE o.id=$1",
                    order_id,
                )
                self.assertIsNotNone(appointment)
                notification_text = bot.send_message.await_args_list[0].args[1]
                clinic_time = appointment["starts_at"].astimezone(ZoneInfo("Asia/Bangkok"))
                normalized_text = notification_text.replace("\u00a0", " ")
                self.assertIn("Новая запись на консультацию", notification_text)
                self.assertIn("Synthetic Client", notification_text)
                self.assertIn(f"@synthetic_{_client_id}", notification_text)
                self.assertIn(appointment["title"], notification_text)
                self.assertIn(clinic_time.strftime("%d.%m.%Y"), notification_text)
                self.assertIn(clinic_time.strftime("%H:%M"), notification_text)
                self.assertIn("7000", normalized_text.replace(" ", ""))
                self.assertIn("₽", notification_text)
                self.assertIn("Подтверждена", notification_text)
                self.assertNotIn("Synthetic private name", notification_text)
                self.assertNotIn("+70000000000", notification_text)
            finally:
                await connection.close()

            connection = await asyncpg.connect(_dsn(self.database_url))
            try:
                rows = await connection.fetch(
                    "SELECT admin_telegram_id,status FROM notification_deliveries WHERE job_id=$1 ORDER BY admin_telegram_id",
                    job_data["id"],
                )
                self.assertEqual([row["admin_telegram_id"] for row in rows], [111111111, 222222222, 333333333])
                self.assertTrue(all(row["status"] == "sent" for row in rows))
            finally:
                await connection.close()
        finally:
            await engine.dispose()

    async def test_admin_job_failure_rolls_back_payment_and_booking_confirmation(self) -> None:
        _client_id, order_id, attempt_id, provider_id = await self._seed_consultation_order()
        settings = self._settings("123456789")
        engine = create_engine(settings)
        factory = create_session_factory(engine)
        provider = Mock()
        provider.get_payment = AsyncMock(return_value={
            "id": provider_id,
            "status": "succeeded",
            "amount": {"value": "7000.00", "currency": "RUB"},
            "metadata": {"order_id": str(order_id)},
        })

        async def fail_admin_job(session, **kwargs):
            if kwargs["job_type"] == "admin_consultation_booked":
                raise RuntimeError("synthetic queue failure")
            return await enqueue_job_impl(session, **kwargs)

        try:
            with patch("miniapp.payments.YooKassaClient", return_value=provider):
                with patch("miniapp.payments.enqueue_job", new=fail_admin_job):
                    async with factory() as session:
                        with self.assertRaisesRegex(RuntimeError, "synthetic queue failure"):
                            await verify_and_apply_payment(settings, session, attempt_id, "integration.admin-booking")
        finally:
            await engine.dispose()

        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            order = await connection.fetchrow("SELECT payment_state,service_state FROM orders WHERE id=$1", order_id)
            self.assertEqual((order["payment_state"], order["service_state"]), ("unpaid", "awaiting_booking"))
            self.assertEqual(await connection.fetchval(
                "SELECT status FROM booking_reservations WHERE order_id=$1", order_id
            ), "reserved")
            self.assertEqual(await connection.fetchval(
                "SELECT count(*) FROM payment_events WHERE payment_attempt_id=$1", attempt_id
            ), 0)
            self.assertEqual(await connection.fetchval(
                "SELECT count(*) FROM background_jobs WHERE idempotency_key LIKE $1", f"%{order_id}%"
            ), 0)
        finally:
            await connection.close()

    async def test_absent_adm_ids_does_not_block_payment_or_create_deliveries(self) -> None:
        _client_id, order_id, attempt_id, provider_id = await self._seed_consultation_order()
        settings = self._settings(None)
        await self._confirm_payment(settings, order_id, attempt_id, provider_id)

        connection = await asyncpg.connect(_dsn(self.database_url))
        try:
            self.assertEqual(await connection.fetchval("SELECT payment_state FROM orders WHERE id=$1", order_id), "paid")
            self.assertEqual(await connection.fetchval("SELECT status FROM consultations WHERE order_id=$1", order_id), "scheduled")
            job_id = await connection.fetchval(
                "SELECT id FROM background_jobs WHERE idempotency_key=$1", f"admin-consultation-booked:{order_id}"
            )
            if job_id is not None:
                engine = create_engine(settings)
                factory = create_session_factory(engine)
                try:
                    await execute_job(factory, Mock(), settings, {
                        "id": job_id,
                        "job_type": "admin_consultation_booked",
                        "payload": {"order_id": str(order_id)},
                    })
                finally:
                    await engine.dispose()
                self.assertEqual(await connection.fetchval("SELECT count(*) FROM notification_deliveries WHERE job_id=$1", job_id), 0)
        finally:
            await connection.close()


if __name__ == "__main__":
    unittest.main()
