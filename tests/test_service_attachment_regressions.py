"""Service pricing, private files and durable delivery regressions (isolated PostgreSQL)."""
from __future__ import annotations

import os
import hashlib
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from urllib.parse import quote, urlsplit
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Response
from aiogram.exceptions import TelegramNetworkError, TelegramRetryAfter
from sqlalchemy import delete, select

from miniapp.admin import ServiceCreatePayload, ServicePayload, create_service, update_service
from miniapp.booking import CreateOrderPayload, create_order
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import apply_migrations
from miniapp.models import (AccessGrant, AdminUser, BackgroundJob, NotificationDelivery, Order, OrderHistory,
                            Program, ProgramHistory, ProgramPeriod, RateLimit, Service, ServiceAttachment, ServiceVersion,
                            TaskEvent, TaskInstance, User)
from miniapp.programs import activate
from miniapp.service_attachments import attachment_path, store_service_attachment
from miniapp.service_delivery import eligible_attachment, queue_attachment, queue_program_attachment
from miniapp.worker import _send_service_attachment


class ServiceAttachmentRegressionTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        url = os.getenv("TEST_DATABASE_URL", "").strip()
        parsed = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
        if (os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.scheme != "postgresql"
                or parsed.hostname not in {"localhost", "127.0.0.1"} or not parsed.path.startswith("/anar_test_")):
            raise unittest.SkipTest("Requires isolated local anar_test_* PostgreSQL")
        cls.url = url

    async def asyncSetUp(self):
        await apply_migrations(self.url)
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.url,
                                           "MINIAPP_PRIVATE_MATERIALS_DIR": self.tmp.name, "CLINIC_TIMEZONE": "UTC"})
        self.engine = create_engine(self.settings)
        self.factory = create_session_factory(self.engine)
        self.service_ids, self.order_ids, self.program_ids, self.attachment_ids = [], [], [], []
        async with self.factory() as session:
            admin = AdminUser(username=f"attachment-test-{uuid.uuid4()}", password_hash="synthetic", role="owner")
            user = User(first_name="Synthetic", telegram_user_id=uuid.uuid4().int % (2**52) + 1)
            session.add_all([admin, user])
            await session.commit()
            self.admin_id, self.user_id = admin.id, user.id

    async def asyncTearDown(self):
        try:
            async with self.factory() as session:
                # Checkout creates a pending program even before an administrator starts it.
                derived = (await session.scalars(select(Program.id).where(Program.order_id.in_(self.order_ids)))).all()
                self.program_ids = list(set(self.program_ids) | set(derived))
                jobs = (await session.scalars(select(BackgroundJob.id).where(
                    (BackgroundJob.payload["order_id"].astext.in_([str(i) for i in self.order_ids])) |
                    (BackgroundJob.payload["program_id"].astext.in_([str(i) for i in self.program_ids]))))).all()
                await session.execute(delete(NotificationDelivery).where(NotificationDelivery.job_id.in_(jobs)))
                await session.execute(delete(BackgroundJob).where(BackgroundJob.id.in_(jobs)))
                await session.execute(delete(TaskEvent).where(TaskEvent.task_instance_id.in_(
                    select(TaskInstance.id).where(TaskInstance.program_id.in_(self.program_ids)))))
                await session.execute(delete(TaskInstance).where(TaskInstance.program_id.in_(self.program_ids)))
                await session.execute(delete(ProgramHistory).where(ProgramHistory.program_id.in_(self.program_ids)))
                await session.execute(delete(ProgramPeriod).where(ProgramPeriod.program_id.in_(self.program_ids)))
                await session.execute(delete(Program).where(Program.id.in_(self.program_ids)))
                await session.execute(delete(AccessGrant).where(AccessGrant.order_id.in_(self.order_ids)))
                await session.execute(delete(OrderHistory).where(OrderHistory.order_id.in_(self.order_ids)))
                await session.execute(delete(Order).where(Order.id.in_(self.order_ids)))
                await session.execute(delete(ServiceVersion).where(ServiceVersion.service_id.in_(self.service_ids)))
                await session.execute(delete(Service).where(Service.id.in_(self.service_ids)))
                await session.execute(delete(ServiceAttachment).where(ServiceAttachment.id.in_(self.attachment_ids)))
                await session.execute(delete(User).where(User.id == self.user_id))
                await session.execute(delete(AdminUser).where(AdminUser.id == self.admin_id))
                rate_key = hashlib.sha256(f"miniapp-order:{self.user_id}".encode()).hexdigest()
                await session.execute(delete(RateLimit).where(RateLimit.scope == "miniapp-order", RateLimit.subject_hash == rate_key))
                await session.commit()
        finally:
            await self.engine.dispose()
            self.tmp.cleanup()

    def upload_request(self, filename, chunks):
        async def stream():
            for chunk in chunks:
                yield chunk
        return SimpleNamespace(headers={"x-file-name": filename}, stream=stream,
                               app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)))

    async def upload(self):
        async with self.factory() as session:
            attachment = await store_service_attachment(self.upload_request(quote("Тест.pdf"), [b"%PDF-1.7\n", b"test"]), session)
            self.attachment_ids.append(attachment.id)
            return attachment

    async def service(self, kind="accompaniment", price=None, attachment=None):
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            result = await create_service(ServiceCreatePayload(service_type=kind, title="Synthetic", description="Test",
                price_cents=price, attachment_id=attachment, published=True), admin, session)
            self.service_ids.append(result["id"])
            return result["id"]

    async def order(self, service_id, *, accepted=False, paid=False, price=0, price_set=True):
        async with self.factory() as session:
            version = await session.scalar(select(ServiceVersion).where(ServiceVersion.service_id == service_id,
                                                                         ServiceVersion.version == 1))
            order = Order(id=uuid.uuid4(), client_id=self.user_id, service_id=service_id, service_version=1,
                          amount_cents=price, price_set=price_set, currency="RUB", terms_version=version.terms_version,
                          request_status="accepted" if accepted else "new", payment_state="paid" if paid else "unpaid",
                          service_state="awaiting_start", idempotency_key=str(uuid.uuid4()), request_fingerprint="a" * 64)
            session.add(order)
            await session.commit()
            self.order_ids.append(order.id)
            return order.id

    async def test_upload_validates_name_content_and_size_without_writing_invalid_files(self):
        for name, chunks, status in (("../bad.pdf", [b"%PDF-1.7"], 400), ("fake.pdf", [b"plain text"], 400),
                                      ("large.txt", [b"x" * (15 * 1024 * 1024 + 1)], 413)):
            async with self.factory() as session:
                with self.assertRaises(HTTPException) as error:
                    await store_service_attachment(self.upload_request(name, chunks), session)
                self.assertEqual(error.exception.status_code, status)
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])
        attachment = await self.upload()
        self.assertEqual(attachment.filename, "Тест.pdf")
        self.assertEqual(attachment_path(Path(self.tmp.name), attachment.storage_key).read_bytes(), b"%PDF-1.7\ntest")
        with self.assertRaises(ValueError):
            attachment_path(Path(self.tmp.name), "../secret.pdf")

    async def test_null_and_zero_prices_remain_distinct_in_order_snapshots(self):
        for price in (None, 0):
            service_id = await self.service(price=price)
            async with self.factory() as session:
                user = await session.get(User, self.user_id)
                request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)))
                payload = CreateOrderPayload(service_id=service_id, timezone="UTC", age_confirmed=True)
                result = await create_order(payload, request, Response(), user, session, str(uuid.uuid4()))
                order_id = uuid.UUID(result["id"])
                self.order_ids.append(order_id)
                self.assertEqual((result["amount_cents"], result["price_set"]), (0, price is not None))
                admin = await session.get(AdminUser, self.admin_id)
                await update_service(service_id, ServicePayload(title="Changed", description="Test", published=True,
                                                                price_cents=12345), admin, session)
                order = await session.get(Order, order_id)
                self.assertEqual((order.amount_cents, order.price_set), (0, price is not None))

    async def test_consultation_delivery_requires_acceptance_or_paid_snapshot_and_deduplicates(self):
        attachment = await self.upload()
        service_id = await self.service("consultation", 0, attachment.id)
        order_id = await self.order(service_id)
        now, zone = datetime.now(timezone.utc), ZoneInfo("UTC")
        async with self.factory() as session:
            self.assertIsNone(await eligible_attachment(session, order_id, now, zone))
            order = await session.get(Order, order_id)
            order.request_status = "accepted"
            await session.commit()
            self.assertIsNotNone(await eligible_attachment(session, order_id, now, zone))
            await queue_attachment(session, order_id, now)
            await queue_attachment(session, order_id, now)
            await session.commit()
            jobs = (await session.scalars(select(BackgroundJob).where(
                BackgroundJob.idempotency_key == f"service-attachment:{order_id}"))).all()
            self.assertEqual(len(jobs), 1)
            job_id = jobs[0].id
        bot = SimpleNamespace(send_document=AsyncMock(return_value=SimpleNamespace(message_id=123)))
        job = {"id": job_id, "payload": {"order_id": str(order_id)}}
        await _send_service_attachment(self.factory, bot, self.settings, job)
        await _send_service_attachment(self.factory, bot, self.settings, job)
        bot.send_document.assert_awaited_once()
        async with self.factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(NotificationDelivery.job_id == job_id))
            self.assertEqual((delivery.status, delivery.provider_message_id), ("sent", "123"))

    async def test_program_activation_queues_only_for_current_manually_paid_period(self):
        attachment = await self.upload()
        service_id = await self.service("accompaniment", 100, attachment.id)
        order_id = await self.order(service_id, accepted=True)
        now, zone = datetime.now(timezone.utc), ZoneInfo("UTC")
        async with self.factory() as session:
            program = Program(id=uuid.uuid4(), order_id=order_id, client_id=self.user_id, status="awaiting_start",
                              starts_on=now.date(), ends_on=now.date() + timedelta(days=10), duration_days=11)
            session.add(program)
            await session.flush()
            self.program_ids.append(program.id)
            period = ProgramPeriod(id=uuid.uuid4(), program_id=program.id, starts_on=now.date(), ends_on=program.ends_on,
                                   amount_cents=100, price_set=True, payment_status="unpaid", payment_source="manual",
                                   created_by=self.admin_id)
            session.add(period)
            await session.flush()
            await activate(session, program, zone)
            self.assertIsNone(await eligible_attachment(session, order_id, now, zone))
            self.assertIsNone(await session.scalar(select(BackgroundJob.id).where(
                BackgroundJob.idempotency_key == f"service-attachment:{order_id}")))
            period.payment_status, period.payment_marked_by, period.payment_marked_at = "paid", self.admin_id, now
            await session.flush()
            await queue_program_attachment(session, program, now, zone)
            await queue_program_attachment(session, program, now, zone)
            await session.commit()
            jobs = (await session.scalars(select(BackgroundJob).where(
                BackgroundJob.idempotency_key == f"service-attachment:{order_id}"))).all()
            self.assertEqual(len(jobs), 1)
            self.assertIsNotNone(await eligible_attachment(session, order_id, now, zone))

    async def test_paid_consultation_and_retryable_or_unknown_file_delivery(self):
        attachment = await self.upload()
        service_id = await self.service("consultation", 100, attachment.id)
        retry_order = await self.order(service_id, accepted=True, price=100)
        unknown_order = await self.order(service_id, accepted=True, price=100)
        now, zone = datetime.now(timezone.utc), ZoneInfo("UTC")
        async with self.factory() as session:
            self.assertIsNone(await eligible_attachment(session, retry_order, now, zone))
            for order_id in (retry_order, unknown_order):
                order = await session.get(Order, order_id)
                order.payment_state = "paid"
            await session.flush()
            for order_id in (retry_order, unknown_order):
                self.assertIsNotNone(await eligible_attachment(session, order_id, now, zone))
                await queue_attachment(session, order_id, now)
            await session.commit()
            ids = {j.payload["order_id"]: j.id for j in (await session.scalars(select(BackgroundJob).where(
                BackgroundJob.idempotency_key.in_([f"service-attachment:{i}" for i in (retry_order, unknown_order)])))).all()}
        retry_bot = SimpleNamespace(send_document=AsyncMock(side_effect=[
            TelegramRetryAfter(method=Mock(), message="retry", retry_after=1), SimpleNamespace(message_id=456)]))
        retry_job = {"id": ids[str(retry_order)], "payload": {"order_id": str(retry_order)}}
        with self.assertRaises(RuntimeError):
            await _send_service_attachment(self.factory, retry_bot, self.settings, retry_job)
        await _send_service_attachment(self.factory, retry_bot, self.settings, retry_job)
        await _send_service_attachment(self.factory, retry_bot, self.settings, retry_job)
        self.assertEqual(retry_bot.send_document.await_count, 2)
        unknown_bot = SimpleNamespace(send_document=AsyncMock(side_effect=TelegramNetworkError(method=Mock(), message="unknown")))
        unknown_job = {"id": ids[str(unknown_order)], "payload": {"order_id": str(unknown_order)}}
        await _send_service_attachment(self.factory, unknown_bot, self.settings, unknown_job)
        await _send_service_attachment(self.factory, unknown_bot, self.settings, unknown_job)
        unknown_bot.send_document.assert_awaited_once()
        async with self.factory() as session:
            statuses = dict((await session.execute(select(NotificationDelivery.job_id, NotificationDelivery.status).where(
                NotificationDelivery.job_id.in_(ids.values())))).all())
            self.assertEqual(statuses, {ids[str(retry_order)]: "sent", ids[str(unknown_order)]: "unknown"})

    async def test_cancellation_and_new_version_do_not_change_original_attachment(self):
        attachment = await self.upload()
        service_id = await self.service("consultation", 0, attachment.id)
        order_id = await self.order(service_id, accepted=True)
        now, zone = datetime.now(timezone.utc), ZoneInfo("UTC")
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            await update_service(service_id, ServicePayload(title="New version", description="Test",
                price_cents=None, attachment_id=None, published=True), admin, session)
            eligible = await eligible_attachment(session, order_id, now, zone)
            self.assertEqual(eligible[0].id, attachment.id)
            await queue_attachment(session, order_id, now)
            await session.commit()
            job_id = await session.scalar(select(BackgroundJob.id).where(
                BackgroundJob.idempotency_key == f"service-attachment:{order_id}"))
            order = await session.get(Order, order_id)
            order.request_status = "canceled"
            await session.commit()
        bot = SimpleNamespace(send_document=AsyncMock())
        await _send_service_attachment(self.factory, bot, self.settings,
                                       {"id": job_id, "payload": {"order_id": str(order_id)}})
        bot.send_document.assert_not_awaited()
