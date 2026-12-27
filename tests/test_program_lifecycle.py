"""Accompaniment lifecycle against an explicitly isolated PostgreSQL database."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
import uuid
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import asyncpg
from fastapi import HTTPException
from sqlalchemy import delete, select, update

from miniapp.admin import ConsultationStatusPayload, OrderStatusPayload, assign_material, dashboard, update_consultation_status, update_order_status
from miniapp.accompaniment_access import paid_programs
from miniapp.auth import _access_state
from miniapp.cabinet import (CheckInPayload, TaskResultPayload, cabinet_materials, cabinet_progress, cabinet_tasks,
                             create_check_in, download_material, request_program_renewal, update_task_result)
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.jobs import enqueue_job
from miniapp.migrate import _dsn, apply_migrations
from miniapp.models import (AccessGrant, AdminUser, BackgroundJob, BookingReservation, CheckIn, Consultation, NotificationDelivery, Order,
                            PauseInterval, Program, ProgramPeriod, Resource, Service, TaskInstance, TaskTemplate, User)
from miniapp.program_admin import (ExtendProgramPayload, PeriodPaymentPayload, StartProgramPayload,
                                  admin_programs, extend_program, finish_program, pause_program, resume_program,
                                  start_program, update_period_payment)
from miniapp.programs import clinic_zone
from miniapp.worker import claim_job, execute_job, expire_due_programs, finish_job


class ProgramLifecycleIntegrationTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        url = os.getenv("TEST_DATABASE_URL", "").strip()
        name = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1)).path.lstrip("/")
        if os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or not name.startswith("anar_test_"):
            raise unittest.SkipTest("An isolated anar_test_* PostgreSQL database is required")
        cls.url = url

    async def asyncSetUp(self):
        await apply_migrations(self.url)
        self.settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.url,
                                           "ADM_IDS": "111111111,222222222", "CLINIC_TIMEZONE": "UTC",
                                           "MINIAPP_URL": "https://example.org/miniapp/"})
        self.engine = create_engine(self.settings)
        self.factory = create_session_factory(self.engine)
        self.user_ids = []
        self.order_ids = []
        self.program_ids = []
        self.template_ids = []
        self.resource_ids = []
        self.admin_id = None
        async with self.factory() as session:
            admin = AdminUser(username=f"synthetic-{uuid.uuid4()}", password_hash="synthetic", role="owner")
            session.add(admin)
            users = [User(telegram_user_id=uuid.uuid4().int % (2**52) + 1, first_name=f"Synthetic {i}") for i in range(2)]
            session.add_all(users)
            await session.flush()
            self.admin_id = admin.id
            self.user_ids = [u.id for u in users]
            service = await session.scalar(select(Service).where(Service.service_type == "accompaniment").limit(1))
            self.assertIsNotNone(service)
            order = Order(id=uuid.uuid4(), client_id=users[0].id, service_id=service.id, service_version=1,
                          amount_cents=123450, currency="RUB", terms_version="synthetic",
                          idempotency_key=str(uuid.uuid4()), request_fingerprint="a" * 64,
                          service_state="awaiting_start")
            session.add(order)
            await session.flush()
            self.order_ids.append(order.id)
            program = Program(id=uuid.uuid4(), order_id=order.id, client_id=users[0].id,
                              status="awaiting_start", duration_days=30)
            session.add(program)
            session.add(AccessGrant(id=uuid.uuid4(), order_id=order.id, client_id=users[0].id,
                                    grant_type="cabinet", status="active"))
            await session.commit()
            self.program_ids.append(program.id)
        self.program_id = self.program_ids[0]

    async def asyncTearDown(self):
        # Remove only the synthetic rows created by this test, in FK order.
        conn = await asyncpg.connect(_dsn(self.url))
        try:
            await conn.execute("DELETE FROM resource_assignments WHERE resource_id=ANY($1::uuid[])", self.resource_ids)
            await conn.execute("DELETE FROM resources WHERE id=ANY($1::uuid[])", self.resource_ids)
            for pid in self.program_ids:
                jobs = await conn.fetch("""SELECT id FROM background_jobs
                    WHERE payload->>'program_id'=$1 OR payload->>'task_id' IN
                    (SELECT id::text FROM task_instances WHERE program_id=$2)""", str(pid), pid)
                ids = [row["id"] for row in jobs]
                await conn.execute("DELETE FROM notification_deliveries WHERE job_id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM background_jobs WHERE id=ANY($1::uuid[])", ids)
                await conn.execute("DELETE FROM program_renewal_requests WHERE program_id=$1", pid)
                await conn.execute("DELETE FROM check_ins WHERE program_id=$1", pid)
                await conn.execute("DELETE FROM task_events WHERE task_instance_id IN (SELECT id FROM task_instances WHERE program_id=$1)", pid)
                await conn.execute("DELETE FROM task_instances WHERE program_id=$1", pid)
                await conn.execute("DELETE FROM pause_intervals WHERE program_id=$1", pid)
                await conn.execute("DELETE FROM program_periods WHERE program_id=$1", pid)
                await conn.execute("DELETE FROM program_history WHERE program_id=$1", pid)
                await conn.execute("DELETE FROM programs WHERE id=$1", pid)
            jobs = [row["id"] for row in await conn.fetch(
                "SELECT id FROM background_jobs WHERE payload->>'user_id'=ANY($1::text[])",
                list(map(str, self.user_ids)))]
            await conn.execute("DELETE FROM notification_deliveries WHERE job_id=ANY($1::uuid[])", jobs)
            await conn.execute("DELETE FROM background_jobs WHERE id=ANY($1::uuid[])", jobs)
            await conn.execute("DELETE FROM consultation_history WHERE consultation_id IN (SELECT id FROM consultations WHERE order_id=ANY($1::uuid[]))", self.order_ids)
            await conn.execute("DELETE FROM consultations WHERE order_id=ANY($1::uuid[])", self.order_ids)
            await conn.execute("DELETE FROM booking_reservations WHERE order_id=ANY($1::uuid[])", self.order_ids)
            await conn.execute("DELETE FROM access_grants WHERE order_id=ANY($1::uuid[])", self.order_ids)
            await conn.execute("DELETE FROM order_history WHERE order_id=ANY($1::uuid[])", self.order_ids)
            await conn.execute("DELETE FROM orders WHERE id=ANY($1::uuid[])", self.order_ids)
            await conn.execute("DELETE FROM users WHERE id=ANY($1::bigint[])", self.user_ids)
            await conn.execute("DELETE FROM admin_users WHERE id=$1", self.admin_id)
            await conn.execute("DELETE FROM task_templates WHERE id=ANY($1::uuid[])", self.template_ids)
        finally:
            await conn.close()
            await self.engine.dispose()

    async def call_admin(self, fn, *args, **kwargs):
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            return await fn(self.program_id, *args, admin=admin, session=session, **kwargs)

    async def rows(self, sql, *args):
        conn = await asyncpg.connect(_dsn(self.url))
        try:
            return await conn.fetch(sql, *args)
        finally:
            await conn.close()

    async def start(self, days=30, offset=0, paid="unpaid"):
        today = datetime.now(timezone.utc).date()
        return await self.call_admin(start_program, StartProgramPayload(
            starts_on=today + timedelta(days=offset), duration_days=days,
            amount_cents=123450, payment_status=paid))

    async def test_scheduled_activation_and_expiration_are_clinic_day_boundaries(self):
        today = datetime.now(timezone.utc).date()
        result = await self.start(days=2, offset=2)
        self.assertEqual(result["status"], "awaiting_start")
        self.assertEqual(await self.rows("SELECT id FROM access_grants WHERE order_id=$1 AND grant_type='accompaniment'", self.order_ids[0]), [])
        future = datetime.combine(today + timedelta(days=2), datetime.min.time(), timezone.utc) + timedelta(hours=1)
        with patch("miniapp.worker._utcnow", return_value=future):
            await expire_due_programs(self.factory, "UTC")
        self.assertEqual((await self.rows("SELECT status FROM programs WHERE id=$1", self.program_id))[0]["status"], "active")
        self.assertEqual(len(await self.rows("SELECT id FROM access_grants WHERE order_id=$1 AND grant_type='accompaniment' AND status='active'", self.order_ids[0])), 1)
        last_day = future + timedelta(days=1)
        with patch("miniapp.worker._utcnow", return_value=last_day):
            await expire_due_programs(self.factory, "UTC")
        self.assertEqual((await self.rows("SELECT status FROM programs WHERE id=$1", self.program_id))[0]["status"], "active")
        with patch("miniapp.worker._utcnow", return_value=last_day + timedelta(days=1)):
            await expire_due_programs(self.factory, "UTC")
        self.assertEqual((await self.rows("SELECT status FROM programs WHERE id=$1", self.program_id))[0]["status"], "completed")
        events = await self.rows("SELECT payload->>'event' AS event FROM background_jobs WHERE payload->>'program_id'=$1 AND job_type='program_event_admin'", str(self.program_id))
        self.assertEqual(sorted(r["event"] for r in events if r["event"] != "ending"), ["completed", "started"])

    async def test_extend_is_idempotent_and_each_period_has_its_own_payment(self):
        original = await self.start(days=14, paid="paid")
        key = str(uuid.uuid4())
        payload = ExtendProgramPayload(duration_days=9, amount_cents=55550, payment_status="unpaid")
        first = await self.call_admin(extend_program, payload, idempotency_key=key)
        again = await self.call_admin(extend_program, payload, idempotency_key=key)
        self.assertFalse(first["reused"])
        self.assertTrue(again["reused"])
        self.assertEqual(first["period"]["id"], again["period"]["id"])
        self.assertEqual(first["period"]["starts_on"], (datetime.fromisoformat(original["ends_on"]).date() + timedelta(days=1)).isoformat())
        with self.assertRaises(HTTPException) as conflict:
            await self.call_admin(extend_program, ExtendProgramPayload(duration_days=10), idempotency_key=key)
        self.assertEqual(conflict.exception.status_code, 409)
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            await update_period_payment(self.program_id, uuid.UUID(first["period"]["id"]),
                                        PeriodPaymentPayload(payment_status="paid"), admin, session)
            await update_period_payment(self.program_id, uuid.UUID(first["period"]["id"]),
                                        PeriodPaymentPayload(payment_status="unpaid"), admin, session)
        periods = await self.rows("SELECT payment_status,payment_marked_by,payment_marked_at,amount_cents FROM program_periods WHERE program_id=$1 ORDER BY starts_on", self.program_id)
        self.assertEqual([(p["payment_status"], p["amount_cents"]) for p in periods], [("paid", 123450), ("unpaid", 55550)])
        self.assertEqual(periods[1]["payment_marked_by"], self.admin_id)
        self.assertIsNotNone(periods[1]["payment_marked_at"])
        program = (await self.rows("SELECT duration_days,status FROM programs WHERE id=$1", self.program_id))[0]
        self.assertEqual((program["duration_days"], program["status"]), (23, "active"))

    async def test_pause_resume_preserves_dates_and_replaces_reminders(self):
        started = await self.start(days=30)
        await self.call_admin(pause_program)
        await self.call_admin(resume_program)
        row = (await self.rows("SELECT ends_on,status FROM programs WHERE id=$1", self.program_id))[0]
        self.assertEqual((row["ends_on"].isoformat(), row["status"]), (started["ends_on"], "active"))
        pauses = await self.rows("SELECT starts_on,ends_on,counts_as_pause FROM pause_intervals WHERE program_id=$1", self.program_id)
        self.assertEqual(len(pauses), 1)
        self.assertGreaterEqual(pauses[0]["ends_on"], pauses[0]["starts_on"])
        self.assertFalse(pauses[0]["counts_as_pause"])
        jobs = await self.rows("SELECT status FROM background_jobs WHERE payload->>'program_id'=$1 AND payload->>'event'='ending'", str(self.program_id))
        self.assertTrue(any(j["status"] == "canceled" for j in jobs))
        self.assertTrue(any(j["status"] == "pending" for j in jobs))

    async def test_renewal_request_is_owned_deduplicated_and_does_not_extend(self):
        started = await self.start()
        async with self.factory() as session:
            original = await session.get(Order, self.order_ids[0])
            outsider_order = Order(id=uuid.uuid4(), client_id=self.user_ids[1], service_id=original.service_id,
                service_version=1, amount_cents=0, currency="RUB", terms_version="synthetic",
                idempotency_key=str(uuid.uuid4()), request_fingerprint="c" * 64)
            session.add(outsider_order)
            await session.flush()
            self.order_ids.append(outsider_order.id)
            session.add(AccessGrant(id=uuid.uuid4(), order_id=outsider_order.id, client_id=self.user_ids[1],
                                    grant_type="cabinet", status="active"))
            await session.commit()
        async with self.factory() as session:
            outsider = await session.get(User, self.user_ids[1])
            with self.assertRaises(HTTPException) as denied:
                await request_program_renewal(self.program_id, outsider, session)
            self.assertEqual(denied.exception.status_code, 404)
        for reused in (False, True):
            async with self.factory() as session:
                user = await session.get(User, self.user_ids[0])
                result = await request_program_renewal(self.program_id, user, session)
                self.assertEqual(result, {"requested": True, "reused": reused})
        self.assertEqual(len(await self.rows("SELECT id FROM program_renewal_requests WHERE program_id=$1", self.program_id)), 1)
        self.assertEqual(len(await self.rows("SELECT id FROM background_jobs WHERE job_type='admin_program_renewal_request' AND payload->>'program_id'=$1", str(self.program_id))), 1)
        self.assertEqual((await self.rows("SELECT ends_on FROM programs WHERE id=$1", self.program_id))[0]["ends_on"].isoformat(), started["ends_on"])

    async def test_canceled_order_cannot_activate_or_restart(self):
        await self.start(days=14, offset=2)
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            await update_order_status(self.order_ids[0], OrderStatusPayload(status="canceled"), admin, session)
        future = datetime.now(timezone.utc) + timedelta(days=3)
        with patch("miniapp.worker._utcnow", return_value=future):
            await expire_due_programs(self.factory, "UTC")
        self.assertEqual((await self.rows("SELECT status FROM programs WHERE id=$1", self.program_id))[0]["status"], "terminated")
        with self.assertRaises(HTTPException) as conflict:
            await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7), idempotency_key=str(uuid.uuid4()))
        self.assertEqual(conflict.exception.status_code, 409)

    async def test_extension_schedules_only_new_tasks_and_preserves_previous_results(self):
        async with self.factory() as session:
            template = TaskTemplate(id=uuid.uuid4(), title="Synthetic weekly task", due_offset_days=0,
                                    recurrence_days=7, active=True)
            session.add(template)
            await session.commit()
            self.template_ids.append(template.id)
        await self.start(days=14)
        rows = await self.rows("SELECT id FROM task_instances WHERE program_id=$1 AND template_id=$2",
                               self.program_id, self.template_ids[0])
        self.assertEqual(len(rows), 2)
        async with self.factory() as session:
            task = await session.get(TaskInstance, rows[0]["id"])
            task.status = "done"
            await session.commit()
        await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7),
                              idempotency_key=str(uuid.uuid4()))
        rows = await self.rows("SELECT status FROM task_instances WHERE program_id=$1 AND template_id=$2",
                               self.program_id, self.template_ids[0])
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(row["status"] == "done" for row in rows), 1)

    async def test_completed_program_can_restart_without_losing_history(self):
        await self.start(days=14, paid="paid")
        async with self.factory() as session:
            user = await session.get(User, self.user_ids[0])
            await create_check_in(CheckInPayload(week_number=1, completion_status="complete",
                                                 obstacle_type="none"), user, session)
            old_period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == self.program_id))
            task = TaskInstance(id=uuid.uuid4(), program_id=self.program_id, period_id=old_period.id, title="Synthetic task",
                                due_at=datetime.now(timezone.utc), status="done")
            session.add(task)
            await session.commit()
            task_id = task.id
        await self.call_admin(finish_program)
        result = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="unpaid"),
                                       idempotency_key=str(uuid.uuid4()))
        self.assertEqual(result["status"], "active")
        periods = await self.rows("SELECT payment_status FROM program_periods WHERE program_id=$1 ORDER BY created_at", self.program_id)
        self.assertEqual([r["payment_status"] for r in periods], ["paid", "unpaid"])
        self.assertEqual((await self.rows("SELECT status FROM task_instances WHERE id=$1", task_id))[0]["status"], "done")
        self.assertEqual(len(await self.rows("SELECT id FROM programs WHERE order_id=$1", self.order_ids[0])), 1)
        async with self.factory() as session:
            user = await session.get(User, self.user_ids[0])
            self.assertFalse((await _access_state(session, user.id))["accompaniment"])
            with self.assertRaises(HTTPException) as unpaid:
                await create_check_in(CheckInPayload(week_number=1, completion_status="partial",
                                                     obstacle_type="none"), user, session)
            self.assertEqual(unpaid.exception.status_code, 403)
            admin = await session.get(AdminUser, self.admin_id)
            await update_period_payment(self.program_id, uuid.UUID(result["period"]["id"]),
                                        PeriodPaymentPayload(payment_status="paid"), admin, session)
            self.assertTrue((await _access_state(session, user.id))["accompaniment"])
            with self.assertRaises(HTTPException) as old_task:
                await update_task_result(task_id, TaskResultPayload(status="not_done"), user, session)
            self.assertEqual(old_task.exception.status_code, 409)
            await create_check_in(CheckInPayload(week_number=1, completion_status="partial",
                                                 obstacle_type="none"), user, session)
        self.assertEqual(len(await self.rows("SELECT id FROM check_ins WHERE program_id=$1 AND week_number=1", self.program_id)), 2)

    async def test_completed_history_remains_available_but_active_actions_are_denied(self):
        await self.start(days=14, paid="paid")
        async with self.factory() as session:
            user = await session.get(User, self.user_ids[0])
            await create_check_in(CheckInPayload(week_number=1, completion_status="complete",
                                                  obstacle_type="none"), user, session)
            task = TaskInstance(id=uuid.uuid4(), program_id=self.program_id, title="Synthetic task",
                                due_at=datetime.now(timezone.utc) - timedelta(hours=1), status="pending")
            session.add(task)
            await session.commit()
            task_id = task.id
        await self.call_admin(finish_program)
        async with self.factory() as session:
            user = await session.get(User, self.user_ids[0])
            self.assertTrue((await _access_state(session, user.id))["cabinet"])
            self.assertFalse((await _access_state(session, user.id))["accompaniment"])
            with self.assertRaises(HTTPException) as progress:
                await cabinet_progress(user, session)
            self.assertEqual(progress.exception.status_code, 403)
            with self.assertRaises(HTTPException) as checkin:
                await create_check_in(CheckInPayload(week_number=2, completion_status="complete",
                                                     obstacle_type="none"), user, session)
            self.assertEqual(checkin.exception.status_code, 403)
            with self.assertRaises(HTTPException) as task:
                await update_task_result(task_id, TaskResultPayload(status="done"), user, session)
            self.assertEqual(task.exception.status_code, 403)
        self.assertEqual(len(await self.rows("SELECT id FROM check_ins WHERE program_id=$1", self.program_id)), 1)
        self.assertEqual((await self.rows("SELECT status FROM task_instances WHERE id=$1", task_id))[0]["status"], "canceled")

    async def test_untimed_consultations_can_be_canceled_and_order_is_synchronized(self):
        for status in ("awaiting_booking", "time_review"):
            async with self.factory() as session:
                service = await session.scalar(select(Service).where(Service.service_type == "consultation").limit(1))
                order = Order(id=uuid.uuid4(), client_id=self.user_ids[0], service_id=service.id, service_version=1,
                              amount_cents=10000, currency="RUB", terms_version="synthetic",
                              idempotency_key=str(uuid.uuid4()), request_fingerprint="b" * 64,
                              service_state="awaiting_booking")
                session.add(order)
                await session.flush()
                self.order_ids.append(order.id)
                consultation = Consultation(id=uuid.uuid4(), order_id=order.id, client_id=self.user_ids[0], status=status)
                session.add(consultation)
                await session.commit()
                cid, oid = consultation.id, order.id
            async with self.factory() as session:
                admin = await session.get(AdminUser, self.admin_id)
                result = await update_consultation_status(cid, ConsultationStatusPayload(status="canceled"), admin, session)
                self.assertEqual(result["status"], "canceled")
            row = (await self.rows("SELECT c.status,o.service_state,o.request_status FROM consultations c JOIN orders o ON o.id=c.order_id WHERE c.id=$1", cid))[0]
            self.assertEqual((row["status"], row["service_state"], row["request_status"]), ("canceled", "canceled", "canceled"))

    async def test_lifecycle_notifications_are_deduplicated_for_each_recipient(self):
        await self.start(days=14, paid="paid")
        await self.call_admin(finish_program)
        rows = await self.rows("""SELECT id,job_type,payload FROM background_jobs
            WHERE payload->>'program_id'=$1 AND payload->>'event' IN ('started','completed')
            ORDER BY job_type,payload->>'event'""", str(self.program_id))
        self.assertEqual(len(rows), 4)
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=42))
        for row in rows:
            job = {"id": row["id"], "job_type": row["job_type"], "payload": json.loads(row["payload"])}
            await execute_job(self.factory, bot, self.settings, job)
            await execute_job(self.factory, bot, self.settings, job)
        recipients = [call.args[0] for call in bot.send_message.await_args_list]
        client_telegram_id = (await self.rows("SELECT telegram_user_id FROM users WHERE id=$1", self.user_ids[0]))[0]["telegram_user_id"]
        self.assertEqual(recipients.count(111111111), 2)
        self.assertEqual(recipients.count(222222222), 2)
        self.assertEqual(recipients.count(client_telegram_id), 2)

    async def test_list_distinguishes_current_and_upcoming_unpaid_periods(self):
        await self.start(days=14, paid="paid")
        extension = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7,
            amount_cents=70000, payment_status="unpaid"), idempotency_key=str(uuid.uuid4()))
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            result = await admin_programs(client_id=self.user_ids[0], status="active", q="",
                payment_status="unpaid", ending_soon=False, admin=admin, session=session)
        row = result["programs"][0]
        self.assertEqual(row["id"], str(self.program_id))
        self.assertEqual(row["payment_status"], "paid")
        self.assertEqual(row["amount_cents"], 123450)
        service = (await self.rows("""SELECT v.price_cents,v.duration_days FROM service_versions v
            JOIN services s ON s.id=v.service_id AND s.current_version=v.version
            JOIN orders o ON o.service_id=s.id WHERE o.id=$1""", self.order_ids[0]))[0]
        self.assertEqual(row["service_price_cents"], service["price_cents"])
        self.assertEqual(row["service_duration_days"], service["duration_days"])
        self.assertGreater(row["service_duration_days"], 0)
        self.assertEqual(row["upcoming_unpaid_periods"], 1)
        await self.call_admin(finish_program)
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            archived = await admin_programs(client_id=self.user_ids[0], status="archived", q="",
                payment_status=None, ending_soon=False, admin=admin, session=session)
            unpaid = await admin_programs(client_id=self.user_ids[0], status="archived", q="",
                payment_status="unpaid", ending_soon=False, admin=admin, session=session)
        self.assertEqual(len(archived["programs"]), 1)
        self.assertEqual(unpaid["programs"], [])
        self.assertEqual(archived["counts"]["unpaid"], result["counts"]["unpaid"] - 1)

    async def test_payment_mark_timestamps_and_history(self):
        await self.start(paid="unpaid")
        period = (await self.rows("SELECT id FROM program_periods WHERE program_id=$1", self.program_id))[0]["id"]
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            paid = await update_period_payment(self.program_id, period, PeriodPaymentPayload(payment_status="paid"), admin, session)
            self.assertIsNotNone(paid["paid_at"])
            unpaid = await update_period_payment(self.program_id, period, PeriodPaymentPayload(payment_status="unpaid"), admin, session)
            self.assertIsNone(unpaid["paid_at"])
            self.assertIsNotNone(unpaid["status_changed_at"])
        self.assertIsNotNone(paid["paid_at"])
        self.assertGreaterEqual(unpaid["status_changed_at"], paid["paid_at"])
        self.assertEqual((await self.rows("SELECT payment_marked_by FROM program_periods WHERE id=$1", period))[0]["payment_marked_by"], self.admin_id)

    async def test_paid_access_tracks_current_period_and_admin_mark(self):
        await self.start(days=2, paid="unpaid")
        extension = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=2, payment_status="paid"),
                                          idempotency_key=str(uuid.uuid4()))
        periods = await self.rows("SELECT id FROM program_periods WHERE program_id=$1 ORDER BY starts_on", self.program_id)
        base = datetime.now(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)
        async with self.factory() as session:
            grant = await session.scalar(select(AccessGrant).where(AccessGrant.order_id == self.order_ids[0],
                                                                  AccessGrant.grant_type == "accompaniment"))
            grant.starts_at = base - timedelta(days=1)
            await session.commit()
            user = await session.get(User, self.user_ids[0])
            admin = await session.get(AdminUser, self.admin_id)
            self.assertFalse(await paid_programs(session, user.id, clinic_timezone="UTC", now=base))
            self.assertFalse((await _access_state(session, user.id))["accompaniment"])
            await update_period_payment(self.program_id, periods[0]["id"], PeriodPaymentPayload(payment_status="paid"), admin, session)
            self.assertTrue(await paid_programs(session, user.id, clinic_timezone="UTC", now=base))
            self.assertFalse(await paid_programs(session, self.user_ids[1], clinic_timezone="UTC", now=base))
            await update_period_payment(self.program_id, periods[0]["id"], PeriodPaymentPayload(payment_status="unpaid"), admin, session)
            self.assertFalse(await paid_programs(session, user.id, clinic_timezone="UTC", now=base))
            self.assertTrue(await paid_programs(session, user.id, clinic_timezone="UTC", now=base + timedelta(days=2)))
            self.assertFalse(await paid_programs(session, user.id, clinic_timezone="UTC", now=base + timedelta(days=4)))
            await update_period_payment(self.program_id, uuid.UUID(extension["period"]["id"]),
                                        PeriodPaymentPayload(payment_status="unpaid"), admin, session)
            self.assertFalse(await paid_programs(session, user.id, clinic_timezone="UTC", now=base + timedelta(days=2)))

    async def test_paid_access_requires_active_order_grant_and_manual_mark(self):
        await self.start(days=14, paid="paid")
        async with self.factory() as session:
            program = await session.get(Program, self.program_id)
            period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program.id))
            grant = await session.scalar(select(AccessGrant).where(AccessGrant.order_id == self.order_ids[0],
                                                                  AccessGrant.grant_type == "accompaniment"))
            admin = await session.get(AdminUser, self.admin_id)
            self.assertTrue(await paid_programs(session, self.user_ids[0]))
            period.payment_source, period.payment_marked_by = "legacy", None
            await session.commit()
            self.assertFalse(await paid_programs(session, self.user_ids[0]))
            await update_period_payment(program.id, period.id, PeriodPaymentPayload(payment_status="paid"), admin, session)
            self.assertTrue(await paid_programs(session, self.user_ids[0]))
            grant.status = "revoked"
            await session.commit()
            self.assertFalse(await paid_programs(session, self.user_ids[0]))
            grant.status = "active"
            program.status = "paused"
            await session.commit()
            self.assertFalse(await paid_programs(session, self.user_ids[0]))

    async def test_material_download_and_tasks_use_specific_paid_order(self):
        await self.start(days=14, paid="paid")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "synthetic.pdf").write_bytes(b"%PDF-1.4\n")
            request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(
                settings=SimpleNamespace(private_materials_dir=root))))
            async with self.factory() as session:
                service = await session.scalar(select(Service).where(Service.service_type == "consultation").limit(1))
                consultation_order = Order(id=uuid.uuid4(), client_id=self.user_ids[0], service_id=service.id,
                    service_version=service.current_version, amount_cents=100, currency="RUB", terms_version="synthetic",
                    idempotency_key=str(uuid.uuid4()), request_fingerprint="c" * 64)
                session.add(consultation_order)
                await session.flush()
                self.order_ids.append(consultation_order.id)
                starts = datetime.now(timezone.utc) + timedelta(days=1)
                reservation = BookingReservation(id=uuid.uuid4(), order_id=consultation_order.id,
                    client_id=self.user_ids[0], starts_at=starts, ends_at=starts + timedelta(hours=1), status="booked")
                session.add(reservation)
                await session.flush()
                session.add(Consultation(order_id=consultation_order.id, client_id=self.user_ids[0],
                                         reservation_id=reservation.id, status="scheduled"))
                session.add(AccessGrant(id=uuid.uuid4(), order_id=consultation_order.id, client_id=self.user_ids[0],
                                        grant_type="consultation", status="active"))
                for order_id in (self.order_ids[0], consultation_order.id):
                    resource_id = uuid.uuid4()
                    self.resource_ids.append(resource_id)
                    session.add(Resource(id=resource_id, title="Synthetic", resource_type="pdf", published=True,
                                         private_storage_key="synthetic.pdf"))
                    await session.flush()
                await session.commit()
                user = await session.get(User, self.user_ids[0])
                admin = await session.get(AdminUser, self.admin_id)
                for resource_id, order_id in zip(self.resource_ids, (self.order_ids[0], consultation_order.id)):
                    with self.assertRaises(HTTPException) as missing_order:
                        await assign_material(resource_id, self.user_ids[0], None, admin, session)
                    self.assertEqual(missing_order.exception.status_code, 400)
                    with self.assertRaises(HTTPException) as wrong_owner:
                        await assign_material(resource_id, self.user_ids[1], order_id, admin, session)
                    self.assertEqual(wrong_owner.exception.status_code, 404)
                    first = await assign_material(resource_id, self.user_ids[0], order_id, admin, session)
                    repeated = await assign_material(resource_id, self.user_ids[0], order_id, admin, session)
                    self.assertEqual(first["id"], repeated["id"])
                    self.assertTrue(repeated["reused"])
                period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == self.program_id))
                self.assertEqual(len((await cabinet_materials(user, session))["materials"]), 2)
                await download_material(self.resource_ids[0], request, user, session)
                await update_period_payment(self.program_id, period.id, PeriodPaymentPayload(payment_status="unpaid"), admin, session)
                self.assertEqual({m["id"] for m in (await cabinet_materials(user, session))["materials"]}, {str(self.resource_ids[1])})
                with self.assertRaises(HTTPException) as denied:
                    await download_material(self.resource_ids[0], request, user, session)
                self.assertEqual(denied.exception.status_code, 403)
                await download_material(self.resource_ids[1], request, user, session)
                with self.assertRaises(HTTPException) as tasks:
                    await cabinet_tasks(user, session)
                self.assertEqual(tasks.exception.status_code, 403)

    async def test_renewal_reminders_reach_client_and_admins_without_paid_period(self):
        result = await self.start(days=14, paid="unpaid")
        end = datetime.fromisoformat(result["ends_on"]).date()
        rows = await self.rows("""SELECT id,job_type,payload FROM background_jobs
            WHERE payload->>'program_id'=$1 AND payload->>'event'='ending'""", str(self.program_id))
        self.assertEqual(len(rows), 4)
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=44))
        for days in (2, 1):
            jobs = [dict(row) for row in rows if json.loads(row["payload"])["days_before"] == days]
            self.assertEqual({job["job_type"] for job in jobs}, {"program_event_client", "program_event_admin"})
            with patch("miniapp.worker._utcnow", return_value=datetime.combine(
                    end - timedelta(days=days), time(10), timezone.utc)):
                for job in jobs:
                    job["payload"] = json.loads(job["payload"])
                    await execute_job(self.factory, bot, self.settings, job)
                    await execute_job(self.factory, bot, self.settings, job)
        recipients = [call.args[0] for call in bot.send_message.await_args_list]
        client_id = (await self.rows("SELECT telegram_user_id FROM users WHERE id=$1", self.user_ids[0]))[0]["telegram_user_id"]
        self.assertEqual(recipients.count(111111111), 2)
        self.assertEqual(recipients.count(222222222), 2)
        self.assertEqual(recipients.count(client_id), 2)
        self.assertEqual(len(recipients), 6)
        client_calls = [call for call in bot.send_message.await_args_list if call.args[0] == client_id]
        for call in client_calls:
            buttons = call.kwargs["reply_markup"].inline_keyboard
            self.assertEqual(buttons[0][0].text, "Продлить сопровождение")
        for call in (c for c in bot.send_message.await_args_list if c.args[0] in (111111111, 222222222)):
            labels = [button.text for row in call.kwargs["reply_markup"].inline_keyboard for button in row]
            self.assertEqual(labels, ["Открыть диалог", "Открыть карточку клиента"])

    async def test_unpaid_extension_only_notifies_after_manual_confirmation(self):
        await self.start(days=14, paid="paid")
        extension = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="unpaid"),
                                          idempotency_key=str(uuid.uuid4()))
        period_id = uuid.UUID(extension["period"]["id"])

        async def events():
            return await self.rows("""SELECT id,job_type,payload FROM background_jobs
                WHERE payload->>'program_id'=$1 AND payload->>'period_id'=$2 AND payload->>'event'='extended'""",
                str(self.program_id), str(period_id))

        self.assertEqual(await events(), [])
        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="paid"))
        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="paid"))
        rows = await events()
        self.assertEqual(sum(row["job_type"] == "program_event_client" for row in rows), 1)
        client_event = next(row for row in rows if row["job_type"] == "program_event_client")
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=73))
        job = {"id": client_event["id"], "job_type": client_event["job_type"], "payload": json.loads(client_event["payload"])}
        await execute_job(self.factory, bot, self.settings, job)
        await execute_job(self.factory, bot, self.settings, job)
        bot.send_message.assert_awaited_once()
        self.assertIn("продлено", bot.send_message.await_args.args[1])

        # Reverting and re-saving a period must not produce a second success event.
        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="unpaid"))
        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="paid"))
        rows = await events()
        self.assertEqual(sum(row["job_type"] == "program_event_client" for row in rows), 1)

    async def test_paid_extension_created_by_admin_notifies_once(self):
        await self.start(days=14, paid="paid")
        extension = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="paid"),
                                          idempotency_key=str(uuid.uuid4()))
        period_id = uuid.UUID(extension["period"]["id"])
        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="paid"))
        rows = await self.rows("""SELECT id,job_type FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'period_id'=$2 AND payload->>'event'='extended'""", str(self.program_id), str(period_id))
        self.assertEqual(sum(row["job_type"] == "program_event_client" for row in rows), 1)

    async def test_revoked_before_delivery_can_be_confirmed_again(self):
        await self.start(days=14, paid="paid")
        extension = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="unpaid"),
                                          idempotency_key=str(uuid.uuid4()))
        period_id = uuid.UUID(extension["period"]["id"])
        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="paid"))
        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="unpaid"))
        rows = await self.rows("""SELECT id FROM background_jobs WHERE payload->>'period_id'=$1
            AND payload->>'event'='extended' AND job_type='program_event_client'""", str(period_id))
        self.assertEqual(len(rows), 1)
        job_id = rows[0]["id"]
        async def prioritize_test_job():
            # The worker claims globally; only adjust this test's own job.
            async with self.factory() as session:
                await session.execute(update(BackgroundJob).where(BackgroundJob.id == job_id)
                                      .values(run_at=datetime(1970, 1, 1, tzinfo=timezone.utc)))
                await session.commit()

        await prioritize_test_job()
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=74))
        claimed = await claim_job(self.factory)
        self.assertEqual(claimed["id"], job_id)
        await execute_job(self.factory, bot, self.settings, claimed)
        bot.send_message.assert_not_awaited()
        self.assertTrue(await finish_job(self.factory, job_id, claimed["lock_token"]))

        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="paid"))
        await prioritize_test_job()
        claimed = await claim_job(self.factory)
        self.assertEqual(claimed["id"], job_id)
        await execute_job(self.factory, bot, self.settings, claimed)
        await execute_job(self.factory, bot, self.settings, claimed)
        bot.send_message.assert_awaited_once()
        self.assertTrue(await finish_job(self.factory, job_id, claimed["lock_token"]))
        await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="paid"))
        state = (await self.rows("SELECT status FROM background_jobs WHERE id=$1", job_id))[0]["status"]
        self.assertEqual(state, "done")

    async def test_unpaid_current_period_is_not_active_and_late_payment_restores_access(self):
        initial = await self.start(days=14, paid="paid")
        extension = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="unpaid"),
                                          idempotency_key=str(uuid.uuid4()))
        period_id = uuid.UUID(extension["period"]["id"])
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)))
        async with self.factory() as session:
            zone = await clinic_zone(session, self.settings.clinic_timezone)
        boundary = datetime.combine(datetime.fromisoformat(initial["ends_on"]).date() + timedelta(days=1),
                                    time.min, zone).astimezone(timezone.utc)

        async def listing(at, status=None):
            async with self.factory() as session:
                admin = await session.get(AdminUser, self.admin_id)
                with patch("miniapp.program_admin.now_utc", return_value=at):
                    return await admin_programs(client_id=self.user_ids[0], status=status, q="", payment_status=None,
                                               ending_soon=False, request=request, admin=admin, session=session)

        before = await listing(boundary - timedelta(seconds=1))
        self.assertEqual(before["programs"][0]["payment_status"], "paid")
        self.assertEqual(before["programs"][0]["effective_status"], "active")
        after = await listing(boundary + timedelta(hours=1))
        self.assertEqual(after["programs"][0]["payment_status"], "unpaid")
        self.assertEqual(after["programs"][0]["effective_status"], "awaiting_payment")
        self.assertEqual(after["programs"][0]["status"], "awaiting_payment")
        self.assertEqual(after["programs"][0]["lifecycle_status"], "active")
        self.assertEqual(after["counts"]["active"], before["counts"]["active"] - 1)
        self.assertEqual((await listing(boundary + timedelta(hours=1), "active"))["programs"], [])
        async with self.factory() as session:
            self.assertTrue(await paid_programs(session, self.user_ids[0], clinic_timezone=self.settings.clinic_timezone,
                                                now=boundary - timedelta(seconds=1)))
            self.assertFalse(await paid_programs(session, self.user_ids[0], clinic_timezone=self.settings.clinic_timezone,
                                                 now=boundary + timedelta(hours=1)))

        with patch("miniapp.program_admin.now_utc", return_value=boundary + timedelta(hours=1)):
            await self.call_admin(update_period_payment, period_id, PeriodPaymentPayload(payment_status="paid"), request=request)
        restored = await listing(boundary + timedelta(hours=1))
        self.assertEqual(restored["programs"][0]["effective_status"], "active")
        self.assertEqual(restored["counts"]["active"], before["counts"]["active"])
        async with self.factory() as session:
            self.assertTrue(await paid_programs(session, self.user_ids[0], clinic_timezone=self.settings.clinic_timezone,
                                                now=boundary + timedelta(hours=1)))
        reminders = await self.rows("""SELECT payload FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='ending' AND status='pending'""", str(self.program_id))
        self.assertTrue(reminders)
        self.assertTrue(all(json.loads(row["payload"])["period_id"] == str(period_id) for row in reminders))

    async def test_paid_end_is_contiguous_for_card_filters_and_dashboard(self):
        initial = await self.start(days=14, paid="paid")
        gap = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="unpaid"),
                                    idempotency_key=str(uuid.uuid4()))
        future = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=14, payment_status="paid"),
                                       idempotency_key=str(uuid.uuid4()))
        initial_end = datetime.fromisoformat(initial["ends_on"]).date()
        future_end = datetime.fromisoformat(future["period"]["ends_on"]).date()
        async with self.factory() as session:
            zone = await clinic_zone(session, self.settings.clinic_timezone)
        at = datetime.combine(initial_end - timedelta(days=2), time(12), zone).astimezone(timezone.utc)
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)))

        async def views():
            async with self.factory() as session:
                admin = await session.get(AdminUser, self.admin_id)
                with patch("miniapp.program_admin.now_utc", return_value=at), patch("miniapp.admin._utcnow", return_value=at):
                    listing = await admin_programs(client_id=self.user_ids[0], status=None, q="", payment_status=None,
                                                  ending_soon=False, request=request, admin=admin, session=session)
                    soon = await admin_programs(client_id=self.user_ids[0], status=None, q="", payment_status=None,
                                               ending_soon=True, request=request, admin=admin, session=session)
                    overview = await dashboard(request=request, admin=admin, session=session)
                return listing["programs"][0], soon, overview

        card, soon, overview = await views()
        self.assertEqual(card["paid_ends_on"], initial_end.isoformat())
        self.assertEqual(card["remaining_days"], 3)
        self.assertEqual(len(soon["programs"]), 1)
        self.assertGreaterEqual(overview["programs_ending_7_days"], 1)
        await self.call_admin(update_period_payment, uuid.UUID(gap["period"]["id"]), PeriodPaymentPayload(payment_status="paid"))
        extended, soon_after, overview_after = await views()
        self.assertEqual(extended["paid_ends_on"], future_end.isoformat())
        self.assertEqual(extended["remaining_days"], (future_end - at.astimezone(zone).date()).days + 1)
        self.assertEqual(soon_after["programs"], [])
        self.assertEqual(overview_after["programs_ending_7_days"], overview["programs_ending_7_days"] - 1)

    async def test_extension_and_pause_replace_pending_renewal_reminders(self):
        await self.start(days=14, paid="paid")
        initial = await self.rows("""SELECT id,run_at FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='ending' AND status='pending'""", str(self.program_id))
        self.assertEqual(len(initial), 4)
        extension = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="paid"),
                                          idempotency_key=str(uuid.uuid4()))
        new_end = datetime.fromisoformat(extension["period"]["ends_on"]).date()
        jobs = await self.rows("""SELECT id,status,run_at,payload FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='ending'""", str(self.program_id))
        self.assertTrue(all(next(row for row in jobs if row["id"] == old["id"])["status"] == "canceled" for old in initial))
        pending = [row for row in jobs if row["status"] == "pending"]
        self.assertEqual(len(pending), 4)
        for row in pending:
            days = json.loads(row["payload"])["days_before"]
            self.assertIn(days, (2, 1))
            self.assertEqual(row["run_at"].date(), new_end - timedelta(days=days))
        await self.call_admin(pause_program)
        self.assertEqual(await self.rows("""SELECT id FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='ending' AND status='pending'""", str(self.program_id)), [])
        await self.call_admin(resume_program)
        await self.call_admin(finish_program)
        self.assertEqual(await self.rows("""SELECT id FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='ending' AND status='pending'""", str(self.program_id)), [])

    async def test_completion_is_sent_only_after_last_clinic_day(self):
        result = await self.start(days=14, paid="paid")
        end = datetime.fromisoformat(result["ends_on"]).date()
        last_day = datetime.combine(end, time(23, 59), ZoneInfo("Europe/Moscow")).astimezone(timezone.utc)
        with patch("miniapp.worker._utcnow", return_value=last_day):
            await expire_due_programs(self.factory, "UTC")
        self.assertEqual((await self.rows("SELECT status FROM programs WHERE id=$1", self.program_id))[0]["status"], "active")
        self.assertEqual(await self.rows("""SELECT id FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='completed'""", str(self.program_id)), [])
        with patch("miniapp.worker._utcnow", return_value=last_day + timedelta(minutes=1)):
            await expire_due_programs(self.factory, "UTC")
            await expire_due_programs(self.factory, "UTC")
        jobs = await self.rows("""SELECT id,job_type,payload FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='completed'""", str(self.program_id))
        self.assertEqual(sorted(row["job_type"] for row in jobs), ["program_event_admin", "program_event_client"])
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=55))
        for row in jobs:
            job = {"id": row["id"], "job_type": row["job_type"], "payload": json.loads(row["payload"])}
            await execute_job(self.factory, bot, self.settings, job)
            await execute_job(self.factory, bot, self.settings, job)
        self.assertEqual(bot.send_message.await_count, 3)
        client_id = (await self.rows("SELECT telegram_user_id FROM users WHERE id=$1", self.user_ids[0]))[0]["telegram_user_id"]
        client_call = next(call for call in bot.send_message.await_args_list if call.args[0] == client_id)
        self.assertIn("Спасибо за доверие", client_call.args[1])
        self.assertEqual(client_call.kwargs["reply_markup"].inline_keyboard[0][0].text, "Продлить сопровождение")

    async def test_unpaid_extension_keeps_previous_boundary_until_confirmed(self):
        initial = await self.start(days=14, paid="paid")
        old_end = datetime.fromisoformat(initial["ends_on"]).date()
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)))
        extension = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="unpaid"),
                                          idempotency_key=str(uuid.uuid4()), request=request)
        async with self.factory() as session:
            zone = await clinic_zone(session, "UTC")
        jobs = await self.rows("""SELECT id,job_type,payload,run_at FROM background_jobs
            WHERE payload->>'program_id'=$1 AND payload->>'scheduled_completion'='true' AND status='pending'""",
                               str(self.program_id))
        self.assertEqual(len(jobs), 2)
        boundary = datetime.combine(old_end + timedelta(days=1), time.min, zone).astimezone(timezone.utc)
        self.assertTrue(all(row["run_at"] == boundary for row in jobs))
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=88))
        with patch("miniapp.worker._utcnow", return_value=boundary - timedelta(seconds=1)):
            for row in jobs:
                await execute_job(self.factory, bot, self.settings,
                    {"id": row["id"], "job_type": row["job_type"], "payload": json.loads(row["payload"])})
        bot.send_message.assert_not_awaited()
        await self.call_admin(update_period_payment, uuid.UUID(extension["period"]["id"]),
                              PeriodPaymentPayload(payment_status="paid"), request=request)
        with patch("miniapp.worker._utcnow", return_value=boundary):
            for row in jobs:
                await execute_job(self.factory, bot, self.settings,
                    {"id": row["id"], "job_type": row["job_type"], "payload": json.loads(row["payload"])})
        bot.send_message.assert_not_awaited()
        pending = await self.rows("""SELECT payload FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='ending' AND status='pending'""", str(self.program_id))
        self.assertEqual(len(pending), 4)
        self.assertTrue(all(json.loads(row["payload"])["period_id"] == extension["period"]["id"] for row in pending))

    async def test_unpaid_extension_completion_at_clinic_midnight_is_deduplicated(self):
        initial = await self.start(days=14, paid="paid")
        old_end = datetime.fromisoformat(initial["ends_on"]).date()
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=self.settings)))
        await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, payment_status="unpaid"),
                              idempotency_key=str(uuid.uuid4()), request=request)
        async with self.factory() as session:
            zone = await clinic_zone(session, "UTC")
        boundary = datetime.combine(old_end + timedelta(days=1), time.min, zone).astimezone(timezone.utc)
        jobs = await self.rows("""SELECT id,job_type,payload FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'scheduled_completion'='true' AND status='pending'""", str(self.program_id))
        self.assertEqual(len(jobs), 2)
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=89))
        with patch("miniapp.worker._utcnow", return_value=boundary):
            for row in jobs:
                job = {"id": row["id"], "job_type": row["job_type"], "payload": json.loads(row["payload"])}
                await execute_job(self.factory, bot, self.settings, job)
                await execute_job(self.factory, bot, self.settings, job)
        self.assertEqual(bot.send_message.await_count, 3)

    async def test_notification_upgrade_is_idempotent(self):
        await self.start(days=30, paid="paid")
        async with self.factory() as session:
            job_id = await enqueue_job(session, job_type="program_notification_upgrade",
                payload={"program_id": str(self.program_id)}, run_at=datetime.now(timezone.utc),
                idempotency_key=f"synthetic-upgrade:{self.program_id}")
            await session.commit()
        bot = Mock()
        bot.send_message = AsyncMock()
        job = {"id": job_id, "job_type": "program_notification_upgrade", "payload": {"program_id": str(self.program_id)}}
        await execute_job(self.factory, bot, self.settings, job)
        before = (await self.rows("SELECT schedule_revision FROM programs WHERE id=$1", self.program_id))[0][0]
        await execute_job(self.factory, bot, self.settings, job)
        after = (await self.rows("SELECT schedule_revision FROM programs WHERE id=$1", self.program_id))[0][0]
        self.assertEqual(before, after)
        pending = await self.rows("""SELECT id FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='ending' AND status='pending'""", str(self.program_id))
        self.assertEqual(len(pending), 4)
        bot.send_message.assert_not_awaited()

    async def test_paid_reminders_stop_immediately_when_payment_is_removed(self):
        await self.start(days=14, paid="paid")
        async with self.factory() as session:
            task = TaskInstance(id=uuid.uuid4(), program_id=self.program_id, title="Synthetic reminder",
                                due_at=datetime.now(timezone.utc) + timedelta(hours=2), status="pending")
            session.add(task)
            await session.flush()
            jobs = []
            for kind, payload in (("task_reminder", {"task_id": str(task.id)}),
                                  ("program_weekly_reminder", {"program_id": str(self.program_id)})):
                job_id = await enqueue_job(session, job_type=kind, payload=payload,
                    run_at=datetime.now(timezone.utc), idempotency_key=f"synthetic:{uuid.uuid4()}")
                jobs.append({"id": job_id, "job_type": kind, "payload": payload})
            await session.commit()
            admin = await session.get(AdminUser, self.admin_id)
            period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == self.program_id))
            bot = Mock()
            bot.send_message = AsyncMock(return_value=Mock(message_id=44))
            for job in jobs:
                await execute_job(self.factory, bot, self.settings, {**job, "payload": dict(job["payload"])})
            self.assertEqual(bot.send_message.await_count, 2)
            await update_period_payment(self.program_id, period.id, PeriodPaymentPayload(payment_status="unpaid"), admin, session)
            bot.send_message.reset_mock()
            for job in jobs:
                await execute_job(self.factory, bot, self.settings, {**job, "payload": dict(job["payload"])})
            bot.send_message.assert_not_awaited()
    async def test_extension_defaults_use_current_tariff_and_manual_override(self):
        await self.start(days=14)
        tariff = (await self.rows("""SELECT v.price_cents,v.duration_days FROM service_versions v
            JOIN services s ON s.id=v.service_id AND s.current_version=v.version
            JOIN orders o ON o.service_id=s.id WHERE o.id=$1""", self.order_ids[0]))[0]
        first = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7), idempotency_key=str(uuid.uuid4()))
        second = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7), idempotency_key=str(uuid.uuid4()))
        manual = await self.call_admin(extend_program, ExtendProgramPayload(duration_days=7, amount_cents=123),
                                       idempotency_key=str(uuid.uuid4()))
        expected = (tariff["price_cents"] * 7 + tariff["duration_days"] // 2) // tariff["duration_days"]
        self.assertEqual(first["period"]["amount_cents"], expected)
        self.assertEqual(second["period"]["amount_cents"], expected)
        self.assertEqual(manual["period"]["amount_cents"], 123)

    async def test_legacy_bootstrap_migration_is_idempotent(self):
        await self.start(days=30)
        conn = await asyncpg.connect(_dsn(self.url))
        transaction = conn.transaction()
        await transaction.start()
        try:
            await conn.execute("UPDATE programs SET schedule_revision=0 WHERE id=$1", self.program_id)
            await conn.execute("UPDATE program_periods SET payment_source='legacy' WHERE program_id=$1", self.program_id)
            sql = (Path(__file__).resolve().parents[1] / "miniapp/migrations/008_program_payment_reminders.sql").read_text(encoding="utf-8")
            bootstrap = sql[sql.index("INSERT INTO background_jobs"):]
            await conn.execute(bootstrap)
            await conn.execute(bootstrap)
            jobs = await conn.fetch("SELECT payload,idempotency_key FROM background_jobs WHERE job_type='program_legacy_reminders' AND payload->>'program_id'=$1", str(self.program_id))
            self.assertEqual(len(jobs), 1)
            self.assertEqual(jobs[0]["idempotency_key"], f"program-legacy-reminders:v1:{self.program_id}")
        finally:
            await transaction.rollback()
            await conn.close()

    async def test_early_finish_notification_uses_actual_end_date(self):
        await self.start(days=30)
        await self.call_admin(finish_program)
        actual = datetime.now(timezone.utc).date()
        jobs = await self.rows("""SELECT id,job_type,payload FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='completed' AND job_type='program_event_client'""", str(self.program_id))
        self.assertEqual(len(jobs), 1)
        payload = json.loads(jobs[0]["payload"])
        self.assertEqual(payload["actual_ends_on"], actual.isoformat())
        bot = Mock()
        bot.send_message = AsyncMock(return_value=Mock(message_id=55))
        await execute_job(self.factory, bot, self.settings, {"id": jobs[0]["id"], "job_type": jobs[0]["job_type"], "payload": payload})
        bot.send_message.assert_awaited_once()
        self.assertIn("Спасибо за доверие", bot.send_message.await_args.args[1])
        self.assertEqual(bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard[0][0].text, "Продлить сопровождение")
        admin_jobs = await self.rows("""SELECT id,job_type,payload FROM background_jobs WHERE payload->>'program_id'=$1
            AND payload->>'event'='completed' AND job_type='program_event_admin'""", str(self.program_id))
        self.assertEqual(len(admin_jobs), 1)
        row = admin_jobs[0]
        await execute_job(self.factory, bot, self.settings,
                          {"id": row["id"], "job_type": row["job_type"], "payload": json.loads(row["payload"])})
        self.assertEqual(bot.send_message.await_count, 3)
        for call in bot.send_message.await_args_list[1:]:
            self.assertIn(actual.strftime("%d.%m.%Y"), call.args[1])

    async def test_legacy_restore_preserves_recipient_deduplication(self):
        from miniapp.worker import restore_legacy_reminders

        await self.start(days=30)
        async with self.factory() as session:
            program = await session.get(Program, self.program_id)
            program.schedule_revision = 0
            period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program.id))
            period.payment_source = "legacy"
            period.starts_on, period.ends_on = program.starts_on, program.ends_on
            await session.execute(delete(BackgroundJob).where(BackgroundJob.payload["program_id"].astext == str(program.id)))
            legacy_id = await enqueue_job(session, job_type="program_ending_reminder",
                payload={"program_id": str(program.id), "days_before": 1},
                run_at=datetime.combine(program.ends_on - timedelta(days=1), time(10), ZoneInfo("Europe/Moscow")),
                idempotency_key=f"synthetic-legacy:{program.id}")
            session.add(NotificationDelivery(id=uuid.uuid4(), job_id=legacy_id, client_id=self.user_ids[0],
                                            channel="telegram", status="sent"))
            await session.commit()
        await restore_legacy_reminders(self.factory, self.program_id, "UTC")
        await restore_legacy_reminders(self.factory, self.program_id, "UTC")
        jobs = await self.rows("""SELECT job_type,payload->>'days_before' AS days FROM background_jobs
            WHERE payload->>'program_id'=$1 AND payload->>'event'='ending' AND status='pending'""", str(self.program_id))
        self.assertEqual(sum(r["job_type"] == "program_event_admin" and r["days"] == "1" for r in jobs), 1)
        self.assertEqual(sum(r["job_type"] == "program_event_client" and r["days"] == "1" for r in jobs), 0)

    async def test_moscow_upgrade_preserves_deliveries_across_utc_midnight(self):
        from miniapp.worker import _prior_ending_deliveries, upgrade_program_notifications

        await self.start(days=30, paid="paid")
        async with self.factory() as session:
            program = await session.get(Program, self.program_id)
            end, revision = program.ends_on, program.schedule_revision
            day = end - timedelta(days=2)
            # A legacy sender used another timezone, so the UTC date differs
            # from the clinic date. Delivery must still be recognized.
            old_time = datetime.combine(day - timedelta(days=1), time(22, 30), timezone.utc)
            old_id = await enqueue_job(session, job_type="program_ending_reminder",
                payload={"program_id": str(program.id), "days_before": 2}, run_at=old_time,
                idempotency_key=f"synthetic-tz-legacy:{program.id}")
            session.add_all([
                NotificationDelivery(id=uuid.uuid4(), job_id=old_id, client_id=self.user_ids[0],
                                     channel="telegram", status="sent"),
                NotificationDelivery(id=uuid.uuid4(), job_id=old_id, admin_telegram_id=111111111,
                                     channel="telegram", status="unknown"),
            ])
            upgrade_id = await enqueue_job(session, job_type="program_notification_upgrade",
                payload={"program_id": str(program.id)}, run_at=datetime.now(timezone.utc),
                idempotency_key=f"synthetic-tz-upgrade:{program.id}")
            await session.commit()
            client, admins = await _prior_ending_deliveries(session, program.id, uuid.uuid4(), day,
                ZoneInfo("Europe/Moscow"), days_before=2, ending_on=end)
            self.assertTrue(client)
            self.assertEqual(admins, {111111111})
            client, admins = await _prior_ending_deliveries(session, program.id, uuid.uuid4(), day,
                ZoneInfo("Europe/Moscow"), days_before=1, ending_on=end)
            self.assertFalse(client)
            self.assertFalse(admins)
        job = {"id": upgrade_id, "payload": {"program_id": str(self.program_id)}}
        await upgrade_program_notifications(self.factory, job, "UTC")
        await upgrade_program_notifications(self.factory, job, "UTC")
        async with self.factory() as session:
            program = await session.get(Program, self.program_id)
            self.assertEqual(program.schedule_revision, revision + 1)

    async def test_legacy_restore_does_not_schedule_past_reminders(self):
        from miniapp.worker import restore_legacy_reminders

        await self.start(days=30)
        today = datetime.now(timezone.utc).date()
        async with self.factory() as session:
            program = await session.get(Program, self.program_id)
            program.schedule_revision = 0
            program.starts_on, program.ends_on = today - timedelta(days=27), today + timedelta(days=2)
            period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program.id))
            period.payment_source = "legacy"
            period.starts_on, period.ends_on = program.starts_on, program.ends_on
            await session.execute(delete(BackgroundJob).where(BackgroundJob.payload["program_id"].astext == str(program.id)))
            await session.commit()
        with patch("miniapp.programs.now_utc", return_value=datetime.combine(today, time(12), timezone.utc)):
            self.assertTrue(await restore_legacy_reminders(self.factory, self.program_id, "UTC"))
        jobs = await self.rows("""SELECT payload->>'days_before' AS days, run_at FROM background_jobs
            WHERE payload->>'program_id'=$1 AND payload->>'event'='ending' AND status='pending'""", str(self.program_id))
        self.assertEqual(sorted(row["days"] for row in jobs), ["1", "1"])
        self.assertTrue(all(row["run_at"] > datetime.now(timezone.utc) for row in jobs))
