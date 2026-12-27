from __future__ import annotations

import os
import unittest
import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.admin import assign_material, material_recipients
from miniapp.clinic_time import CLINIC_TIMEZONE
from miniapp.config import CoreSettings
from miniapp.db import create_engine
from miniapp.habits_api import admin_habit_clients, stats, tracker
from miniapp.migrate import apply_migrations
from miniapp.models import (
    BookingReservation, Consultation, Order, Resource, ResourceAssignment,
    Service, ServiceVersion, User,
)


class MaterialRecipientUnitTest(unittest.IsolatedAsyncioTestCase):
    async def test_empty_habit_client_list_uses_clinic_date(self):
        session = AsyncMock()
        session.scalars.return_value = MagicMock(all=lambda: [])
        day = date(2026, 1, 16)
        with patch("miniapp.habits_api.local_today", return_value=day) as today, \
             patch("miniapp.habits_api.load_data", new_callable=AsyncMock, return_value=([], {}, {})) as load:
            result = await admin_habit_clients(q="", limit=50, offset=0,
                                               admin=SimpleNamespace(role="owner"), session=session)
        self.assertEqual(result, {"clients": []})
        today.assert_called_once()
        self.assertEqual(today.call_args.args, (CLINIC_TIMEZONE,))
        self.assertIsNotNone(today.call_args.kwargs["now"].tzinfo)
        load.assert_awaited_once_with(session, [], day - timedelta(days=31), day + timedelta(days=1))

    async def test_tracker_and_statistics_ignore_legacy_profile_timezone(self):
        session = AsyncMock()
        user = SimpleNamespace(id=42, timezone="America/Los_Angeles")
        day = date(2026, 1, 16)
        with patch("miniapp.habits_api.local_today", return_value=day) as today, \
             patch("miniapp.habits_api.load_data", new_callable=AsyncMock, return_value=([], {}, {})):
            result = await tracker(session, user, None, "doctor")
            await stats(session, user, "7", None)
        self.assertEqual(result["today"], "2026-01-16")
        self.assertEqual([call.args for call in today.call_args_list], [(CLINIC_TIMEZONE,), (CLINIC_TIMEZONE,)])

    async def test_assignment_rejects_ineligible_or_foreign_order_before_writing(self):
        session = AsyncMock()
        session.get.side_effect = [object(), object()]
        session.execute.return_value = MagicMock(first=lambda: None)
        with self.assertRaises(HTTPException) as error:
            await assign_material(uuid.uuid4(), 42, uuid.uuid4(), SimpleNamespace(role="owner"), session)
        self.assertEqual(error.exception.status_code, 404)
        session.add.assert_not_called()
        session.commit.assert_not_awaited()

    async def test_recipient_list_requires_owner(self):
        session = AsyncMock()
        with self.assertRaises(HTTPException) as error:
            await material_recipients(q="", limit=30, offset=0,
                                      admin=SimpleNamespace(role="viewer"), session=session)
        self.assertEqual(error.exception.status_code, 403)
        session.scalars.assert_not_awaited()


class MaterialRecipientPostgresTest(unittest.IsolatedAsyncioTestCase):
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
        self.engine = create_engine(settings)
        self.addAsyncCleanup(self.engine.dispose)
        connection = await self.engine.connect()
        self.addAsyncCleanup(connection.close)
        transaction = await connection.begin()
        self.addAsyncCleanup(transaction.rollback)
        self.session = AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        self.addAsyncCleanup(self.session.close)
        self.owner = SimpleNamespace(role="owner")
        self.prefix = "RecipientTest" + uuid.uuid4().hex
        self.users = [User(first_name=self.prefix + str(index)) for index in range(5)]
        self.services = [Service(slug=uuid.uuid4().hex, service_type=kind, current_version=2, published=True)
                         for kind in ("consultation", "accompaniment")]
        self.resource = Resource(title="Synthetic", resource_type="text", content="Test", published=True)
        self.session.add_all([*self.users, *self.services, self.resource])
        await self.session.flush()
        for service in self.services:
            for version in (1, 2):
                self.session.add(ServiceVersion(service_id=service.id, version=version,
                    title=f"Historical {service.service_type} {version}", description="Test", price_cents=100,
                    currency="RUB", terms_version="test", published=True))
        await self.session.flush()
        self.consultation_order = await self.add_order(0, 0, "accepted", "scheduled", "booked")
        self.rejected_order = await self.add_order(0, 1, "rejected")
        self.program_order = await self.add_order(1, 1, "new")
        self.canceled_order = await self.add_order(2, 1, "canceled")
        self.invalid_booking = await self.add_order(4, 0, "accepted", "scheduled", "canceled")

    async def add_order(self, user_index, service_index, status, consultation_status=None, reservation_status=None):
        order = Order(id=uuid.uuid4(), client_id=self.users[user_index].id, service_id=self.services[service_index].id,
                      service_version=1, request_status=status, amount_cents=100, currency="RUB",
                      terms_version="test", idempotency_key=uuid.uuid4().hex, request_fingerprint="a" * 64)
        self.session.add(order)
        await self.session.flush()
        if consultation_status:
            start = datetime(2030, 1, 1, 12, tzinfo=timezone.utc)
            reservation = BookingReservation(id=uuid.uuid4(), order_id=order.id, client_id=order.client_id,
                starts_at=start, ends_at=start + timedelta(hours=1), status=reservation_status)
            self.session.add(reservation)
            await self.session.flush()
            self.session.add(Consultation(order_id=order.id, client_id=order.client_id,
                                          reservation_id=reservation.id, status=consultation_status))
            await self.session.flush()
        return order

    async def test_only_eligible_orders_and_clients_are_listed(self):
        result = await material_recipients(q=self.prefix, limit=30, offset=0, admin=self.owner, session=self.session)
        clients = {client["id"]: client["orders"] for client in result["clients"]}
        self.assertEqual(set(clients), {self.users[0].id, self.users[1].id})
        self.assertEqual([order["id"] for order in clients[self.users[0].id]], [str(self.consultation_order.id)])
        self.assertEqual(clients[self.users[0].id][0]["service_name"], "Historical consultation 1")
        self.assertEqual(clients[self.users[0].id][0]["status"], "scheduled")
        self.assertIsNotNone(clients[self.users[0].id][0]["starts_at"])
        self.assertEqual(clients[self.users[1].id][0]["id"], str(self.program_order.id))
        self.assertEqual(clients[self.users[1].id][0]["status"], "new")
        self.assertIsNone(clients[self.users[1].id][0]["starts_at"])

    async def test_assignment_rechecks_eligibility_and_preserves_existing_assignment(self):
        result = await assign_material(self.resource.id, self.users[0].id, self.consultation_order.id,
                                       self.owner, self.session)
        self.assertFalse(result["reused"])
        again = await assign_material(self.resource.id, self.users[0].id, self.consultation_order.id,
                                      self.owner, self.session)
        self.assertEqual(again, {"id": result["id"], "reused": True})
        self.consultation_order.request_status = "canceled"
        await self.session.flush()
        for user, order in ((self.users[0], self.consultation_order), (self.users[0], self.rejected_order),
                            (self.users[2], self.canceled_order), (self.users[4], self.invalid_booking),
                            (self.users[0], self.program_order)):
            with self.subTest(order=order.id), self.assertRaises(HTTPException) as error:
                await assign_material(self.resource.id, user.id, order.id, self.owner, self.session)
            self.assertEqual(error.exception.status_code, 404)
        assignment = await self.session.get(ResourceAssignment, uuid.UUID(result["id"]))
        self.assertIsNotNone(assignment)
