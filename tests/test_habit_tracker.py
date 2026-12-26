from __future__ import annotations

import asyncio
import os
import unittest
import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

import asyncpg
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from miniapp.api import create_app
from miniapp.config import CoreSettings
from miniapp.habit_service import Frequency, is_scheduled, local_today, statistics
from miniapp.migrate import _dsn, apply_migrations
from tests.test_miniapp_core import signed_init_data


def schedule(kind="daily", start=date(2026, 1, 5), **kwargs):
    return SimpleNamespace(frequency=kind, start_date=start, end_date=kwargs.get("end"),
                           weekdays=kwargs.get("weekdays", []), interval_days=kwargs.get("interval"),
                           effective_on=kwargs.get("effective", start), revision=kwargs.get("revision", 1), daily_goal=1)


class HabitCalendarTestCase(unittest.TestCase):
    def setUp(self):
        self.habit = SimpleNamespace(id=uuid.uuid4(), name="Walk", archived_on=None)
        self.today = date(2026, 1, 15)

    def test_all_frequencies_and_bounds(self):
        start = date(2026, 1, 5)  # Monday
        cases = [
            (schedule(), [5, 6, 7, 8, 9, 10, 11, 12]),
            (schedule("weekdays", weekdays=[0, 2, 6]), [5, 7, 11, 12]),
            (schedule("interval", interval=3), [5, 8, 11]),
            (schedule("once"), [5]),
            (schedule(end=date(2026, 1, 7)), [5, 6, 7]),
        ]
        for rule, expected in cases:
            with self.subTest(rule=rule.frequency, expected=expected):
                actual = [day for day in range(4, 13)
                          if is_scheduled(self.habit, [rule], date(2026, 1, day))]
                self.assertEqual(actual, expected)

    def test_timezone_at_midnight_and_dst(self):
        instant = datetime(2026, 1, 15, 22, 30, tzinfo=timezone.utc)
        self.assertEqual(local_today("Europe/Moscow", instant), date(2026, 1, 16))
        self.assertEqual(local_today("America/Los_Angeles", instant), date(2026, 1, 16))
        before = datetime(2026, 3, 8, 9, 30, tzinfo=timezone.utc)
        after = datetime(2026, 3, 8, 10, 30, tzinfo=timezone.utc)
        self.assertEqual(local_today("America/Los_Angeles", before), date(2026, 3, 8))
        self.assertEqual(local_today("America/Los_Angeles", after), date(2026, 3, 8))

    def test_scheduled_days_only_and_unfinished_today_not_missed(self):
        rule = schedule("weekdays", weekdays=[0, 2, 3])
        marks = {self.habit.id: {date(2026, 1, 5): True, date(2026, 1, 7): True,
                                 date(2026, 1, 12): True}}
        result = statistics([self.habit], {self.habit.id: [rule]}, marks, self.today, "all")
        self.assertEqual(result["summary"], {"scheduled": 6, "completed": 3, "missed": 2, "performed": 3, "planned": 5,
                                           "percent": 60, "current_streak": 0, "best_streak": 2})
        self.assertEqual([r["date"] for r in result["habits"][0]["history"]],
                         ["2026-01-05", "2026-01-07", "2026-01-08", "2026-01-12", "2026-01-14", "2026-01-15"])
        self.assertTrue(all(r["date"] <= self.today.isoformat() for r in result["activity"]))
        week = statistics([self.habit], {self.habit.id: [rule]}, marks, self.today, "7")
        self.assertEqual(week["summary"]["scheduled"], 3)
        self.assertEqual(week["summary"]["missed"], 1)

    def test_revision_and_archive_preserve_old_schedule(self):
        original = schedule()
        new = schedule("weekdays", weekdays=[0], effective=date(2026, 1, 16), revision=2)
        self.assertTrue(is_scheduled(self.habit, [original, new], self.today))
        self.assertFalse(is_scheduled(self.habit, [original, new], date(2026, 1, 16)))
        self.assertTrue(is_scheduled(self.habit, [original, new], date(2026, 1, 19)))
        self.habit.archived_on = date(2026, 1, 20)
        self.assertTrue(is_scheduled(self.habit, [original, new], date(2026, 1, 19)))
        self.assertFalse(is_scheduled(self.habit, [original, new], date(2026, 1, 26)))

    def test_invalid_recurrence_rejected(self):
        for rule in [
            {"type": "weekdays"}, {"type": "weekdays", "weekdays": [7]},
            {"type": "interval"}, {"type": "interval", "interval_days": 0},
            {"type": "daily", "end_date": "2026-01-04"}, {"type": "unknown"},
        ]:
            with self.subTest(rule=rule), self.assertRaises(ValidationError):
                Frequency(start_date="2026-01-05", **rule)
        self.assertIsNone(Frequency(type="daily", start_date="2026-01-05").end_date)


class HabitPostgresTestCase(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        url = os.getenv("TEST_DATABASE_URL", "").strip()
        parsed = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
        if (os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
                or not parsed.path.startswith("/anar_test_")):
            raise unittest.SkipTest("Set an explicitly isolated local anar_test_* PostgreSQL database")
        cls.database_url = url

    async def asyncSetUp(self):
        await apply_migrations(self.database_url)
        self.connection = await asyncpg.connect(_dsn(self.database_url))
        self.today = date(2026, 1, 15)
        self.clock = patch("miniapp.habits_api.local_today", return_value=self.today)
        self.clock.start()
        self.tids = [uuid.uuid4().int % (2**52) + 1 for _ in range(3)]
        self.ids = []
        self.app = create_app(CoreSettings.load({
            "APP_ENV": "testing", "MINIAPP_DATABASE_URL": self.database_url,
            "TELEGRAM_BOT_TOKEN": "123456:synthetic-habit-tests",
            "ADM_IDS": str(self.tids[2]), "SECRET_KEY": "synthetic-habit-test-secret-32-characters",
        }))
        address = uuid.uuid4().int % 65534 + 1
        peer = (f"198.18.{address // 256}.{address % 256}", 12345)
        self.clients = [AsyncClient(transport=ASGITransport(app=self.app, client=peer), base_url="http://test") for _ in self.tids]
        for client, tid in zip(self.clients, self.tids):
            response = await client.post("/api/miniapp/auth/telegram", json={
                "init_data": signed_init_data("123456:synthetic-habit-tests",
                    auth_date=int(datetime.now(timezone.utc).timestamp()), user_id=tid)})
            self.assertEqual(response.status_code, 200, response.text)
            bootstrap = await client.get("/api/miniapp/bootstrap")
            self.assertEqual(bootstrap.status_code, 200, bootstrap.text)
            self.ids.append(bootstrap.json()["client"]["id"])
        self.client, self.other, self.admin = self.clients
        self.csrf = {"X-CSRF-Token": (await self.admin.get("/api/admin/auth/me")).json()["csrf_token"]}
        self.orders = []
        for uid in self.ids[:2]:
            order_id = uuid.uuid4()
            self.orders.append(order_id)
            await self.connection.execute(
                "INSERT INTO orders(id,client_id,service_id,service_version,payment_state,amount_cents,currency,terms_version,idempotency_key,request_fingerprint) "
                "SELECT $1,$2,id,1,'paid',700000,'RUB','test',$3,$4 FROM services WHERE slug='consultation'",
                order_id, uid, str(order_id), "a" * 64)
            await self.connection.execute(
                "INSERT INTO access_grants(id,order_id,client_id,grant_type,status,starts_at) "
                "VALUES($1,$2,$3,'cabinet','active',now()-interval '1 day')", uuid.uuid4(), order_id, uid)
            program_order, program_id = uuid.uuid4(), uuid.uuid4()
            self.orders.append(program_order)
            await self.connection.execute(
                "INSERT INTO orders(id,client_id,service_id,service_version,amount_cents,currency,terms_version,idempotency_key,request_fingerprint) "
                "SELECT $1,$2,id,current_version,700000,'RUB','test',$3,$4 FROM services WHERE service_type='accompaniment' LIMIT 1",
                program_order, uid, str(program_order), "b" * 64)
            await self.connection.execute(
                "INSERT INTO programs(id,order_id,client_id,status,duration_days,starts_on,ends_on) "
                "VALUES($1,$2,$3,'active',30,current_date-1,current_date+28)", program_id, program_order, uid)
            await self.connection.execute(
                "INSERT INTO program_periods(id,program_id,starts_on,ends_on,amount_cents,payment_status,payment_source,payment_marked_by) "
                "VALUES($1,$2,current_date-1,current_date+28,700000,'paid','manual',$3)", uuid.uuid4(), program_id,
                await self.connection.fetchval("SELECT id FROM admin_users WHERE telegram_user_id=$1", self.tids[2]))
            await self.connection.execute(
                "INSERT INTO access_grants(id,order_id,client_id,grant_type,status,starts_at) "
                "VALUES($1,$2,$3,'accompaniment','active',now()-interval '1 day')", uuid.uuid4(), program_order, uid)

    async def asyncTearDown(self):
        self.clock.stop()
        for client in self.clients:
            await client.aclose()
        await self.app.state.engine.dispose()
        try:
            admin_ids = await self.connection.fetch("SELECT id FROM admin_users WHERE telegram_user_id = ANY($1::bigint[])", self.tids)
            aids = [row["id"] for row in admin_ids]
            await self.connection.execute("DELETE FROM habit_marks WHERE habit_id IN (SELECT id FROM habits WHERE user_id = ANY($1::bigint[]))", self.ids)
            await self.connection.execute("DELETE FROM habit_schedules WHERE habit_id IN (SELECT id FROM habits WHERE user_id = ANY($1::bigint[]))", self.ids)
            await self.connection.execute("DELETE FROM habits WHERE user_id = ANY($1::bigint[])", self.ids)
            await self.connection.execute("DELETE FROM program_periods WHERE program_id IN (SELECT id FROM programs WHERE order_id=ANY($1::uuid[]))", self.orders)
            await self.connection.execute("DELETE FROM program_history WHERE program_id IN (SELECT id FROM programs WHERE order_id=ANY($1::uuid[]))", self.orders)
            await self.connection.execute("DELETE FROM order_history WHERE order_id=ANY($1::uuid[])", self.orders)
            await self.connection.execute("DELETE FROM programs WHERE order_id=ANY($1::uuid[])", self.orders)
            await self.connection.execute("DELETE FROM access_grants WHERE order_id = ANY($1::uuid[])", self.orders)
            await self.connection.execute("DELETE FROM orders WHERE id = ANY($1::uuid[])", self.orders)
            await self.connection.execute("DELETE FROM admin_sessions WHERE admin_id = ANY($1::bigint[])", aids)
            await self.connection.execute("DELETE FROM admin_users WHERE id = ANY($1::bigint[])", aids)
            await self.connection.execute("DELETE FROM init_data_exchanges WHERE user_id = ANY($1::bigint[])", self.ids)
            await self.connection.execute("DELETE FROM user_sessions WHERE user_id = ANY($1::bigint[])", self.ids)
            await self.connection.execute("DELETE FROM users WHERE id = ANY($1::bigint[])", self.ids)
        finally:
            await self.connection.close()

    def payload(self, kind="daily", **frequency):
        return {"request_id": str(uuid.uuid4()), "name": "Walk", "description": "Morning",
                "icon": "walk", "frequency": {"type": kind, "start_date": "2026-01-05", **frequency}}

    async def create(self, client=None, **frequency):
        response = await (client or self.client).post("/api/miniapp/habits", json=self.payload(**frequency))
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    async def test_create_all_recurrences_and_idempotent_concurrent_requests(self):
        for kind, options in [("daily", {}), ("weekdays", {"weekdays": [0, 2]}),
                              ("interval", {"interval_days": 3}), ("once", {})]:
            payload = self.payload(kind, **options)
            responses = await asyncio.gather(*(self.client.post("/api/miniapp/habits", json=payload) for _ in range(3)))
            self.assertTrue(all(r.status_code == 201 for r in responses), [r.text for r in responses])
            self.assertEqual(len({r.json()["id"] for r in responses}), 1)
        result = (await self.client.get("/api/miniapp/habits")).json()
        self.assertEqual(len(result["habits"]), 4)
        self.assertEqual({h["frequency"]["type"] for h in result["habits"]}, {"daily", "weekdays", "interval", "once"})

    async def test_daily_goal_concurrent_marks_and_history(self):
        payload = {**self.payload(), "daily_goal": 3}
        created = await self.client.post("/api/miniapp/habits", json=payload)
        self.assertEqual(created.status_code, 201, created.text)
        habit = created.json()["id"]
        url = f"/api/miniapp/habits/{habit}/marks/2026-01-15"
        results = await asyncio.gather(*(self.client.put(url, json={"delta": 1}) for _ in range(4)))
        self.assertEqual(sorted(r.status_code for r in results), [200, 200, 200, 409])
        self.assertEqual(await self.connection.fetchval("SELECT count FROM habit_marks WHERE habit_id=$1", uuid.UUID(habit)), 3)
        reduced = await self.client.put(url, json={"delta": -1})
        self.assertEqual(reduced.json()["count"], 2)
        self.assertFalse(reduced.json()["completed"])
        fields = {k: v for k, v in payload.items() if k != "request_id"}
        fields["daily_goal"] = 5
        changed = await self.client.patch(f"/api/miniapp/habits/{habit}", json=fields)
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual((await self.client.put(url, json={"delta": 1})).json()["daily_goal"], 3)
        stats = (await self.client.get("/api/miniapp/habits/stats?period=all")).json()
        self.assertTrue(stats["habits"])

    async def test_pending_goal_survives_metadata_edit_and_is_visible_to_both_viewers(self):
        payload = {**self.payload(), "daily_goal": 3}
        response = await self.client.post("/api/miniapp/habits", json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        habit = response.json()["id"]
        mark = await self.client.put(f"/api/miniapp/habits/{habit}/marks/2026-01-15", json={"delta": 1})
        self.assertEqual(mark.status_code, 200, mark.text)
        fields = {key: value for key, value in payload.items() if key != "request_id"}
        fields["daily_goal"] = 5
        changed = await self.client.patch(f"/api/miniapp/habits/{habit}", json=fields)
        self.assertEqual(changed.status_code, 200, changed.text)
        # Older clients may omit the goal when only editing the name.
        fields.pop("daily_goal")
        fields["name"] = "Updated walk"
        changed = await self.client.patch(f"/api/miniapp/habits/{habit}", json=fields)
        self.assertEqual(changed.status_code, 200, changed.text)
        for url, client in (("/api/miniapp/habits", self.client),
                            (f"/api/admin/clients/{self.ids[0]}/habits", self.admin)):
            result = await client.get(url)
            self.assertEqual(result.status_code, 200, result.text)
            item = next(h for h in result.json()["habits"] if h["id"] == habit)
            self.assertEqual(item["daily_goal"], 3)
            self.assertEqual(item["latest_daily_goal"], 5)
            self.assertEqual(item["goal_effective_on"], "2026-01-16")
        tomorrow = (await self.client.get("/api/miniapp/habits?date=2026-01-16")).json()
        self.assertEqual(next(h for h in tomorrow["habits"] if h["id"] == habit)["daily_goal"], 5)

    async def test_reused_request_id_with_different_content_is_rejected(self):
        payload = self.payload()
        first = await self.client.post("/api/miniapp/habits", json=payload)
        self.assertEqual(first.status_code, 201, first.text)
        changed = await self.client.post("/api/miniapp/habits", json={**payload, "name": "Different"})
        self.assertEqual(changed.status_code, 409)
        self.assertEqual(len((await self.client.get("/api/miniapp/habits")).json()["habits"]), 1)

    async def test_unpaid_period_blocks_all_client_habit_operations_without_deleting_history(self):
        habit = await self.create()
        mark_url = f"/api/miniapp/habits/{habit}/marks/2026-01-15"
        self.assertEqual((await self.client.put(mark_url, json={"completed": True})).status_code, 200)
        await self.connection.execute("""UPDATE program_periods SET payment_status='unpaid'
            WHERE program_id IN (SELECT id FROM programs WHERE client_id=$1)""", self.ids[0])
        for response in (
            await self.client.get("/api/miniapp/habits"),
            await self.client.get("/api/miniapp/habits/stats"),
            await self.client.post("/api/miniapp/habits", json=self.payload()),
            await self.client.put(mark_url, json={"completed": False}),
            await self.client.post(f"/api/miniapp/habits/{habit}/archive"),
        ):
            self.assertEqual(response.status_code, 403, response.text)
        admin_data = await self.admin.get(f"/api/admin/clients/{self.ids[0]}/habits")
        self.assertEqual(admin_data.status_code, 200, admin_data.text)
        self.assertEqual(admin_data.json()["habits"][0]["id"], habit)
        self.assertTrue(admin_data.json()["habits"][0]["completed"])
        self.assertEqual((await self.client.get("/api/miniapp/cabinet/profile")).status_code, 200)
        await self.connection.execute("""UPDATE program_periods SET payment_status='paid'
            WHERE program_id IN (SELECT id FROM programs WHERE client_id=$1)""", self.ids[0])
        restored = await self.client.get("/api/miniapp/habits")
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertTrue(restored.json()["habits"][0]["completed"])

    async def test_archive_today_preserves_completion_without_creating_a_miss(self):
        completed = await self.create()
        uncompleted = await self.create()
        mark = await self.client.put(f"/api/miniapp/habits/{completed}/marks/2026-01-15", json={"completed": True})
        self.assertEqual(mark.status_code, 200)
        for habit in (completed, uncompleted):
            self.assertEqual((await self.client.post(f"/api/miniapp/habits/{habit}/archive")).status_code, 200)
        result = (await self.client.get("/api/miniapp/habits/stats?period=all")).json()
        histories = {h["id"]: h["history"] for h in result["habits"]}
        self.assertTrue(any(r["date"] == "2026-01-15" and r["completed"] for r in histories[completed]))
        self.assertNotIn("2026-01-15", {row["date"] for row in histories[uncompleted]})

    async def test_doctor_assignment_marks_access_and_isolation(self):
        own = await self.create()
        url = f"/api/admin/clients/{self.ids[0]}/habits"
        payload = self.payload()
        self.assertEqual((await self.admin.post(url, json=payload)).status_code, 403)
        self.assertEqual((await self.client.get(url)).status_code, 401)
        response = await self.admin.post(url, json=payload, headers=self.csrf)
        self.assertEqual(response.status_code, 201, response.text)
        doctor = response.json()["id"]
        data = (await self.client.get("/api/miniapp/habits")).json()["habits"]
        self.assertEqual({h["source"] for h in data}, {"self", "doctor"})
        self.assertFalse(next(h for h in data if h["id"] == doctor)["can_edit"])
        fields = {k: v for k, v in payload.items() if k != "request_id"}
        self.assertEqual((await self.client.patch(f"/api/miniapp/habits/{doctor}", json=fields)).status_code, 403)
        self.assertEqual((await self.client.post(f"/api/miniapp/habits/{doctor}/archive")).status_code, 403)
        self.assertEqual((await self.admin.patch(f"{url}/{own}", json=fields, headers=self.csrf)).status_code, 403)
        self.assertEqual((await self.other.put(f"/api/miniapp/habits/{doctor}/marks/2026-01-15", json={"completed": True})).status_code, 404)
        self.assertEqual((await self.other.get(f"/api/miniapp/habits/stats?habit_id={doctor}")).status_code, 404)
        mark = f"/api/miniapp/habits/{doctor}/marks/2026-01-15"
        responses = await asyncio.gather(*(self.client.put(mark, json={"completed": True}) for _ in range(4)))
        self.assertTrue(all(r.status_code == 200 for r in responses))
        self.assertEqual(await self.connection.fetchval("SELECT count(*) FROM habit_marks WHERE habit_id=$1", uuid.UUID(doctor)), 1)
        admin_data = (await self.admin.get(url)).json()["habits"]
        self.assertTrue(next(h for h in admin_data if h["id"] == doctor)["completed"])
        self.assertEqual((await self.client.put(mark, json={"completed": False})).status_code, 200)
        self.assertFalse(next(h for h in (await self.admin.get(url)).json()["habits"] if h["id"] == doctor)["completed"])
        self.assertIn((await self.admin.put(f"{url}/{doctor}/marks/2026-01-15", json={"completed": True}, headers=self.csrf)).status_code, (404, 405))
        self.assertEqual((await self.client.put(f"/api/miniapp/habits/{doctor}/marks/2026-01-16", json={"completed": True})).status_code, 400)

    async def test_edit_archive_and_persistence_preserve_history(self):
        habit = await self.create()
        mark = f"/api/miniapp/habits/{habit}/marks/2026-01-14"
        self.assertEqual((await self.client.put(mark, json={"completed": True})).status_code, 200)
        fields = self.payload("weekdays", weekdays=[0])
        fields.pop("request_id")
        response = await self.client.patch(f"/api/miniapp/habits/{habit}", json=fields)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue((await self.client.get("/api/miniapp/habits?date=2026-01-15")).json()["habits"][0]["scheduled"])
        self.assertFalse((await self.client.get("/api/miniapp/habits?date=2026-01-16")).json()["habits"][0]["scheduled"])
        self.assertEqual((await self.client.post(f"/api/miniapp/habits/{habit}/archive")).status_code, 200)
        self.assertEqual((await self.client.patch(f"/api/miniapp/habits/{habit}", json=fields)).status_code, 409)
        restarted = create_app(self.app.state.settings)
        try:
            async with AsyncClient(transport=ASGITransport(app=restarted), base_url="http://test", cookies=self.client.cookies) as client:
                data = (await client.get("/api/miniapp/habits/stats?period=all")).json()
                self.assertTrue(any(r["date"] == "2026-01-14" and r["completed"] for r in data["habits"][0]["history"]))
                self.assertTrue((await client.get("/api/miniapp/habits")).json()["habits"][0]["archived"])
        finally:
            await restarted.state.engine.dispose()
        self.assertEqual(await self.connection.fetchval("SELECT count(*) FROM habit_schedules WHERE habit_id=$1", uuid.UUID(habit)), 2)


if __name__ == "__main__":
    unittest.main()
