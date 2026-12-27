from __future__ import annotations

import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.admin import ConsultationPaymentPayload, update_consultation_payment
from miniapp.auth import _access_state, require_accompaniment
from miniapp.config import CoreSettings
from miniapp.db import create_engine
from miniapp.habit_access import habit_access_sources
from miniapp.habits_api import (
    HabitCreate, HabitFields, MarkPayload, admin_create, admin_habit_clients, admin_tracker, admin_update,
    client_archive, client_create, client_mark, client_stats, client_tracker, client_update,
)
from miniapp.migrate import apply_migrations
from miniapp.models import (
    AccessGrant, AdminUser, Consultation, HabitMark, Order, OrderHistory, Program,
    ProgramPeriod, Service, ServiceVersion, User,
)
from miniapp.clinic_time import clinic_tz


class ConsultationHabitAccessTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        url = os.getenv("TEST_DATABASE_URL", "").strip()
        parsed = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
        if (os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.scheme != "postgresql"
                or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
                or not parsed.path.startswith("/anar_test_")):
            raise unittest.SkipTest("Requires an isolated local anar_test_* PostgreSQL database")
        cls.database_url = url

    async def asyncSetUp(self):
        await apply_migrations(self.database_url)
        engine = create_engine(CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url}))
        self.addAsyncCleanup(engine.dispose)
        connection = await engine.connect()
        self.addAsyncCleanup(connection.close)
        transaction = await connection.begin()
        self.addAsyncCleanup(transaction.rollback)
        self.session = AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        self.addAsyncCleanup(self.session.close)
        self.now = datetime.now(timezone.utc)
        self.today = self.now.astimezone(clinic_tz()).date()
        self.prefix = "HabitConsult" + uuid.uuid4().hex
        self.admin = AdminUser(username=self.prefix, password_hash="synthetic", role="owner")
        self.users = {name: User(first_name=self.prefix + name) for name in (
            "paid", "unpaid", "scheduled", "no_show", "mismatch", "both", "program", "none")}
        self.service = Service(slug=uuid.uuid4().hex, service_type="consultation", published=True)
        self.program_service = Service(slug=uuid.uuid4().hex, service_type="accompaniment", published=True)
        self.session.add_all([self.admin, self.service, self.program_service, *self.users.values()])
        await self.session.flush()
        for service in (self.service, self.program_service):
            self.session.add(ServiceVersion(service_id=service.id, version=1, title="Тест", description="Тест",
                price_cents=100, currency="RUB", terms_version="test", published=True))
        await self.session.flush()
        self.consultations = {}
        for name in ("paid", "unpaid", "scheduled", "no_show", "mismatch", "both"):
            order = self.order("none" if name == "mismatch" else name, self.service,
                               "unpaid" if name == "unpaid" else "paid")
            self.session.add(order)
            await self.session.flush()
            item = Consultation(order_id=order.id, client_id=self.users[name].id,
                                status=name if name in {"scheduled", "no_show"} else "done")
            self.session.add(item)
            self.consultations[name] = item
        for name in ("both", "program"):
            order = self.order(name, self.program_service, "unpaid")
            self.session.add(order)
            await self.session.flush()
            program = Program(order_id=order.id, client_id=self.users[name].id, status="active",
                starts_on=self.today - timedelta(days=1), ends_on=self.today + timedelta(days=10))
            self.session.add(program)
            await self.session.flush()
            self.session.add(ProgramPeriod(program_id=program.id, starts_on=program.starts_on,
                ends_on=program.ends_on, amount_cents=100, payment_status="paid",
                payment_source="manual", payment_marked_by=self.admin.id))
            self.session.add(AccessGrant(order_id=order.id, client_id=self.users[name].id,
                grant_type="accompaniment", status="active", starts_at=self.now - timedelta(days=1)))
        await self.session.flush()

    def order(self, name, service, payment):
        return Order(client_id=self.users[name].id, service_id=service.id, service_version=1,
            request_status="accepted", payment_state=payment, amount_cents=100, currency="RUB",
            terms_version="test", idempotency_key=uuid.uuid4().hex, request_fingerprint="a" * 64)

    def payload(self):
        return HabitCreate(request_id=uuid.uuid4(), name="Тест", icon="check",
                           frequency={"type": "daily", "start_date": self.today})

    async def sources(self, name):
        return await habit_access_sources(self.session, self.users[name].id)

    async def test_sources_list_and_other_entitlements(self):
        expected = {"paid": ["consultation"], "both": ["accompaniment", "consultation"],
                    "program": ["accompaniment"]}
        for name, user in self.users.items():
            with self.subTest(name=name):
                self.assertEqual(await self.sources(name), expected.get(name, []))
                self.assertEqual((await _access_state(self.session, user.id))["habits"], name in expected)
        rows = (await admin_habit_clients(q=self.prefix, limit=100, offset=0,
                                          admin=self.admin, session=self.session))["clients"]
        self.assertEqual({row["id"]: row["access_sources"] for row in rows},
                         {self.users[name].id: sources for name, sources in expected.items()})
        with self.assertRaises(HTTPException) as error:
            await require_accompaniment(self.users["paid"], self.session)
        self.assertEqual(error.exception.status_code, 403)
        self.assertFalse((await _access_state(self.session, self.users["paid"].id))["accompaniment"])
        first = (await admin_habit_clients(q=self.prefix, limit=1, offset=0,
                                           admin=self.admin, session=self.session))["clients"]
        self.assertEqual(len(first), 1)

    async def test_payment_revocation_restoration_and_audit(self):
        user = self.users["unpaid"]
        item = self.consultations["unpaid"]
        for action in ("paid", "paid"):
            await update_consultation_payment(item.id, ConsultationPaymentPayload(payment_state=action),
                                              self.admin, self.session)
        self.assertEqual(await self.sources("unpaid"), ["consultation"])
        created = await client_create(self.payload(), user, self.session)
        habit_id = uuid.UUID(created["id"])
        await client_mark(habit_id, self.today, MarkPayload(completed=True), user, self.session)
        await update_consultation_payment(item.id, ConsultationPaymentPayload(payment_state="unpaid"),
                                          self.admin, self.session)
        for operation in (
            lambda: client_tracker(None, user, self.session),
            lambda: client_stats("7", None, user, self.session),
            lambda: client_create(self.payload(), user, self.session),
            lambda: client_mark(habit_id, self.today, MarkPayload(completed=False), user, self.session),
            lambda: client_archive(habit_id, user, self.session),
            lambda: admin_create(user.id, self.payload(), self.admin, self.session),
        ):
            with self.assertRaises(HTTPException) as error:
                await operation()
            self.assertEqual(error.exception.status_code, 403)
        mark = await self.session.get(HabitMark, (habit_id, self.today))
        self.assertTrue(mark.completed)
        self.assertEqual((await admin_tracker(user.id, None, self.admin, self.session))["habits"][0]["id"], str(habit_id))
        history = (await self.session.scalars(select(OrderHistory).where(OrderHistory.order_id == item.order_id))).all()
        self.assertEqual(len(history), 2)
        await update_consultation_payment(item.id, ConsultationPaymentPayload(payment_state="paid"),
                                          self.admin, self.session)
        fields = HabitFields(name="Изменено", icon="check", frequency={"type": "daily", "start_date": self.today})
        await client_update(habit_id, fields, user, self.session)
        self.assertEqual((await client_tracker(None, user, self.session))["habits"][0]["id"], str(habit_id))
        self.assertTrue((await client_stats("7", None, user, self.session))["summary"]["completed"])

    async def test_mismatched_order_cannot_be_marked(self):
        with self.assertRaises(HTTPException) as error:
            await update_consultation_payment(self.consultations["mismatch"].id,
                ConsultationPaymentPayload(payment_state="unpaid"), self.admin, self.session)
        self.assertEqual(error.exception.status_code, 409)

    async def test_admin_assignment_and_independent_accompaniment(self):
        user = self.users["paid"]
        created = await admin_create(user.id, self.payload(), self.admin, self.session)
        habit_id = uuid.UUID(created["id"])
        fields = HabitFields(name="Изменено", icon="check", frequency={"type": "daily", "start_date": self.today})
        await admin_update(user.id, habit_id, fields, self.admin, self.session)
        self.assertEqual((await admin_tracker(user.id, None, self.admin, self.session))["habits"][0]["name"], "Изменено")
        both = self.consultations["both"]
        await update_consultation_payment(both.id, ConsultationPaymentPayload(payment_state="unpaid"),
                                          self.admin, self.session)
        self.assertEqual(await self.sources("both"), ["accompaniment"])
