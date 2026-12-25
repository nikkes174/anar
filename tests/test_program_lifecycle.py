"""Accompaniment lifecycle against an explicitly isolated PostgreSQL database."""
from __future__ import annotations

import json
import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import urlsplit

import asyncpg
from fastapi import HTTPException
from sqlalchemy import select

from miniapp.admin import ConsultationStatusPayload, OrderStatusPayload, update_consultation_status, update_order_status
from miniapp.auth import _access_state
from miniapp.cabinet import (CheckInPayload, TaskResultPayload, cabinet_progress, create_check_in,
                             request_program_renewal, update_task_result)
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import _dsn, apply_migrations
from miniapp.models import (AccessGrant, AdminUser, BackgroundJob, CheckIn, Consultation, Order,
                            PauseInterval, Program, ProgramPeriod, Service, TaskInstance, TaskTemplate, User)
from miniapp.program_admin import (ExtendProgramPayload, PeriodPaymentPayload, StartProgramPayload,
                                  extend_program, finish_program, pause_program, resume_program,
                                  start_program, update_period_payment)
from miniapp.worker import execute_job, expire_due_programs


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
                                           "ADM_IDS": "111111111,222222222", "CLINIC_TIMEZONE": "UTC"})
        self.engine = create_engine(self.settings)
        self.factory = create_session_factory(self.engine)
        self.user_ids = []
        self.order_ids = []
        self.program_ids = []
        self.template_ids = []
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
                await conn.execute("DELETE FROM programs WHERE id=$1", pid)
            jobs = [row["id"] for row in await conn.fetch(
                "SELECT id FROM background_jobs WHERE payload->>'user_id'=ANY($1::text[])",
                list(map(str, self.user_ids)))]
            await conn.execute("DELETE FROM notification_deliveries WHERE job_id=ANY($1::uuid[])", jobs)
            await conn.execute("DELETE FROM background_jobs WHERE id=ANY($1::uuid[])", jobs)
            await conn.execute("DELETE FROM consultation_history WHERE consultation_id IN (SELECT id FROM consultations WHERE order_id=ANY($1::uuid[]))", self.order_ids)
            await conn.execute("DELETE FROM consultations WHERE order_id=ANY($1::uuid[])", self.order_ids)
            await conn.execute("DELETE FROM access_grants WHERE order_id=ANY($1::uuid[])", self.order_ids)
            await conn.execute("DELETE FROM orders WHERE id=ANY($1::uuid[])", self.order_ids)
            await conn.execute("DELETE FROM audit_log WHERE admin_id=$1", self.admin_id)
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
            self.assertTrue((await _access_state(session, user.id))["accompaniment"])
            with self.assertRaises(HTTPException) as old_task:
                await update_task_result(task_id, TaskResultPayload(status="not_done"), user, session)
            self.assertEqual(old_task.exception.status_code, 409)
            await create_check_in(CheckInPayload(week_number=1, completion_status="partial",
                                                 obstacle_type="none"), user, session)
        self.assertEqual(len(await self.rows("SELECT id FROM check_ins WHERE program_id=$1 AND week_number=1", self.program_id)), 2)

    async def test_completed_history_remains_available_but_active_actions_are_denied(self):
        await self.start(days=14)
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
            self.assertTrue((await _access_state(session, user.id))["accompaniment_history"])
            progress = await cabinet_progress(user, session)
            self.assertEqual(progress["programs"][0]["status"], "completed")
            with self.assertRaises(HTTPException) as checkin:
                await create_check_in(CheckInPayload(week_number=2, completion_status="complete",
                                                     obstacle_type="none"), user, session)
            self.assertEqual(checkin.exception.status_code, 403)
            with self.assertRaises(HTTPException) as task:
                await update_task_result(task_id, TaskResultPayload(status="done"), user, session)
            self.assertEqual(task.exception.status_code, 404)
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
