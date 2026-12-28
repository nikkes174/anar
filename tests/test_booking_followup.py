"""Durable consultation follow-up against a dedicated synthetic PostgreSQL database."""
import os
import unittest
import uuid
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import parse_qs, urlsplit

import asyncpg
from sqlalchemy import select

from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import _dsn, apply_migrations
from miniapp.models import BackgroundJob, Consultation, Order, Service, User
from miniapp.worker import execute_job


class BookingFollowupTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        url = os.getenv("TEST_DATABASE_URL", "").strip()
        parsed = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
        if (os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.scheme != "postgresql"
                or parsed.hostname not in {"127.0.0.1", "localhost"} or not parsed.path.startswith("/anar_test_")):
            raise unittest.SkipTest("Requires a dedicated local anar_test_* PostgreSQL database")
        cls.url = url

    async def asyncSetUp(self):
        await apply_migrations(self.url)
        self.settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.url,
            "MINIAPP_URL": "https://example.org/miniapp/", "ADM_IDS": "111111111", "CLINIC_TIMEZONE": "UTC"})
        self.engine = create_engine(self.settings)
        self.factory = create_session_factory(self.engine)
        self.now = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=1)
        self.order_ids = []
        self.bot = Mock()
        self.bot.send_message = AsyncMock(return_value=Mock(message_id=123))
        async with self.factory() as session:
            user = User(telegram_user_id=uuid.uuid4().int % (2**52) + 1, first_name="Synthetic")
            session.add(user)
            await session.commit()
            self.user_id, self.telegram_id = user.id, user.telegram_user_id

    async def asyncTearDown(self):
        conn = await asyncpg.connect(_dsn(self.url))
        try:
            async with conn.transaction():
                ids = [r["id"] for r in await conn.fetch(
                    "SELECT id FROM background_jobs WHERE payload->>'user_id'=$1", str(self.user_id))]
                await conn.execute("DELETE FROM notification_deliveries WHERE job_id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM background_jobs WHERE id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM booking_followups WHERE user_id=$1", self.user_id)
                await conn.execute("DELETE FROM consultations WHERE order_id=ANY($1::uuid[])", self.order_ids)
                await conn.execute("DELETE FROM order_history WHERE order_id=ANY($1::uuid[])", self.order_ids)
                await conn.execute("DELETE FROM orders WHERE id=ANY($1::uuid[])", self.order_ids)
                await conn.execute("DELETE FROM users WHERE id=$1", self.user_id)
        finally:
            await conn.close()
            await self.engine.dispose()

    async def activity(self, state, at, service_id=None):
        from miniapp.booking_followup import BookingActivityPayload, record_booking_activity
        async with self.factory() as session:
            user = await session.get(User, self.user_id)
            with patch("miniapp.booking_followup._utcnow", return_value=at):
                request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)))
                return await record_booking_activity(BookingActivityPayload(state=state, service_id=service_id), request, user, session)

    async def jobs(self):
        async with self.factory() as session:
            rows = (await session.scalars(select(BackgroundJob).where(
                BackgroundJob.job_type == "consultation_abandonment",
                BackgroundJob.payload["user_id"].astext == str(self.user_id),
            ).order_by(BackgroundJob.run_at))).all()
            return [{"id": r.id, "job_type": r.job_type, "payload": dict(r.payload),
                     "run_at": r.run_at, "status": r.status} for r in rows]

    async def deliver(self, job, at):
        with patch("miniapp.worker._utcnow", return_value=at):
            await execute_job(self.factory, self.bot, self.settings, dict(job))

    async def test_inactivity_reopen_and_restart_do_not_duplicate_delivery(self):
        await self.activity("started", self.now)
        await self.activity("started", self.now + timedelta(minutes=1))
        await self.activity("active", self.now + timedelta(minutes=20))
        jobs = await self.jobs()
        self.assertEqual(len(jobs), 1)
        # Reopen the engine to prove the pending job survives process-local state loss.
        await self.engine.dispose()
        self.engine = create_engine(self.settings)
        self.factory = create_session_factory(self.engine)
        await self.deliver(jobs[0], self.now + timedelta(minutes=30))
        self.bot.send_message.assert_not_awaited()
        deferred = [job for job in await self.jobs() if job["id"] != jobs[0]["id"]]
        self.assertTrue(deferred)
        self.assertGreaterEqual(deferred[-1]["run_at"], self.now + timedelta(minutes=50))
        await self.deliver(deferred[-1], self.now + timedelta(minutes=51))
        await self.deliver(deferred[-1], self.now + timedelta(minutes=51))
        self.bot.send_message.assert_awaited_once()
        call = self.bot.send_message.await_args
        self.assertEqual(call.args[0], self.telegram_id)
        self.assertIn("не завершили", call.args[1])
        button = call.kwargs["reply_markup"].inline_keyboard[0][0]
        self.assertEqual(button.text, "Записаться на консультацию")
        self.assertIn("consultation", button.web_app.url)
        await self.activity("started", self.now + timedelta(hours=2))
        for job in await self.jobs():
            await self.deliver(job, self.now + timedelta(hours=3))
        self.bot.send_message.assert_awaited_once()

    async def test_completed_booking_prevents_followup(self):
        await self.activity("started", self.now)
        job = (await self.jobs())[0]
        async with self.factory() as session:
            service = await session.scalar(select(Service).where(Service.service_type == "consultation").limit(1))
            self.assertIsNotNone(service)
            order = Order(id=uuid.uuid4(), client_id=self.user_id, service_id=service.id,
                service_version=service.current_version, amount_cents=100, currency="RUB", terms_version="synthetic",
                idempotency_key=str(uuid.uuid4()), request_fingerprint="a" * 64,
                request_status="new", service_state="scheduled", created_at=self.now + timedelta(minutes=5))
            session.add(order)
            await session.flush()
            self.order_ids.append(order.id)
            session.add(Consultation(id=uuid.uuid4(), order_id=order.id, client_id=self.user_id, status="scheduled"))
            await session.commit()
        await self.deliver(job, self.now + timedelta(minutes=31))
        self.bot.send_message.assert_not_awaited()

    async def test_disabled_notifications_prevent_followup(self):
        await self.activity("started", self.now)
        job = (await self.jobs())[0]
        async with self.factory() as session:
            user = await session.get(User, self.user_id)
            user.notifications_enabled = False
            await session.commit()
        await self.deliver(job, self.now + timedelta(minutes=31))
        self.bot.send_message.assert_not_awaited()

    async def test_followup_links_to_selected_service_or_catalog_if_unavailable(self):
        from miniapp.models import BookingFollowup, ServiceVersion
        async with self.factory() as session:
            service = Service(slug=f"test-followup-{uuid.uuid4()}", service_type="consultation", published=True)
            session.add(service)
            await session.flush()
            session.add(ServiceVersion(service_id=service.id, version=1, title="Synthetic", description="",
                price_cents=100, currency="RUB", terms_version="test", consultation_minutes=45, published=True))
            await session.commit()
            service_id = service.id
        try:
            await self.activity("started", self.now, service_id)
            job = (await self.jobs())[0]
            await self.deliver(job, self.now + timedelta(minutes=31))
            url = self.bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].web_app.url
            self.assertEqual(parse_qs(urlsplit(url).query)["service_id"], [str(service_id)])
            # Start a new generation after the cooldown, then unpublish the selected service.
            await self.activity("started", self.now + timedelta(hours=25), service_id)
            async with self.factory() as session:
                selected = await session.get(Service, service_id)
                selected.published = False
                await session.commit()
            next_job = (await self.jobs())[-1]
            await self.deliver(next_job, self.now + timedelta(hours=25, minutes=31))
            url = self.bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].web_app.url
            query = parse_qs(urlsplit(url).query)
            self.assertEqual(query["screen"], ["consultation"])
            self.assertNotIn("service_id", query)
        finally:
            conn = await asyncpg.connect(_dsn(self.url))
            try:
                await conn.execute("UPDATE booking_followups SET service_id=NULL WHERE user_id=$1", self.user_id)
                await conn.execute("DELETE FROM service_versions WHERE service_id=$1", service_id)
                await conn.execute("DELETE FROM services WHERE id=$1", service_id)
            finally:
                await conn.close()

    async def test_administrators_never_receive_followup(self):
        await self.activity("started", self.now)
        job = (await self.jobs())[0]
        self.settings = replace(self.settings, admin_telegram_ids=(self.telegram_id,))
        self.assertFalse((await self.activity("started", self.now))["scheduled"])
        await self.deliver(job, self.now + timedelta(minutes=31))
        self.bot.send_message.assert_not_awaited()

    async def test_manager_chat_never_schedules_or_delivers_followup(self):
        from miniapp.models import BookingFollowup, ServiceVersion
        async with self.factory() as session:
            service = Service(slug=f"test-manager-{uuid.uuid4()}", service_type="consultation", published=True)
            session.add(service)
            await session.flush()
            version = ServiceVersion(service_id=service.id, version=1, title="Synthetic", description="",
                price_cents=100, currency="RUB", terms_version="test", consultation_minutes=45,
                manager_request_enabled=True, published=True)
            session.add(version)
            await session.commit()
            service_id = service.id
        try:
            self.assertFalse((await self.activity("started", self.now, service_id))["scheduled"])
            self.assertEqual(await self.jobs(), [])
            # A previously queued follow-up must also be suppressed if the service switches to chat.
            async with self.factory() as session:
                version = await session.scalar(select(ServiceVersion).where(ServiceVersion.service_id == service_id))
                version.manager_request_enabled = False
                await session.commit()
            self.assertTrue((await self.activity("started", self.now, service_id))["scheduled"])
            job = (await self.jobs())[0]
            async with self.factory() as session:
                version = await session.scalar(select(ServiceVersion).where(ServiceVersion.service_id == service_id))
                version.manager_request_enabled = True
                await session.commit()
            await self.deliver(job, self.now + timedelta(minutes=31))
            self.bot.send_message.assert_not_awaited()
            async with self.factory() as session:
                followup = await session.get(BookingFollowup, self.user_id)
                self.assertEqual(followup.status, "completed")
        finally:
            conn = await asyncpg.connect(_dsn(self.url))
            try:
                await conn.execute("UPDATE booking_followups SET service_id=NULL WHERE user_id=$1", self.user_id)
                await conn.execute("DELETE FROM service_versions WHERE service_id=$1", service_id)
                await conn.execute("DELETE FROM services WHERE id=$1", service_id)
            finally:
                await conn.close()

    async def test_new_attempt_allowed_after_cooldown_and_activity_alone_does_not_start(self):
        await self.activity("active", self.now)
        self.assertEqual(await self.jobs(), [])
        await self.activity("started", self.now)
        first = (await self.jobs())[0]
        await self.deliver(first, self.now + timedelta(minutes=31))
        self.bot.send_message.assert_awaited_once()
        await self.activity("started", self.now + timedelta(hours=2))
        self.assertEqual(len(await self.jobs()), 1)
        await self.activity("started", self.now + timedelta(hours=25))
        jobs = await self.jobs()
        self.assertEqual(len(jobs), 2)
        second = next(job for job in jobs if job["id"] != first["id"])
        await self.deliver(second, self.now + timedelta(hours=25, minutes=31))
        self.assertEqual(self.bot.send_message.await_count, 2)
