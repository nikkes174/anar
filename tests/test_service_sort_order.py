"""Regression coverage for service ordering, using an isolated PostgreSQL database."""
from __future__ import annotations

import os
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import asyncpg
from pydantic import ValidationError
from sqlalchemy import delete, func, select

from miniapp.admin import ServiceCreatePayload, ServicePayload, admin_services, create_service, update_service
from miniapp.booking import list_services
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import _dsn, apply_migrations
from miniapp.models import Service, ServiceVersion


class ServiceSortOrderValidationTest(unittest.TestCase):
    def test_order_must_be_positive_for_creation_and_editing(self):
        for value in (0, -1):
            with self.subTest(value=value):
                fields = dict(title="Synthetic", description="Test", published=True, sort_order=value)
                with self.assertRaises(ValidationError):
                    ServicePayload(**fields)
                with self.assertRaises(ValidationError):
                    ServiceCreatePayload(service_type="consultation", **fields)


class ServiceSortOrderIntegrationTest(unittest.IsolatedAsyncioTestCase):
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
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.url})
        self.engine = create_engine(settings)
        self.factory = create_session_factory(self.engine)
        self.ids = []
        self.admin = SimpleNamespace(role="owner")

    async def asyncTearDown(self):
        try:
            async with self.factory() as session:
                await session.execute(delete(ServiceVersion).where(ServiceVersion.service_id.in_(self.ids)))
                await session.execute(delete(Service).where(Service.id.in_(self.ids)))
                await session.commit()
        finally:
            await self.engine.dispose()

    async def create(self, session, **fields):
        result = await create_service(ServiceCreatePayload(service_type="consultation", title="Synthetic",
            description="Test", published=True, **fields), self.admin, session)
        self.ids.append(result["id"])
        return result["id"]

    async def test_default_appends_and_update_preserves_omitted_order(self):
        async with self.factory() as session:
            previous = await session.scalar(select(func.max(Service.sort_order))) or 0
            first = await self.create(session)
            service = await session.get(Service, first)
            self.assertEqual(service.sort_order, previous + 1)
            await update_service(first, ServicePayload(title="Renamed", description="Test", published=True), self.admin, session)
            await session.refresh(service)
            self.assertEqual(service.sort_order, previous + 1)
            await update_service(first, ServicePayload(title="Renamed", description="Test", published=True,
                                                      sort_order=1), self.admin, session)
            await session.refresh(service)
            self.assertEqual(service.sort_order, 1)

    async def test_admin_and_client_sort_by_order_then_id(self):
        async with self.factory() as session:
            late = await self.create(session, sort_order=2000000000)
            first = await self.create(session, sort_order=1)
            second = await self.create(session, sort_order=1)
            expected = [first, second, late]
            for response in (await admin_services(self.admin, session), await list_services(session=session)):
                self.assertEqual([row["id"] for row in response["services"] if row["id"] in self.ids], expected)
            admin_rows = (await admin_services(self.admin, session))["services"]
            self.assertEqual(next(row["sort_order"] for row in admin_rows if row["id"] == first), 1)

    async def test_migration_preserves_legacy_id_order(self):
        # A temporary shadow table exercises the actual migration without altering application data.
        connection = await asyncpg.connect(_dsn(self.url))
        transaction = connection.transaction()
        await transaction.start()
        try:
            await connection.execute("CREATE TEMP TABLE services (id BIGINT PRIMARY KEY) ON COMMIT DROP")
            await connection.execute("INSERT INTO services (id) VALUES (30), (5), (10)")
            migration = Path(__file__).resolve().parents[1] / "miniapp/migrations/015_service_sort_order.sql"
            await connection.execute(migration.read_text(encoding="utf-8"))
            rows = await connection.fetch("SELECT id, sort_order FROM services ORDER BY sort_order, id")
            self.assertEqual([(row["id"], row["sort_order"]) for row in rows], [(5, 1), (10, 2), (30, 3)])
        finally:
            await transaction.rollback()
            await connection.close()
