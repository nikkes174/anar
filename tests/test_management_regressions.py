"""Calendar and service-history regressions on isolated PostgreSQL only."""
from datetime import date, datetime, timedelta, timezone
import os
from types import SimpleNamespace
import unittest
import uuid
from urllib.parse import urlsplit

import asyncpg
from fastapi import HTTPException

from miniapp.admin import (ServicePayload, admin_services, archive_service, consultations,
                           export_orders, financials, orders, schedule, update_service,
                           _check_consultation_duration)
from miniapp.clinic_time import calendar_bounds
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import _dsn, apply_migrations
from miniapp.models import Order


class CalendarBoundsTest(unittest.TestCase):
    def test_moscow_days_are_half_open_utc_intervals(self):
        start, end = calendar_bounds(date(2099, 1, 15), date(2099, 1, 16))
        self.assertEqual(start, datetime(2099, 1, 14, 21, tzinfo=timezone.utc))
        self.assertEqual(end, datetime(2099, 1, 16, 21, tzinfo=timezone.utc))


class ManagementPostgresTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        url = os.getenv("TEST_DATABASE_URL", "").strip()
        parsed = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
        if (os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.scheme != "postgresql"
                or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
                or not parsed.path.startswith("/anar_test_")):
            raise unittest.SkipTest("Requires isolated local anar_test_* PostgreSQL")
        cls.url = url

    async def asyncSetUp(self):
        await apply_migrations(self.url)
        self.conn = await asyncpg.connect(_dsn(self.url))
        self.engine = create_engine(CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.url}))
        self.factory = create_session_factory(self.engine)
        self.admin = SimpleNamespace(role="owner")
        self.order_id, self.consultation_id, self.reservation_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        self.telegram_name = f"Telegram-{uuid.uuid4()}"
        self.user_id = await self.conn.fetchval("INSERT INTO users(telegram_user_id,first_name) VALUES($1,$2) RETURNING id", uuid.uuid4().int % (2**52) + 1, self.telegram_name)
        self.service_id = await self.conn.fetchval("INSERT INTO services(slug,service_type,current_version,published) VALUES($1,'consultation',2,true) RETURNING id", f"regression-{uuid.uuid4()}")
        await self.conn.execute("""INSERT INTO service_versions(service_id,version,title,description,price_cents,terms_version,consultation_minutes,published)
            VALUES($1,1,'Historical title','',10000,'test',45,true),($1,2,'Current title','',20000,'test',60,true)""", self.service_id)
        self.starts = datetime(2099, 1, 14, 21, 30, tzinfo=timezone.utc)
        await self.conn.execute("""INSERT INTO orders(id,client_id,service_id,service_version,amount_cents,currency,terms_version,idempotency_key,request_fingerprint,created_at)
            VALUES($1,$2,$3,1,10000,'RUB','test',$4,$5,$6)""", self.order_id, self.user_id, self.service_id, str(self.order_id), "a" * 64, self.starts)
        self.slot_id = await self.conn.fetchval("""INSERT INTO availability_slots(specialist_id,starts_at,ends_at)
            VALUES($1,$2,$3) RETURNING id""", uuid.uuid4().int % 2_000_000_000 + 1, self.starts, self.starts + timedelta(minutes=45))
        await self.conn.execute("""INSERT INTO booking_reservations(id,slot_id,order_id,client_id,specialist_id,starts_at,ends_at,status)
            SELECT $1,id,$2,$3,specialist_id,starts_at,ends_at,'booked' FROM availability_slots WHERE id=$4""",
            self.reservation_id, self.order_id, self.user_id, self.slot_id)
        await self.conn.execute("""INSERT INTO consultations(id,order_id,reservation_id,client_id,patient_name,status)
            VALUES($1,$2,$3,$4,'Intake name','scheduled')""", self.consultation_id, self.order_id, self.reservation_id, self.user_id)

    async def asyncTearDown(self):
        try:
            async with self.conn.transaction():
                await self.conn.execute("DELETE FROM consultations WHERE id=$1", self.consultation_id)
                await self.conn.execute("DELETE FROM booking_reservations WHERE id=$1", self.reservation_id)
                await self.conn.execute("DELETE FROM availability_slots WHERE id=$1", self.slot_id)
                await self.conn.execute("DELETE FROM orders WHERE id=$1", self.order_id)
                await self.conn.execute("DELETE FROM service_versions WHERE service_id=$1", self.service_id)
                await self.conn.execute("DELETE FROM services WHERE id=$1", self.service_id)
                await self.conn.execute("DELETE FROM users WHERE id=$1", self.user_id)
        finally:
            await self.conn.close()
            await self.engine.dispose()

    async def test_moscow_date_filter_financials_and_export_include_previous_utc_day(self):
        day = date(2099, 1, 15)
        async with self.factory() as session:
            result = await consultations(status=None, start=day, end=day, q="Intake name", admin=self.admin, session=session)
            self.assertIn(str(self.consultation_id), [item["id"] for item in result["consultations"]])
            stats = await financials(day, day, self.admin, session)
            self.assertGreaterEqual(stats["requests"], 1)
            response = await export_orders(day, day, self.admin, session)
            body = b"".join([chunk.encode() if isinstance(chunk, str) else chunk async for chunk in response.body_iterator])
            self.assertIn(str(self.order_id).encode(), body)
            previous = await consultations(status=None, start=day - timedelta(days=1), end=day - timedelta(days=1), q="Intake name", admin=self.admin, session=session)
            self.assertNotIn(str(self.consultation_id), [item["id"] for item in previous["consultations"]])

    async def test_archive_is_distinct_from_unpublishing_and_preserves_history(self):
        async with self.factory() as session:
            payload = ServicePayload(title="Current title", description="", price_cents=20000, consultation_minutes=60, published=False)
            await update_service(self.service_id, payload, self.admin, session)
            visible = await admin_services(self.admin, session)
            self.assertIn(self.service_id, [item["id"] for item in visible["services"]])
            await update_service(self.service_id, payload.model_copy(update={"published": True}), self.admin, session)
            await archive_service(self.service_id, self.admin, session)
            visible = await admin_services(self.admin, session)
            self.assertNotIn(self.service_id, [item["id"] for item in visible["services"]])
            with self.assertRaises(HTTPException) as error:
                await update_service(self.service_id, payload.model_copy(update={"published": True}), self.admin, session)
            self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(await self.conn.fetchval("SELECT service_version FROM orders WHERE id=$1", self.order_id), 1)

    async def test_order_and_rescheduling_use_historical_name_and_duration(self):
        async with self.factory() as session:
            result = await orders(status=None, q="Intake name", limit=100, offset=0, admin=self.admin, session=session)
            item = next(item for item in result["orders"] if item["id"] == str(self.order_id))
            self.assertEqual(item["client_name"], "Intake name")
            self.assertEqual(item["service_name"], "Historical title")
            self.assertEqual(item["consultation_minutes"], 45)
            result = await consultations(status=None, start=None, end=None, q="Intake name", admin=self.admin, session=session)
            item = next(item for item in result["consultations"] if item["id"] == str(self.consultation_id))
            self.assertEqual(item["consultation_minutes"], 45)
            result = await schedule(SimpleNamespace(), date(2099, 1, 15), date(2099, 1, 15), None, self.admin, session)
            slot = next(item for item in result["slots"] if item["id"] == self.slot_id)
            self.assertEqual(slot["appointments"][0]["consultation_minutes"], 45)
            order = await session.get(Order, self.order_id)
            await _check_consultation_duration(session, order, SimpleNamespace(
                starts_at=self.starts, ends_at=self.starts + timedelta(minutes=45)))
            with self.assertRaises(HTTPException) as error:
                await _check_consultation_duration(session, order, SimpleNamespace(
                    starts_at=self.starts, ends_at=self.starts + timedelta(minutes=60)))
            self.assertEqual(error.exception.status_code, 409)
        await self.conn.execute("UPDATE consultations SET patient_name=NULL WHERE id=$1", self.consultation_id)
        async with self.factory() as session:
            result = await orders(status=None, q=self.telegram_name, limit=100, offset=0, admin=self.admin, session=session)
            item = next(item for item in result["orders"] if item["id"] == str(self.order_id))
            self.assertEqual(item["client_name"], self.telegram_name)
