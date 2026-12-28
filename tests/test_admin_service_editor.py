from __future__ import annotations

import hashlib
import os
import unittest
import uuid
from types import SimpleNamespace
from urllib.parse import urlsplit

from fastapi import HTTPException, Response
from sqlalchemy import delete, select

from miniapp.admin import ServiceCreatePayload, ServicePayload, admin_services, archive_service, create_service, finish_program, update_service
from miniapp.booking import CreateOrderPayload, create_order, list_services
from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.migrate import apply_migrations
from miniapp.models import (
    AccessGrant, AdminUser, BackgroundJob, Order, Program, RateLimit,
    Service, ServiceVersion, User,
)


class AdminServiceEditorIntegrationTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        url = os.getenv("TEST_DATABASE_URL", "").strip()
        parsed = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
        if (os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.scheme != "postgresql"
                or parsed.hostname not in {"localhost", "127.0.0.1"} or not parsed.path.startswith("/anar_test_")):
            raise unittest.SkipTest("Requires an isolated local anar_test_* PostgreSQL database")
        cls.database_url = url

    async def asyncSetUp(self) -> None:
        await apply_migrations(self.database_url)
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url})
        self.engine = create_engine(settings)
        self.factory = create_session_factory(self.engine)
        self.request = SimpleNamespace()
        suffix = uuid.uuid4().hex
        async with self.factory() as session:
            admin = AdminUser(username=f"service-test-{suffix}", password_hash="synthetic", role="owner")
            user = User(first_name="Synthetic")
            service = Service(slug=f"service-test-{suffix}", service_type="accompaniment", current_version=1, published=True)
            session.add_all([admin, user, service])
            await session.flush()
            session.add(ServiceVersion(service_id=service.id, version=1, title="Synthetic service", description="Test",
                                       price_cents=10001, currency="RUB", terms_version="test-terms",
                                       duration_days=30, consultation_minutes=500, capacity=None, published=True))
            await session.commit()
            self.admin_id, self.user_id, self.service_id = admin.id, user.id, service.id

    async def asyncTearDown(self) -> None:
        try:
            async with self.factory() as session:
                order_ids = select(Order.id).where(Order.service_id == self.service_id)
                ids = [str(value) for value in (await session.scalars(order_ids)).all()]
                await session.execute(delete(BackgroundJob).where(BackgroundJob.payload["order_id"].astext.in_(ids)))
                from sqlalchemy import text
                await session.execute(text("DELETE FROM program_history WHERE program_id IN (SELECT id FROM programs WHERE order_id IN (SELECT id FROM orders WHERE service_id=:sid))"), {"sid": self.service_id})
                await session.execute(text("DELETE FROM order_history WHERE order_id IN (SELECT id FROM orders WHERE service_id=:sid)"), {"sid": self.service_id})
                await session.execute(delete(Program).where(Program.order_id.in_(order_ids)))
                await session.execute(delete(AccessGrant).where(AccessGrant.order_id.in_(order_ids)))
                await session.execute(delete(Order).where(Order.service_id == self.service_id))
                await session.execute(delete(ServiceVersion).where(ServiceVersion.service_id == self.service_id))
                await session.execute(delete(Service).where(Service.id == self.service_id))
                await session.execute(delete(User).where(User.id == self.user_id))
                await session.execute(delete(AdminUser).where(AdminUser.id == self.admin_id))
                key = hashlib.sha256(f"miniapp-order:{self.user_id}".encode()).hexdigest()
                await session.execute(delete(RateLimit).where(RateLimit.scope == "miniapp-order", RateLimit.subject_hash == key))
                await session.commit()
        finally:
            await self.engine.dispose()

    def payload(self, **changes) -> ServicePayload:
        values = dict(title="Synthetic service", description="Test", price_cents=123456,
                      terms_version="test-terms", duration_days=45, published=True)
        values.update(changes)
        return ServicePayload(**values)

    async def place_order(self, key: str) -> dict:
        async with self.factory() as session:
            user = await session.get(User, self.user_id)
            payload = CreateOrderPayload(service_id=self.service_id, timezone="Europe/Moscow", age_confirmed=True)
            return await create_order(payload, self.request, Response(), user, session, key)

    async def test_new_orders_use_new_version_and_disabled_service_is_hidden(self) -> None:
        old = await self.place_order("synthetic-old-order-key")
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            # A second request for the same unfinished accompaniment is now deduplicated.
            # Complete the first program so the new order represents a renewal.
            program_id = await session.scalar(select(Program.id).where(Program.order_id == uuid.UUID(old["id"])))
            await finish_program(program_id, admin, session)
            result = await update_service(self.service_id, self.payload(), admin, session)
            self.assertEqual(result["version"], 2)
            version = await session.scalar(select(ServiceVersion).where(
                ServiceVersion.service_id == self.service_id, ServiceVersion.version == 2))
            self.assertEqual((version.duration_days, version.consultation_minutes, version.capacity), (45, 500, None))
        new = await self.place_order("synthetic-new-order-key")
        self.assertEqual((old["amount_cents"], new["amount_cents"]), (10001, 123456))
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            await update_service(self.service_id, self.payload(published=False, capacity=7), admin, session)
            visible = await list_services(session=session)
            self.assertNotIn(self.service_id, [s["id"] for s in visible["services"]])
            orders = (await session.scalars(select(Order).where(Order.service_id == self.service_id).order_by(Order.service_version))).all()
            self.assertEqual([(o.service_version, o.amount_cents, o.terms_version) for o in orders],
                             [(1, 10001, "test-terms"), (2, 123456, "test-terms")])
        with self.assertRaises(HTTPException) as error:
            await self.place_order("synthetic-disabled-order-key")
        self.assertEqual(error.exception.status_code, 404)

    async def test_stale_terms_do_not_create_version_or_audit_event(self) -> None:
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            with self.assertRaises(HTTPException) as error:
                await update_service(self.service_id, self.payload(terms_version="stale-terms"), admin, session)
            self.assertEqual(error.exception.status_code, 409)
            await session.rollback()
        async with self.factory() as session:
            versions = (await session.scalars(select(ServiceVersion.version).where(ServiceVersion.service_id == self.service_id))).all()
            self.assertEqual(versions, [1])
            service = await session.get(Service, self.service_id)
            self.assertEqual(service.current_version, 1)

    async def test_create_and_archive_preserves_service_version(self):
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            result = await create_service(ServiceCreatePayload(service_type="consultation", title=" New ",
                description=" Details ", price_cents=12345, consultation_minutes=45,
                terms_version="test", published=True), admin, session)
            sid = result["id"]
            try:
                await archive_service(sid, admin, session)
                service = await session.get(Service, sid)
                version = await session.scalar(select(ServiceVersion).where(ServiceVersion.service_id == sid))
                self.assertFalse(service.published)
                self.assertEqual((version.title, version.description, version.consultation_minutes), ("New", "Details", 45))
                self.assertNotIn(sid, [s["id"] for s in (await list_services(session=session))["services"]])
            finally:
                await session.execute(delete(ServiceVersion).where(ServiceVersion.service_id == sid))
                await session.execute(delete(Service).where(Service.id == sid))
                await session.commit()

    async def test_explicit_null_clears_capacity_and_omitted_fields_are_preserved(self) -> None:
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            await update_service(self.service_id, self.payload(capacity=7), admin, session)
            await update_service(self.service_id, self.payload(capacity=None), admin, session)
            version = await session.scalar(select(ServiceVersion).where(
                ServiceVersion.service_id == self.service_id, ServiceVersion.version == 3))
            self.assertIsNone(version.capacity)
            self.assertEqual(version.consultation_minutes, 500)

    async def test_manager_mode_is_versioned_and_blocks_client_orders(self) -> None:
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            initial = next(s for s in (await admin_services(admin, session))["services"] if s["id"] == self.service_id)
            self.assertIs(initial["manager_request_enabled"], False)
            result = await update_service(self.service_id, self.payload(manager_request_enabled=True), admin, session)
            self.assertIs(result["manager_request_enabled"], True)
            # Older clients that omit the field must not silently disable it.
            result = await update_service(self.service_id, self.payload(), admin, session)
            self.assertIs(result["manager_request_enabled"], True)
            versions = (await session.scalars(select(ServiceVersion).where(
                ServiceVersion.service_id == self.service_id).order_by(ServiceVersion.version))).all()
            self.assertEqual([v.manager_request_enabled for v in versions], [False, True, True])
            public = next(s for s in (await list_services(session=session))["services"] if s["id"] == self.service_id)
            self.assertIs(public["manager_request_enabled"], True)
        with self.assertRaises(HTTPException) as error:
            await self.place_order("synthetic-manager-order-key")
        self.assertEqual(error.exception.status_code, 409)
        self.assertIn("менеджером", error.exception.detail)
        async with self.factory() as session:
            self.assertEqual((await session.scalars(select(Order).where(Order.client_id == self.user_id))).all(), [])
            self.assertEqual((await session.scalars(select(AccessGrant).where(AccessGrant.client_id == self.user_id))).all(), [])
            admin = await session.get(AdminUser, self.admin_id)
            await update_service(self.service_id, self.payload(manager_request_enabled=False), admin, session)
        order = await self.place_order("synthetic-normal-order-key")
        self.assertFalse(order["reused"])

    async def test_manager_mode_on_creation_defaults_to_false(self) -> None:
        async with self.factory() as session:
            admin = await session.get(AdminUser, self.admin_id)
            created = []
            try:
                for enabled in (None, True):
                    fields = {} if enabled is None else {"manager_request_enabled": enabled}
                    result = await create_service(ServiceCreatePayload(service_type="consultation", title="Synthetic",
                        description="Test", price_cents=100, published=True, **fields), admin, session)
                    created.append(result["id"])
                    self.assertIs(result["manager_request_enabled"], enabled is True)
                    row = next(s for s in (await list_services(session=session))["services"] if s["id"] == result["id"])
                    self.assertIs(row["manager_request_enabled"], enabled is True)
                    if enabled:
                        user = await session.get(User, self.user_id)
                        with self.assertRaises(HTTPException) as error:
                            await create_order(CreateOrderPayload(service_id=result["id"], timezone="Europe/Moscow",
                                age_confirmed=True), self.request, Response(), user, session, "synthetic-chat-consultation-key")
                        self.assertEqual(error.exception.status_code, 409)
                        self.assertIn("менеджером", error.exception.detail)
            finally:
                await session.rollback()
                if created:
                    await session.execute(delete(ServiceVersion).where(ServiceVersion.service_id.in_(created)))
                    await session.execute(delete(Service).where(Service.id.in_(created)))
                    await session.commit()
