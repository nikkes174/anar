from __future__ import annotations

import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.config import CoreSettings
from miniapp.db import create_engine
from miniapp.habits_api import (
    HabitCreate, HabitFields, admin_archive, admin_create, admin_habit_clients, admin_tracker, admin_update,
)
from miniapp.migrate import apply_migrations
from miniapp.models import AccessGrant, AdminUser, Habit, HabitMark, Order, Program, ProgramPeriod, Service, ServiceVersion, User


class PaidHabitManagementPostgresTest(unittest.IsolatedAsyncioTestCase):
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
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url})
        engine = create_engine(settings)
        self.addAsyncCleanup(engine.dispose)
        connection = await engine.connect()
        self.addAsyncCleanup(connection.close)
        transaction = await connection.begin()
        self.addAsyncCleanup(transaction.rollback)
        self.session = AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        self.addAsyncCleanup(self.session.close)
        self.instant = datetime.now(timezone.utc)
        self.today = self.instant.astimezone(ZoneInfo("Europe/Moscow")).date()
        self.prefix = "PaidHabitTest" + uuid.uuid4().hex
        self.admin = AdminUser(username=self.prefix, password_hash="synthetic", role="owner")
        self.service = Service(slug=uuid.uuid4().hex, service_type="accompaniment", published=True)
        self.consultation = Service(slug=uuid.uuid4().hex, service_type="consultation", published=True)
        names = ["bot", "consultation", "unpaid", "paused", "completed", "canceled",
                 "future", "paid", "renewal", "expired"]
        self.users = {name: User(first_name=self.prefix + name, telegram_user_id=uuid.uuid4().int % (2**52) + 1)
                      for name in names}
        self.session.add_all([self.admin, self.service, self.consultation, *self.users.values()])
        await self.session.flush()
        for service in (self.service, self.consultation):
            self.session.add(ServiceVersion(service_id=service.id, version=1, title="Тест",
                                            description="Тест", price_cents=100, currency="RUB",
                                            terms_version="test", published=True))
        await self.session.flush()
        self.periods = {}
        await self.add_order("consultation", self.consultation)
        for name, status, paid, start, end in [
            ("unpaid", "active", False, -1, 20),
            ("paused", "paused", True, -1, 20),
            ("completed", "completed", True, -20, -1),
            ("canceled", "terminated", True, -1, 20),
            ("future", "active", True, 1, 20),
            ("paid", "active", True, -1, 20),
            ("renewal", "active", False, -1, 20),
            ("expired", "active", True, -20, -1),
        ]:
            order = await self.add_order(name, self.service, canceled=name == "canceled")
            program = Program(order_id=order.id, client_id=self.users[name].id, status=status,
                              starts_on=self.today + timedelta(days=start), ends_on=self.today + timedelta(days=end))
            self.session.add(program)
            await self.session.flush()
            period = ProgramPeriod(program_id=program.id, starts_on=program.starts_on, ends_on=program.ends_on,
                                   amount_cents=100, payment_status="paid" if paid else "unpaid",
                                   payment_source="manual", payment_marked_by=self.admin.id if paid else None)
            self.session.add(period)
            self.periods[name] = period
            self.session.add(AccessGrant(order_id=order.id, client_id=self.users[name].id,
                                         grant_type="accompaniment", status="active",
                                         starts_at=self.instant - timedelta(days=30)))
            if name == "renewal":
                self.session.add(ProgramPeriod(program_id=program.id, starts_on=self.today + timedelta(days=21),
                    ends_on=self.today + timedelta(days=40), amount_cents=100,
                    payment_status="paid", payment_source="manual", payment_marked_by=self.admin.id))
        await self.session.flush()

    async def add_order(self, name, service, canceled=False):
        order = Order(id=uuid.uuid4(), client_id=self.users[name].id, service_id=service.id, service_version=1,
                      request_status="canceled" if canceled else "accepted", amount_cents=100, currency="RUB",
                      terms_version="test", idempotency_key=uuid.uuid4().hex, request_fingerprint="a" * 64)
        self.session.add(order)
        await self.session.flush()
        return order

    async def clients(self, **kwargs):
        result = await admin_habit_clients(q=self.prefix, limit=kwargs.get("limit", 50),
            offset=kwargs.get("offset", 0), admin=self.admin, session=self.session)
        return [row["id"] for row in result["clients"]]

    def create_payload(self):
        return HabitCreate(request_id=uuid.uuid4(), name="Тестовая привычка", icon="check",
                           frequency={"type": "daily", "start_date": self.today})

    async def test_only_current_paid_programs_are_listed_before_pagination(self):
        paid_id = self.users["paid"].id
        self.assertEqual(await self.clients(), [paid_id])
        self.assertEqual(await self.clients(limit=1), [paid_id])
        self.assertEqual(await self.clients(limit=1, offset=1), [])
        for name in ("bot", "consultation", "unpaid", "paused", "completed", "canceled", "future", "renewal", "expired"):
            with self.subTest(name=name):
                result = await admin_habit_clients(q=self.prefix + name, limit=50, offset=0,
                                                   admin=self.admin, session=self.session)
                self.assertEqual(result["clients"], [])

    async def test_payment_changes_gate_writes_without_erasing_history(self):
        uid = self.users["paid"].id
        created = await admin_create(uid, self.create_payload(), self.admin, self.session)
        habit_id = uuid.UUID(created["id"])
        self.session.add(HabitMark(habit_id=habit_id, day=self.today, completed=True, count=1))
        await self.session.flush()
        self.periods["paid"].payment_status = "unpaid"
        await self.session.flush()
        self.assertEqual(await self.clients(), [])
        fields = HabitFields(name="Изменение", icon="check", frequency={"type": "daily", "start_date": self.today})
        for operation in (
            lambda: admin_create(uid, self.create_payload(), self.admin, self.session),
            lambda: admin_update(uid, habit_id, fields, self.admin, self.session),
            lambda: admin_archive(uid, habit_id, self.admin, self.session),
        ):
            with self.assertRaises(HTTPException) as error:
                await operation()
            self.assertEqual(error.exception.status_code, 403)
        self.assertIsNotNone(await self.session.get(Habit, habit_id))
        mark = await self.session.get(HabitMark, (habit_id, self.today))
        self.assertTrue(mark.completed)
        history = await admin_tracker(uid, day=None, admin=self.admin, session=self.session)
        self.assertEqual(history["habits"][0]["id"], str(habit_id))
        self.periods["paid"].payment_status = "paid"
        self.periods["renewal"].payment_status = "paid"
        self.periods["renewal"].payment_marked_by = self.admin.id
        await self.session.flush()
        self.assertEqual(set(await self.clients()), {uid, self.users["renewal"].id})
        await admin_update(uid, habit_id, fields, self.admin, self.session)
        await admin_archive(uid, habit_id, self.admin, self.session)
        self.assertIsNotNone((await self.session.get(Habit, habit_id)).archived_on)
        self.assertTrue((await self.session.get(HabitMark, (habit_id, self.today))).completed)

    async def test_writes_denied_for_every_ineligible_client(self):
        for name in ("bot", "consultation", "unpaid", "paused", "completed", "canceled", "future", "renewal", "expired"):
            with self.subTest(name=name), self.assertRaises(HTTPException) as error:
                await admin_create(self.users[name].id, self.create_payload(), self.admin, self.session)
            self.assertEqual(error.exception.status_code, 403)
        self.assertEqual(list((await self.session.scalars(select(Habit).where(
            Habit.user_id.in_([user.id for user in self.users.values()])))).all()), [])
