"""Client-only habit UI regression against a disposable, seeded PostgreSQL API.

Run with uv run python -m unittest tests.habit_client_ui_playwright after
tests.habit_browser_seed. No administrator UI or production database is used.
"""
import asyncio
import os
import unittest
import uuid
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import asyncpg
from playwright.sync_api import expect, sync_playwright

from tests.habit_browser_playwright import make_context
from tests.habit_browser_seed import client_name, client_tid, database_url

WIDTHS = (320, 360, 375, 390, 430, 768)


def fixture_width(width):
    return 1440 if width == 768 else width


async def seed_assigned():
    connection = await asyncpg.connect(database_url())
    fixtures = {}
    try:
        async with connection.transaction():
            admin = await connection.fetchval("SELECT id FROM admin_users WHERE telegram_user_id=123456")
            if admin is None:
                raise RuntimeError("Run tests.habit_browser_seed on the disposable database first")
            today = await connection.fetchval("SELECT (now() AT TIME ZONE 'Europe/Moscow')::date")
            for engine in ("chromium", "webkit"):
                for width in WIDTHS:
                    tid = client_tid(engine, fixture_width(width))
                    user = await connection.fetchval("SELECT id FROM users WHERE telegram_user_id=$1", tid)
                    if user is None:
                        raise RuntimeError(f"Missing synthetic user for {engine} {width}")
                    habit_id = uuid.uuid4()
                    name = "Назначенная " + uuid.uuid4().hex[:10]
                    await connection.execute("""INSERT INTO habits(id,user_id,request_id,request_fingerprint,source,
                        created_by_admin_id,name,description,icon) VALUES($1,$2,$3,$4,'doctor',$5,$6,$7,'water')""",
                        habit_id, user, uuid.uuid4(), "a" * 64, admin, name, "Описание назначенной привычки")
                    await connection.execute("""INSERT INTO habit_schedules(id,habit_id,revision,effective_on,frequency,
                        start_date,daily_goal) VALUES($1,$2,1,$3,'daily',$3,1)""", uuid.uuid4(), habit_id, today)
                    fixtures[engine, width] = (tid, user, name)
        return fixtures
    finally:
        await connection.close()


async def check_archive(user, name):
    connection = await asyncpg.connect(database_url())
    try:
        row = await connection.fetchrow("""SELECT h.archived_on, EXISTS(SELECT 1 FROM habit_marks m
            WHERE m.habit_id=h.id AND m.completed) AS completed FROM habits h WHERE h.user_id=$1 AND h.name=$2""",
            user, name)
        assert row and row["archived_on"] and row["completed"], "Archive must retain the completed mark"
    finally:
        await connection.close()


class HabitClientUiBrowserTests(unittest.TestCase):
    def exercise_archived_progress(self, page, user):
        page.get_by_role("button", name="По дням", exact=True).click()
        for count in (1, 3):
            progress = page.get_by_role("progressbar", name="Выполнение за день")
            expect(progress).to_be_visible()
            baseline = (int(progress.get_attribute("aria-valuenow")), int(progress.get_attribute("aria-valuemax")))
            name = "Прогресс " + uuid.uuid4().hex[:10]
            page.get_by_role("button", name="Все привычки", exact=True).click()
            page.get_by_role("button", name="Добавить", exact=True).click()
            form = page.get_by_role("dialog")
            form.get_by_label("Название", exact=True).fill(name)
            form.get_by_label("Количество выполнений в день", exact=True).fill("3")
            form.get_by_role("button", name="Сохранить", exact=True).click()
            expect(form).not_to_be_visible()
            page.get_by_role("button", name="По дням", exact=True).click()
            for _ in range(count):
                with page.expect_response(lambda r: "/habits?date=" in r.url):
                    page.get_by_role("button", name="Увеличить число выполнений: " + name).click()
            expect(progress).to_be_visible()
            before = (progress.get_attribute("aria-valuenow"), progress.get_attribute("aria-valuemax"))
            self.assertEqual(tuple(map(int, before)), (baseline[0] + count, baseline[1] + 3))
            page.get_by_role("button", name="Все привычки", exact=True).click()
            card = page.locator(".habit-card").filter(has_text=name)
            card.get_by_role("button", name="Удалить привычку", exact=False).click()
            page.get_by_role("dialog").get_by_role("button", name="Удалить", exact=True).click()
            expect(card).to_have_count(0)
            page.get_by_role("button", name="По дням", exact=True).click()
            expect(progress).to_be_visible()
            self.assertEqual(before, (progress.get_attribute("aria-valuenow"), progress.get_attribute("aria-valuemax")))
            expect(page.locator(".habit-card").filter(has_text=name)).to_have_count(0)
            base = page.url.split("/miniapp/")[0]
            today = page.request.get(base + "/api/miniapp/habits").json()["today"]
            tomorrow = (date.fromisoformat(today) + timedelta(days=1)).isoformat()
            future = page.request.get(base + "/api/miniapp/habits?date=" + tomorrow).json()["habits"]
            self.assertFalse(any(h["scheduled"] for h in future if h["name"] == name))
            stats = page.request.get(base + "/api/miniapp/habits/stats?period=7").json()["habits"]
            history = next(h["history"] for h in stats if h["name"] == name)
            self.assertTrue(any(row["date"] == today and row["count"] == count for row in history))
            self.progress_marks.append((user, name, count, date.fromisoformat(today)))

    async def check_archived_progress(self, user, name, count, today):
        connection = await asyncpg.connect(database_url())
        try:
            row = await connection.fetchrow("""SELECT m.count, m.completed, h.archived_on
                FROM habits h JOIN habit_marks m ON m.habit_id=h.id
                WHERE h.user_id=$1 AND h.name=$2 AND m.day=$3::date""", user, name, today)
            self.assertIsNotNone(row)
            self.assertEqual(row["count"], count)
            self.assertEqual(row["completed"], count == 3)
            self.assertIsNotNone(row["archived_on"])
        finally:
            await connection.close()

    def capture(self, page, engine, width, label):
        if width not in (390, 768):
            return
        page.wait_for_function("""() => !document.querySelector('.screen-reveal-item, .screen-reveal-particles')
          && !document.querySelector('.miniapp-bottom-nav').getAnimations().length""")
        directory = Path(os.environ.get("ANAR_UI_QA_DIR", "docs/qa/client-ui-revision")) / engine
        directory.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(directory / f"{width}-habits-{label}.png"))

    def test_client_management_and_history(self):
        base = os.environ.get("BROWSER_TEST_URL", "")
        parsed = urlsplit(base)
        if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.port != 18489:
            self.fail("Use the disposable local API at http://127.0.0.1:18489")
        fixtures = asyncio.run(seed_assigned())
        archived = []
        self.progress_marks = []
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    for width in WIDTHS:
                        with self.subTest(engine=engine, width=width):
                            tid, user, assigned = fixtures[engine, width]
                            archived.append(self.exercise(browser, base, engine, width, tid, user, assigned))
                finally:
                    browser.close()
        for user, own in archived:
            asyncio.run(check_archive(user, own))
        for mark in self.progress_marks:
            asyncio.run(self.check_archived_progress(*mark))

    def exercise(self, browser, base, engine, width, tid, user, assigned):
        name = client_name(engine, fixture_width(width))
        context, page = make_context(browser, width, tid, name, 1 + WIDTHS.index(width))
        own = "Тестовая " + uuid.uuid4().hex[:10]
        try:
            page.goto(base + "/miniapp/", wait_until="domcontentloaded")
            page.get_by_role("button", name="Привычки", exact=True).click()
            expect(page.get_by_text(assigned, exact=True)).to_be_visible()
            page.get_by_role("button", name="Все привычки", exact=True).click()
            assigned_card = page.locator(".habit-card").filter(has_text=assigned)
            expect(assigned_card).to_contain_text("Назначено специалистом")
            expect(assigned_card.get_by_role("button", name="Изменить привычку", exact=False)).to_have_count(0)
            expect(assigned_card.get_by_role("button", name="Удалить привычку", exact=False)).to_have_count(0)
            page.get_by_role("button", name="Добавить", exact=True).click()
            form = page.get_by_role("dialog")
            form.get_by_label("Название", exact=True).fill(own)
            form.get_by_role("button", name="Сохранить", exact=True).click()
            expect(form).not_to_be_visible()
            page.get_by_role("button", name="По дням", exact=True).click()
            with page.expect_response(lambda r: "/marks/" in r.url and r.request.method == "PUT") as mark:
                page.get_by_role("button", name="Выполнить: " + own).click()
            assert mark.value.ok
            page.get_by_role("button", name="Все привычки", exact=True).click()
            card = page.locator(".habit-card").filter(has_text=own)
            card.get_by_role("button", name="Изменить привычку", exact=False).click()
            form = page.get_by_role("dialog")
            form.get_by_label("Описание (необязательно)").fill("Изменённое описание")
            form.get_by_role("button", name="Сохранить", exact=True).click()
            expect(form).not_to_be_visible()
            expect(card).to_contain_text("Изменённое описание")
            self.capture(page, engine, width, "manage")
            card.get_by_role("button", name="Удалить привычку", exact=False).click()
            confirm = page.get_by_role("dialog", name="Удалить привычку?")
            confirm.get_by_role("button", name="Отмена").click()
            expect(card).to_be_visible()
            card.get_by_role("button", name="Удалить привычку", exact=False).click()
            held = []
            refresh_pattern = "**/api/miniapp/habits?date=*"
            if width == 390:
                page.route(refresh_pattern, lambda route: held.append(route))
            with page.expect_response(lambda r: r.url.endswith("/archive") and r.request.method == "POST") as archive:
                confirm.get_by_role("button", name="Удалить", exact=True).click()
            assert archive.value.ok
            expect(card).to_have_count(0)
            if width == 390:
                # Switching to statistics while the archive refresh is pending must
                # never bring the old active list back when that request finishes.
                expect(page.locator('dna-loader[aria-label="Загрузка привычек"]')).to_be_visible()
                assert held, "Archive refresh was not intercepted"
            page.get_by_role("button", name="Статистика", exact=True).click()
            if held:
                expect(page.get_by_text("Активность", exact=True)).to_be_visible()
                held.pop().continue_()
                page.unroute(refresh_pattern)
            page.get_by_role("button", name="Весь период", exact=True).click()
            history = page.locator("details.habit-history").filter(has_text=own)
            expect(history).to_be_visible()
            history.locator("summary").click()
            expect(history.get_by_text("Выполнено", exact=True).first).to_be_visible()
            self.capture(page, engine, width, "history")
            page.get_by_role("button", name="Все привычки", exact=True).click()
            expect(page.locator(".habit-card").filter(has_text=own)).to_have_count(0)
            if width == 390:
                self.exercise_archived_progress(page, user)
        finally:
            context.close()
        return user, own
