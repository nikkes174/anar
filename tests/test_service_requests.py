"""Transactional service requests and Telegram delivery on isolated PostgreSQL."""
from __future__ import annotations

import asyncio
import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from urllib.parse import urlsplit
from unittest.mock import AsyncMock, Mock, patch

import asyncpg
from fastapi import HTTPException, Response
from sqlalchemy import select

from miniapp.admin import (
    ConsultationStatusPayload, MoveConsultationPayload, OrderStatusPayload, StartProgramPayload,
    dashboard, financials, finish_program, legacy_admin_cancel, move_consultation, start_program,
    update_consultation_status, update_order_status,
)
from miniapp.booking import CreateOrderPayload, create_order
from miniapp.cabinet import cabinet_materials, download_material
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import _dsn, apply_migrations
from miniapp.models import AdminUser, AvailabilitySlot, ProgramPeriod, Resource, ResourceAssignment, Service, ServiceVersion, User
from miniapp.program_admin import PeriodPaymentPayload, update_period_payment
from miniapp.worker import execute_job


class ServiceRequestIntegrationTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        url = os.getenv("TEST_DATABASE_URL", "").strip()
        parsed = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
        if (os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.scheme != "postgresql"
                or parsed.hostname not in {"127.0.0.1", "localhost"} or not parsed.path.startswith("/anar_test_")):
            raise unittest.SkipTest("Requires a dedicated local anar_test_* PostgreSQL database")
        cls.database_url = url

    async def asyncSetUp(self):
        await apply_migrations(self.database_url)
        self.settings = CoreSettings.load({
            "APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url,
            "ADM_IDS": "111111111,222222222,333333333", "CLINIC_TIMEZONE": "Asia/Tokyo",
        })
        self.engine = create_engine(self.settings)
        self.factory = create_session_factory(self.engine)
        suffix = uuid.uuid4().hex
        async with self.factory() as session:
            users = [
                User(telegram_user_id=uuid.uuid4().int % (2**52) + 1, first_name="Synthetic",
                     last_name="Client", username="synthetic_client"),
                User(telegram_user_id=uuid.uuid4().int % (2**52) + 1, first_name="Second"),
            ]
            services = [Service(slug=f"test-{kind}-{suffix}", service_type=kind, published=True, current_version=1)
                        for kind in ("consultation", "accompaniment")]
            admin = AdminUser(username=f"test-owner-{suffix}", password_hash="synthetic", role="owner")
            starts = datetime.now(timezone.utc) + timedelta(days=5, seconds=uuid.uuid4().int % 5000)
            slot = AvailabilitySlot(specialist_id=uuid.uuid4().int % 2_000_000_000 + 1,
                                    starts_at=starts, ends_at=starts + timedelta(hours=1), status="free")
            session.add_all([*users, *services, admin, slot])
            await session.flush()
            for service in services:
                session.add(ServiceVersion(service_id=service.id, version=1, title="Synthetic " + service.service_type,
                                           description="Test", price_cents=123456, currency="RUB", terms_version="test",
                                           duration_days=30 if service.service_type == "accompaniment" else None,
                                           published=True))
            await session.commit()
            self.users = [u.id for u in users]
            self.services = [s.id for s in services]
            self.slot_id, self.admin_id = slot.id, admin.id
            self.slot_ids, self.resource_ids = [slot.id], []

    async def asyncTearDown(self):
        # Delete only this fixture's synthetic rows, in foreign-key order.
        conn = await asyncpg.connect(_dsn(self.database_url))
        try:
            orders = await conn.fetch("SELECT id FROM orders WHERE service_id=ANY($1::bigint[])", self.services)
            ids = [row["id"] for row in orders]
            consultations = [r["id"] for r in await conn.fetch("SELECT id FROM consultations WHERE order_id=ANY($1::uuid[])", ids)]
            programs = [r["id"] for r in await conn.fetch("SELECT id FROM programs WHERE order_id=ANY($1::uuid[])", ids)]
            tasks = [r["id"] for r in await conn.fetch("SELECT id FROM task_instances WHERE program_id=ANY($1::uuid[])", programs)]
            jobs = [r["id"] for r in await conn.fetch(
                "SELECT id FROM background_jobs WHERE payload->>'order_id'=ANY($1::text[]) "
                "OR payload->>'consultation_id'=ANY($2::text[]) OR payload->>'program_id'=ANY($3::text[]) "
                "OR payload->>'task_id'=ANY($4::text[]) OR payload->>'user_id'=ANY($5::text[])",
                list(map(str, ids)), list(map(str, consultations)), list(map(str, programs)), list(map(str, tasks)),
                list(map(str, self.users)))]
            async with conn.transaction():
                await conn.execute("DELETE FROM notification_deliveries WHERE job_id=ANY($1::uuid[])", jobs)
                await conn.execute("DELETE FROM background_jobs WHERE id=ANY($1::uuid[])", jobs)
                await conn.execute("DELETE FROM task_events WHERE task_instance_id=ANY($1::uuid[])", tasks)
                await conn.execute("DELETE FROM task_instances WHERE id=ANY($1::uuid[])", tasks)
                await conn.execute("DELETE FROM check_ins WHERE program_id=ANY($1::uuid[])", programs)
                await conn.execute("DELETE FROM program_renewal_requests WHERE program_id=ANY($1::uuid[])", programs)
                await conn.execute("DELETE FROM program_periods WHERE program_id=ANY($1::uuid[])", programs)
                await conn.execute("DELETE FROM pause_intervals WHERE program_id=ANY($1::uuid[])", programs)
                await conn.execute("DELETE FROM program_history WHERE program_id=ANY($1::uuid[])", programs)
                await conn.execute("DELETE FROM programs WHERE id=ANY($1::uuid[])", programs)
                await conn.execute("DELETE FROM consultation_history WHERE consultation_id=ANY($1::uuid[])", consultations)
                await conn.execute("DELETE FROM consultation_change_requests WHERE consultation_id=ANY($1::uuid[])", consultations)
                await conn.execute("DELETE FROM consultations WHERE id=ANY($1::uuid[])", consultations)
                await conn.execute("DELETE FROM booking_reservations WHERE order_id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM access_grants WHERE order_id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM resource_assignments WHERE resource_id=ANY($1::uuid[])", self.resource_ids)
                await conn.execute("DELETE FROM resources WHERE id=ANY($1::uuid[])", self.resource_ids)
                await conn.execute("DELETE FROM consent_acceptances WHERE order_id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM refund_events WHERE refund_id IN (SELECT id FROM refunds WHERE order_id=ANY($1::uuid[]))", ids)
                await conn.execute("DELETE FROM refunds WHERE order_id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM payment_events WHERE payment_attempt_id IN (SELECT id FROM payment_attempts WHERE order_id=ANY($1::uuid[]))", ids)
                await conn.execute("DELETE FROM payment_attempts WHERE order_id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM order_history WHERE order_id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM orders WHERE id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM availability_slots WHERE id=ANY($1::bigint[])", self.slot_ids)
                await conn.execute("DELETE FROM service_versions WHERE service_id=ANY($1::bigint[])", self.services)
                await conn.execute("DELETE FROM services WHERE id=ANY($1::bigint[])", self.services)
                await conn.execute("DELETE FROM users WHERE id=ANY($1::bigint[])", self.users)
                await conn.execute("DELETE FROM admin_users WHERE id=$1", self.admin_id)
        finally:
            await conn.close()
            await self.engine.dispose()

    async def place(self, user_index=0, service_index=0, key="synthetic-request-key", age=True, slot=True):
        async with self.factory() as session:
            user = await session.get(User, self.users[user_index])
            response = Response()
            payload = CreateOrderPayload(service_id=self.services[service_index], timezone="Europe/Moscow",
                age_confirmed=age, slot_id=self.slot_id if slot else None,
                **(dict(patient_name="Synthetic Patient", patient_age=32, patient_weight_kg="72.50",
                        consultation_topic="Synthetic consultation question") if service_index == 0 else {}))
            result = await create_order(payload, SimpleNamespace(), response, user, session, key)
            return result, response.status_code

    async def rows(self, sql, *args):
        conn = await asyncpg.connect(_dsn(self.database_url))
        try:
            return await conn.fetch(sql, *args)
        finally:
            await conn.close()

    async def test_booking_is_atomic_idempotent_without_documents_or_payment(self):
        first, _ = await self.place()
        second, status = await self.place()
        self.assertEqual(status, 200)
        self.assertEqual(first["id"], second["id"])
        self.assertTrue(second["reused"])
        order_id = uuid.UUID(first["id"])
        order = (await self.rows("SELECT payment_state,service_state FROM orders WHERE id=$1", order_id))[0]
        self.assertEqual((order["payment_state"], order["service_state"]), ("unpaid", "scheduled"))
        self.assertEqual(len(await self.rows("SELECT id FROM booking_reservations WHERE order_id=$1 AND status='booked' AND expires_at IS NULL", order_id)), 1)
        self.assertEqual(len(await self.rows("SELECT id FROM consultations WHERE order_id=$1 AND status='scheduled'", order_id)), 1)
        self.assertEqual({r["grant_type"] for r in await self.rows("SELECT grant_type FROM access_grants WHERE order_id=$1 AND status='active'", order_id)}, {"cabinet", "consultation"})
        self.assertEqual(len(await self.rows("SELECT id FROM consent_acceptances WHERE order_id=$1", order_id)), 0)
        self.assertEqual(len(await self.rows("SELECT id FROM payment_attempts WHERE order_id=$1", order_id)), 0)
        self.assertEqual(len(await self.rows("SELECT id FROM background_jobs WHERE job_type='admin_service_request' AND payload->>'order_id'=$1", str(order_id))), 1)
        self.assertEqual(len(await self.rows("SELECT id FROM background_jobs WHERE job_type='consultation_reminder' AND payload->>'consultation_id' IN (SELECT id::text FROM consultations WHERE order_id=$1)", order_id)), 2)
        with self.assertRaises(HTTPException) as error:
            await self.place(age=False, key="synthetic-underage-key")
        self.assertEqual(error.exception.status_code, 400)
        with self.assertRaises(HTTPException) as error:
            await self.place(service_index=1, slot=False)
        self.assertEqual(error.exception.status_code, 409)

    async def test_concurrent_clients_cannot_book_same_slot(self):
        results = await asyncio.gather(self.place(0), self.place(1), return_exceptions=True)
        success = [r for r in results if isinstance(r, tuple)]
        errors = [r for r in results if isinstance(r, HTTPException)]
        self.assertEqual(len(success), 1, results)
        self.assertEqual([e.status_code for e in errors], [409], results)
        self.assertEqual(len(await self.rows("SELECT id FROM booking_reservations WHERE slot_id=$1 AND status='booked'", self.slot_id)), 1)

    async def test_intake_is_atomic_scoped_and_idempotent(self):
        from decimal import Decimal

        first, _ = await self.place()
        order_id = uuid.UUID(first["id"])
        row = (await self.rows("SELECT id,patient_name,patient_age,patient_weight_kg,consultation_topic "
                               "FROM consultations WHERE order_id=$1", order_id))[0]
        self.assertEqual((row["patient_name"], row["patient_age"], row["patient_weight_kg"], row["consultation_topic"]),
                         ("Synthetic Patient", 32, Decimal("72.50"), "Synthetic consultation question"))
        async with self.factory() as session:
            user = await session.get(User, self.users[0])
            changed = CreateOrderPayload(service_id=self.services[0], slot_id=self.slot_id, timezone="Europe/Moscow",
                age_confirmed=True, patient_name="Synthetic Patient", patient_age=32,
                patient_weight_kg="72.5", consultation_topic="A different synthetic question")
            with self.assertRaises(HTTPException) as error:
                await create_order(changed, SimpleNamespace(), Response(), user, session, "synthetic-request-key")
            self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(len(await self.rows("SELECT id FROM consultations WHERE order_id=$1", order_id)), 1)
        self.assertEqual(len(await self.rows("SELECT id FROM background_jobs WHERE job_type='admin_service_request' "
                                             "AND payload->>'order_id'=$1", str(order_id))), 1)

        job_id = (await self.rows("SELECT id FROM background_jobs WHERE job_type='admin_service_request' "
                                  "AND payload->>'order_id'=$1", str(order_id)))[0]["id"]
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=42))
        await execute_job(self.factory, bot, self.settings, {"id": job_id, "job_type": "admin_service_request",
                                                           "payload": {"order_id": str(order_id)}})
        self.assertEqual(bot.send_message.await_count, 3)
        for call in bot.send_message.await_args_list:
            self.assertIn("Synthetic Patient", call.args[1])
            self.assertNotIn("Synthetic consultation question", call.args[1])
            self.assertNotIn("72.50", call.args[1])
            self.assertNotIn("32", call.args[1])
            self.assertEqual(call.kwargs["reply_markup"].inline_keyboard[0][0].url, "https://t.me/synthetic_client")

    async def test_new_consultation_requires_intake_but_legacy_replay_remains_possible(self):
        async with self.factory() as session:
            user = await session.get(User, self.users[0])
            payload = CreateOrderPayload(service_id=self.services[0], slot_id=self.slot_id,
                                         timezone="Europe/Moscow", age_confirmed=True)
            with self.assertRaises(HTTPException) as error:
                await create_order(payload, SimpleNamespace(), Response(), user, session, "synthetic-no-intake-key")
            self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(len(await self.rows("SELECT id FROM orders WHERE service_id=$1", self.services[0])), 0)

        from miniapp.booking import _order_fingerprint
        first, _ = await self.place()
        async with self.factory() as session:
            from miniapp.models import Order
            order = await session.get(Order, uuid.UUID(first["id"]))
            order.request_fingerprint = _order_fingerprint(payload)
            await session.commit()
            user = await session.get(User, self.users[0])
            response = Response()
            replay = await create_order(payload, SimpleNamespace(), response, user, session, "synthetic-request-key")
            self.assertEqual((replay["id"], response.status_code), (first["id"], 200))

    async def test_admin_intake_detail_is_private_and_search_uses_entered_name(self):
        from dataclasses import replace
        from httpx import ASGITransport, AsyncClient
        from miniapp.api import create_app
        from miniapp.models import Consultation
        from tests.test_miniapp_core import signed_init_data

        result, _ = await self.place()
        row = (await self.rows("SELECT id FROM consultations WHERE order_id=$1", uuid.UUID(result["id"])))[0]
        cid = row["id"]
        telegram_ids = [r["telegram_user_id"] for r in await self.rows(
            "SELECT telegram_user_id FROM users WHERE id=ANY($1::bigint[]) ORDER BY id", self.users)]
        client_tid, admin_tid = telegram_ids
        token = "123456:synthetic-test-token"
        app = create_app(replace(self.settings, telegram_bot_token=token, admin_telegram_ids=(admin_tid,)))
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                async def login(tid):
                    response = await client.post("/api/miniapp/auth/telegram", json={"init_data": signed_init_data(
                        token, auth_date=int(datetime.now(timezone.utc).timestamp()), user_id=tid)})
                    self.assertEqual(response.status_code, 200, response.text)

                endpoint = f"/api/admin/consultations/{cid}"
                self.assertEqual((await client.get(endpoint)).status_code, 401)
                await login(client_tid)
                self.assertEqual((await client.get(endpoint)).status_code, 401)
                client.cookies.clear()
                await login(admin_tid)
                self.assertEqual((await client.get("/api/miniapp/bootstrap")).status_code, 200)
                detail = await client.get(endpoint)
                self.assertEqual(detail.status_code, 200, detail.text)
                self.assertEqual(detail.headers.get("cache-control"), "no-store")
                data = detail.json()
                self.assertEqual((data["patient_name"], data["patient_age"], data["patient_weight_kg"],
                                  data["consultation_topic"], data["service_name"], data["amount_cents"], data["dialog_url"]),
                                 ("Synthetic Patient", 32, "72.50", "Synthetic consultation question",
                                  "Synthetic consultation", 123456, "https://t.me/synthetic"))
                found = await client.get("/api/admin/consultations", params={"q": "Synthetic Patient"})
                self.assertEqual(found.status_code, 200)
                self.assertEqual([item["id"] for item in found.json()["consultations"]], [str(cid)])
                for path in ("/api/admin/consultations", "/api/admin/dashboard", f"/api/admin/clients/{self.users[0]}"):
                    listed = await client.get(path)
                    self.assertEqual(listed.status_code, 200, listed.text)
                    self.assertIn("Synthetic Patient", listed.text)
                    for field in ("consultation_topic", "patient_age", "patient_weight_kg", "Synthetic consultation question"):
                        self.assertNotIn(field, listed.text)
                async with self.factory() as session:
                    item = await session.get(Consultation, cid)
                    item.patient_name = item.patient_age = item.patient_weight_kg = item.consultation_topic = None
                    await session.commit()
                legacy = (await client.get(endpoint)).json()
                self.assertEqual((legacy["patient_name"], legacy["patient_age"], legacy["patient_weight_kg"], legacy["consultation_topic"]),
                                 ("Test", None, None, None))
        finally:
            await app.state.engine.dispose()
            conn = await asyncpg.connect(_dsn(self.database_url))
            try:
                await conn.execute("DELETE FROM admin_users WHERE telegram_user_id=$1", admin_tid)
            finally:
                await conn.close()

    async def test_queue_failure_rolls_back_booking_and_access(self):
        from miniapp.jobs import enqueue_job
        async def fail(session, **kwargs):
            if kwargs["job_type"] == "admin_service_request":
                raise RuntimeError("synthetic queue outage")
            return await enqueue_job(session, **kwargs)
        with patch("miniapp.booking.enqueue_job", new=fail):
            with self.assertRaisesRegex(RuntimeError, "synthetic queue outage"):
                await self.place()
        self.assertEqual(len(await self.rows("SELECT id FROM orders WHERE service_id=$1", self.services[0])), 0)
        self.assertEqual(len(await self.rows("SELECT id FROM booking_reservations WHERE slot_id=$1", self.slot_id)), 0)
        self.assertEqual(len(await self.rows("SELECT id FROM access_grants WHERE client_id=$1", self.users[0])), 0)

    async def test_accompaniment_waits_for_administrator(self):
        result, _ = await self.place(service_index=1, slot=False)
        order_id = uuid.UUID(result["id"])
        program = (await self.rows("SELECT id,status FROM programs WHERE order_id=$1", order_id))[0]
        self.assertEqual(program["status"], "awaiting_start")
        self.assertEqual([r["grant_type"] for r in await self.rows("SELECT grant_type FROM access_grants WHERE order_id=$1", order_id)], ["cabinet"])
        async with self.factory() as session:
            resource = Resource(title="Synthetic private PDF", resource_type="pdf", private_storage_key="synthetic.pdf", published=True)
            session.add(resource)
            await session.flush()
            self.resource_ids.append(resource.id)
            session.add(ResourceAssignment(resource_id=resource.id, client_id=self.users[0], order_id=order_id))
            await session.commit()
            user = await session.get(User, self.users[0])
            self.assertNotIn(str(resource.id), [r["id"] for r in (await cabinet_materials(user, session))["materials"]])
            with self.assertRaises(HTTPException) as denied:
                await download_material(resource.id, SimpleNamespace(), user, session)
            self.assertEqual(denied.exception.status_code, 403)
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            await start_program(program["id"], StartProgramPayload(starts_on=datetime.now(timezone.utc).date()), admin, session)
        self.assertEqual((await self.rows("SELECT status FROM programs WHERE id=$1", program["id"]))[0]["status"], "active")
        self.assertEqual(len(await self.rows("SELECT id FROM access_grants WHERE order_id=$1 AND grant_type='accompaniment' AND status='active'", order_id)), 1)
        async with self.factory() as session:
            user = await session.get(User, self.users[0])
            self.assertNotIn(str(self.resource_ids[0]), [r["id"] for r in (await cabinet_materials(user, session))["materials"]])
            admin = await session.get(AdminUser, self.admin_id)
            period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program["id"]))
            await update_period_payment(program["id"], period.id, PeriodPaymentPayload(payment_status="paid"), admin, session)
            self.assertIn(str(self.resource_ids[0]), [r["id"] for r in (await cabinet_materials(user, session))["materials"]])

    async def test_unpaid_booking_reminders_move_and_cancel(self):
        result, _ = await self.place()
        order_id = uuid.UUID(result["id"])
        consultation = (await self.rows("SELECT id,reservation_id FROM consultations WHERE order_id=$1", order_id))[0]
        cid, old_reservation = consultation["id"], consultation["reservation_id"]
        reminders = await self.rows(
            "SELECT id,payload FROM background_jobs WHERE job_type='consultation_reminder' AND payload->>'consultation_id'=$1", str(cid))
        self.assertEqual(len(reminders), 2)
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=44))
        await execute_job(self.factory, bot, self.settings, {
            "id": reminders[0]["id"], "job_type": "consultation_reminder", "payload": {"consultation_id": str(cid)},
        })
        bot.send_message.assert_awaited_once()
        async with self.factory() as session:
            slot = await session.get(AvailabilitySlot, self.slot_id)
            new = AvailabilitySlot(specialist_id=slot.specialist_id, starts_at=slot.starts_at + timedelta(days=2),
                                   ends_at=slot.ends_at + timedelta(days=2), status="free")
            session.add(new)
            await session.flush()
            self.slot_ids.append(new.id)
            await session.commit()
            admin = await session.get(AdminUser, self.admin_id)
            moved = await move_consultation(cid, MoveConsultationPayload(slot_id=new.id), admin, session)
        new_reservation = uuid.UUID(moved["reservation_id"])
        self.assertNotEqual(old_reservation, new_reservation)
        self.assertEqual((await self.rows("SELECT status FROM booking_reservations WHERE id=$1", old_reservation))[0]["status"], "canceled")
        statuses = await self.rows("SELECT status FROM background_jobs WHERE job_type='consultation_reminder' AND payload->>'consultation_id'=$1", str(cid))
        self.assertEqual(sorted(r["status"] for r in statuses), ["canceled", "canceled", "pending", "pending"])
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            await update_consultation_status(cid, ConsultationStatusPayload(status="canceled"), admin, session)
        self.assertEqual((await self.rows("SELECT status FROM booking_reservations WHERE id=$1", new_reservation))[0]["status"], "canceled")
        self.assertEqual(len(await self.rows("SELECT id FROM background_jobs WHERE job_type='consultation_reminder' AND payload->>'consultation_id'=$1 AND status='canceled'", str(cid))), 4)
        self.assertEqual((await self.rows("SELECT payment_state FROM orders WHERE id=$1", order_id))[0]["payment_state"], "unpaid")
        intake = (await self.rows("SELECT patient_name,patient_age,patient_weight_kg,consultation_topic FROM consultations WHERE id=$1", cid))[0]
        self.assertEqual((intake["patient_name"], intake["patient_age"], str(intake["patient_weight_kg"]), intake["consultation_topic"]),
                         ("Synthetic Patient", 32, "72.50", "Synthetic consultation question"))

    async def test_admin_notifications_use_direct_chat_and_retry_independently(self):
        first, _ = await self.place()
        second, _ = await self.place(user_index=1, service_index=1, slot=False, key="synthetic-second-key")
        for result, expected_url, expected_title in (
            (first, "https://t.me/synthetic_client", "Новая запись на консультацию"),
            (second, f"tg://user?id={(await self.rows('SELECT telegram_user_id FROM users WHERE id=$1', self.users[1]))[0]['telegram_user_id']}", "Новая заявка на персональное сопровождение"),
        ):
            rows = await self.rows("SELECT id,job_type FROM background_jobs WHERE job_type='admin_service_request' AND payload->>'order_id'=$1", result["id"])
            job = {"id": rows[0]["id"], "job_type": rows[0]["job_type"], "payload": {"order_id": result["id"]}}
            bot = Mock()
            class Retryable(Exception):
                pass
            bot.send_message = AsyncMock(side_effect=[Mock(message_id=1), Retryable(), Mock(message_id=3), Mock(message_id=2)])
            with patch("miniapp.worker.TelegramRetryAfter", Retryable):
                with self.assertRaises(RuntimeError):
                    await execute_job(self.factory, bot, self.settings, job)
                await execute_job(self.factory, bot, self.settings, job)
            calls = bot.send_message.await_args_list
            self.assertEqual([c.args[0] for c in calls], [111111111, 222222222, 333333333, 222222222])
            for call in calls:
                self.assertIn(expected_title, call.args[1])
                self.assertIn("1 234,56", call.args[1])
                button = call.kwargs["reply_markup"].inline_keyboard[0][0]
                self.assertEqual((button.text, button.url, button.web_app), ("Открыть диалог", expected_url, None))
            self.assertEqual(len(await self.rows("SELECT id FROM notification_deliveries WHERE job_id=$1 AND status='sent'", job["id"])), 3)

    async def test_all_admin_cancellation_paths_sync_request_reservation_and_statistics(self):
        starts = (await self.rows("SELECT starts_at FROM availability_slots WHERE id=$1", self.slot_id))[0]["starts_at"]
        day = starts.date()
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)))
        for path, expected_request in (("status", "canceled"), ("legacy", "canceled"),
                                       ("order", "canceled"), ("reject", "rejected")):
            with self.subTest(path=path):
                result, _ = await self.place(key=f"synthetic-cancel-{path}-key")
                order_id = uuid.UUID(result["id"])
                row = (await self.rows("SELECT id,reservation_id FROM consultations WHERE order_id=$1", order_id))[0]
                async with self.factory() as session:
                    admin = await session.get(AdminUser, self.admin_id)
                    before = await financials(day, day, admin, session)
                    if path == "status":
                        await update_consultation_status(row["id"], ConsultationStatusPayload(status="canceled"), admin, session)
                    elif path == "legacy":
                        await legacy_admin_cancel(row["id"], {"reopen_slot": True}, admin, session)
                    else:
                        await update_order_status(order_id, OrderStatusPayload(status=expected_request), admin, session)
                    after = await financials(day, day, admin, session)
                    summary = await dashboard(request, admin, session)
                self.assertEqual(after["consultations"], before["consultations"] - 1)
                self.assertNotIn(str(row["id"]), [item["id"] for item in summary["upcoming"]])
                state = (await self.rows(
                    "SELECT o.request_status,o.service_state,o.payment_state,c.status AS consultation_status,"
                    "r.status AS reservation_status FROM orders o JOIN consultations c ON c.order_id=o.id "
                    "JOIN booking_reservations r ON r.id=c.reservation_id WHERE o.id=$1", order_id))[0]
                self.assertEqual(tuple(state.values()), (expected_request, "canceled", "unpaid", "canceled", "canceled"))
                self.assertEqual(len(await self.rows(
                    "SELECT id FROM background_jobs WHERE job_type='consultation_reminder' "
                    "AND payload->>'consultation_id'=$1 AND status IN ('pending','retry')", str(row["id"]))), 0)

    async def test_concurrent_accompaniment_requests_are_unique_and_completed_can_renew(self):
        results = await asyncio.gather(
            self.place(service_index=1, slot=False, key="synthetic-accompany-key-one"),
            self.place(service_index=1, slot=False, key="synthetic-accompany-key-two"),
            return_exceptions=True,
        )
        successful = [result[0] for result in results if isinstance(result, tuple)]
        rejected = [result for result in results if isinstance(result, HTTPException)]
        self.assertTrue(successful, results)
        self.assertEqual(len(successful) + len(rejected), 2, results)
        self.assertTrue(all(error.status_code == 409 for error in rejected), results)
        self.assertEqual(len({result["id"] for result in successful}), 1)
        order_id = uuid.UUID(successful[0]["id"])
        rows = await self.rows("SELECT id FROM orders WHERE client_id=$1 AND service_id=$2", self.users[0], self.services[1])
        self.assertEqual([row["id"] for row in rows], [order_id])
        self.assertEqual(len(await self.rows("SELECT id FROM background_jobs WHERE job_type='admin_service_request' AND payload->>'order_id'=$1", str(order_id))), 1)
        program = (await self.rows("SELECT id FROM programs WHERE order_id=$1", order_id))[0]["id"]
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            await finish_program(program, admin, session)
        renewed, _ = await self.place(service_index=1, slot=False, key="synthetic-accompany-renewal")
        self.assertNotEqual(renewed["id"], str(order_id))
        self.assertEqual((await self.rows("SELECT status FROM programs WHERE order_id=$1", uuid.UUID(renewed["id"])))[0]["status"], "awaiting_start")

    async def test_admin_notification_uses_clinic_timezone_and_falls_back_without_button(self):
        from aiogram.exceptions import TelegramBadRequest
        from aiogram.methods import SendMessage
        from miniapp.models import AppSetting

        result, _ = await self.place()
        order_id = uuid.UUID(result["id"])
        job_id = (await self.rows("SELECT id FROM background_jobs WHERE job_type='admin_service_request' AND payload->>'order_id'=$1", str(order_id)))[0]["id"]
        job = {"id": job_id, "job_type": "admin_service_request", "payload": {"order_id": str(order_id)}}
        starts = (await self.rows("SELECT starts_at FROM availability_slots WHERE id=$1", self.slot_id))[0]["starts_at"]
        async with self.factory() as session:
            previous = await session.get(AppSetting, "clinic.timezone")
            saved = dict(previous.setting_value) if previous else None
            if previous:
                previous.setting_value = {"name": "Europe/Moscow"}
            else:
                session.add(AppSetting(setting_key="clinic.timezone", setting_value={"name": "Europe/Moscow"}))
            await session.commit()
        try:
            bot = Mock()
            bad_button = TelegramBadRequest(method=SendMessage(chat_id=111111111, text="synthetic"), message="Bad Request: BUTTON_URL_INVALID")
            bot.send_message = AsyncMock(side_effect=[bad_button, Mock(message_id=11), Mock(message_id=22), Mock(message_id=33)])
            await execute_job(self.factory, bot, self.settings, job)
            calls = bot.send_message.await_args_list
            self.assertEqual([call.args[0] for call in calls], [111111111, 111111111, 222222222, 333333333])
            self.assertIn("reply_markup", calls[0].kwargs)
            self.assertIsNone(calls[1].kwargs.get("reply_markup"))
            self.assertIn("Новая запись на консультацию", calls[1].args[1])
            self.assertIn("приватност", calls[1].args[1].lower())
            for call in calls:
                self.assertIn("Московское время", call.args[1])
                self.assertIn(starts.astimezone(ZoneInfo("Europe/Moscow")).strftime("%H:%M"), call.args[1])
            await execute_job(self.factory, bot, self.settings, job)
            self.assertEqual(bot.send_message.await_count, 4)
            self.assertEqual(len(await self.rows("SELECT id FROM notification_deliveries WHERE job_id=$1 AND status='sent'", job_id)), 3)
            async with self.factory() as session:
                setting = await session.get(AppSetting, "clinic.timezone")
                await session.delete(setting)
                from miniapp.models import NotificationDelivery
                from sqlalchemy import delete
                await session.execute(delete(NotificationDelivery).where(NotificationDelivery.job_id == job_id))
                await session.commit()
            bot.send_message = AsyncMock(return_value=Mock(message_id=44))
            await execute_job(self.factory, bot, self.settings, job)
            for call in bot.send_message.await_args_list:
                self.assertIn("Московское время", call.args[1])
                self.assertIn(starts.astimezone(ZoneInfo("Europe/Moscow")).strftime("%H:%M"), call.args[1])
        finally:
            async with self.factory() as session:
                setting = await session.get(AppSetting, "clinic.timezone")
                if saved is None:
                    if setting:
                        await session.delete(setting)
                elif setting:
                    setting.setting_value = saved
                else:
                    session.add(AppSetting(setting_key="clinic.timezone", setting_value=saved))
                await session.commit()

    async def test_legacy_payment_jobs_do_not_send_or_modify_history(self):
        result, _ = await self.place()
        order_id, attempt_id, refund_id = uuid.UUID(result["id"]), uuid.uuid4(), uuid.uuid4()
        conn = await asyncpg.connect(_dsn(self.database_url))
        try:
            await conn.execute("UPDATE orders SET payment_state='refunded' WHERE id=$1", order_id)
            await conn.execute(
                "INSERT INTO payment_attempts(id,order_id,idempotence_key,status,amount_cents,currency) "
                "VALUES($1,$2,$3,'succeeded',123456,'RUB')", attempt_id, order_id, uuid.uuid4())
            await conn.execute(
                "INSERT INTO refunds(id,order_id,payment_attempt_id,idempotence_key,amount_cents,currency,status) "
                "VALUES($1,$2,$3,$4,123456,'RUB','succeeded')", refund_id, order_id, attempt_id, uuid.uuid4())
        finally:
            await conn.close()
        bot = Mock()
        bot.send_message = AsyncMock()
        for kind in ("payment_reconcile", "refund_reconcile", "payment_confirmation", "admin_payment_review", "admin_refund_review", "admin_late_payment"):
            await execute_job(self.factory, bot, self.settings, {"id": uuid.uuid4(), "job_type": kind, "payload": {}})
        bot.send_message.assert_not_awaited()
        self.assertEqual((await self.rows("SELECT payment_state FROM orders WHERE id=$1", order_id))[0]["payment_state"], "refunded")
        self.assertEqual((await self.rows("SELECT status FROM payment_attempts WHERE id=$1", attempt_id))[0]["status"], "succeeded")
        self.assertEqual((await self.rows("SELECT status FROM refunds WHERE id=$1", refund_id))[0]["status"], "succeeded")
