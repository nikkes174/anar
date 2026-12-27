"""Browser acceptance for intake against an empty, disposable local PostgreSQL database.

Set MINIAPP_DATABASE_URL to anar_test_browser and ANAR_TEST_DATABASE_ISOLATED=1.
Requires Playwright Chromium and WebKit. No Telegram API is contacted.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

import asyncpg
from playwright.sync_api import expect, sync_playwright

from miniapp.migrate import _dsn, apply_migrations
from tests.browser_telegram_mock import use_mock_telegram_sdk

WIDTHS = (320, 375, 390, 430, 1440)
TOKEN = "123456:synthetic-browser-token"
BASE = "http://127.0.0.1:18489"


def database_url() -> str:
    url = _dsn(os.environ.get("MINIAPP_DATABASE_URL", ""))
    parsed = urlsplit(url)
    if (os.environ.get("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.hostname != "127.0.0.1"
            or not parsed.path.startswith("/anar_test_browser")):
        raise RuntimeError("Use an isolated local anar_test_browser database")
    return url


async def seed(url: str) -> None:
    connection = await asyncpg.connect(url)
    try:
        if await connection.fetchval("SELECT (SELECT count(*) FROM users) + (SELECT count(*) FROM availability_slots)"):
            raise RuntimeError("Browser database must be empty")
        await apply_migrations(url)
    except asyncpg.UndefinedTableError:
        await apply_migrations(url)
    finally:
        await connection.close()
    connection = await asyncpg.connect(url)
    try:
        start = (datetime.now(timezone.utc) + timedelta(days=7)).replace(hour=8, minute=0, second=0, microsecond=0)
        await connection.executemany(
            "INSERT INTO availability_slots(starts_at,ends_at,status) VALUES($1,$2,'free')",
            [(start + timedelta(hours=i), start + timedelta(hours=i + 1)) for i in range(24)],
        )
    finally:
        await connection.close()


def telegram_script(telegram_id: int, platform: str) -> str:
    fields = {"auth_date": str(int(time.time())), "query_id": uuid.uuid4().hex,
              "user": json.dumps({"id": telegram_id, "first_name": "Тестовый", "last_name": "Клиент"},
                                 ensure_ascii=False, separators=(",", ":"))}
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return """window.Telegram = {WebApp: {platform: %s, initData: %s,
      safeAreaInset: {top:47,bottom:20,left:0,right:0}, contentSafeAreaInset: {top:48,bottom:0,left:0,right:0},
      viewportHeight: innerHeight, viewportStableHeight: innerHeight, onEvent(){}, ready(){},
      requestFullscreen(){this.isFullscreen=true}, expand(){}, setHeaderColor(){}, setBackgroundColor(){}, setBottomBarColor(){} }};""" % (json.dumps(platform), json.dumps(urlencode(fields)))


async def verify_row(url: str, telegram_id: int, name: str, topic: str) -> None:
    connection = await asyncpg.connect(url)
    try:
        row = await connection.fetchrow(
            "SELECT c.patient_name,c.patient_age,c.patient_weight_kg,c.consultation_topic "
            "FROM consultations c JOIN users u ON u.id=c.client_id WHERE u.telegram_user_id=$1", telegram_id)
        assert row and row["patient_name"] == name and row["patient_age"] == 29
        assert str(row["patient_weight_kg"]) == "72.50" and row["consultation_topic"] == topic.strip()
    finally:
        await connection.close()


def exercise(browser, url: str, engine: str, width: int, telegram_id: int) -> None:
    mobile = width < 600
    context = browser.new_context(viewport={"width": width, "height": 844 if mobile else 900},
                                  is_mobile=mobile, has_touch=mobile)
    try:
        context.add_init_script(telegram_script(telegram_id, ("ios" if engine == "webkit" else "android") if mobile else "tdesktop"))
        use_mock_telegram_sdk(context)
        context.route("https://telegram.org/**", lambda route: route.abort())
        page = context.new_page()
        page.set_default_timeout(15000)
        page.goto(BASE + "/miniapp/", wait_until="domcontentloaded")
        page.get_by_role("button", name="Выбрать услугу: Разовая консультация").click()
        page.locator('.miniapp-calendar[aria-busy="false"]').wait_for()
        if not page.locator(".miniapp-date.is-available").count():
            with page.expect_response(lambda response: "/api/miniapp/availability?" in response.url):
                page.get_by_role("button", name="Следующий месяц").click()
        page.locator(".miniapp-date.is-available").first.click()
        page.locator(".miniapp-slot").first.click()
        page.get_by_role("button", name="Продолжить").click()
        name = f"Пациент {engine} {width}"
        topic = "Длинное описание <img src=x onerror=alert(1)> " + "вопрос " * 150
        expect(page.locator('[name="patient_name"]')).to_have_value("Тестовый Клиент")
        page.locator('[name="patient_name"]').fill(name)
        page.locator('[name="patient_age"]').fill("29")
        page.locator('[name="patient_weight_kg"]').fill("72,5")
        page.locator('[name="consultation_topic"]').fill(topic)
        page.get_by_role("button", name="Назад", exact=True).click()
        page.locator(".miniapp-slot").nth(1).click()
        page.get_by_role("button", name="Продолжить").click()
        expect(page.locator('[name="consultation_topic"]')).to_have_value(topic)
        expect(page.locator('[name="patient_name"]')).to_have_value(name)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator('[name="age_confirmed"]').check()
        page.get_by_role("button", name="Подтвердить запись").click()
        expect(page.get_by_text("Вы успешно записались на консультацию")).to_be_visible()
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(asyncio.run, verify_row(url, telegram_id, name, topic)).result()
        page.locator('a[href="/admin/"]').click()
        page.get_by_role("button", name=name, exact=True).first.click()
        dialog = page.locator("[data-appointment-dialog]")
        expect(dialog).to_be_visible()
        expect(dialog.locator("[data-patient-topic]")).to_have_text(topic.strip())
        expect(dialog.locator("[data-patient-age]")).to_have_text("29 лет")
        expect(dialog.locator("[data-patient-dialog]")).to_be_visible()
        assert dialog.locator("[data-patient-topic] img").count() == 0
        assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        page.get_by_role("button", name="Перенести запись").click()
        select = dialog.locator("select")
        expect(select).to_be_enabled()
        select.select_option(index=1)
        page.get_by_role("button", name="Сохранить перенос").click()
        expect(dialog).not_to_be_visible()
        page.get_by_role("button", name=name, exact=True).first.click()
        expect(dialog).to_be_visible()
        page.get_by_role("button", name="Отменить запись").click()
        page.get_by_role("button", name="Подтвердить отмену").click()
        expect(dialog).not_to_be_visible()
    finally:
        context.close()


def main() -> None:
    url = database_url()
    asyncio.run(seed(url))
    env = os.environ.copy()
    env.update(APP_ENV="testing", MINIAPP_DATABASE_URL=url, TELEGRAM_BOT_TOKEN=TOKEN,
               SECRET_KEY="synthetic-browser-intake-secret", MINIAPP_SESSION_COOKIE_SECURE="false",
               ADM_IDS=",".join(str(710000 + i) for i in range(len(WIDTHS) * 2)))
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "miniapp.api:app", "--host", "127.0.0.1", "--port", "18489"],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError("Test server exited")
            try:
                with urlopen(BASE + "/health/ready", timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.2)
        else:
            raise RuntimeError("Test server did not start")
        with sync_playwright() as playwright:
            for index, engine in enumerate(("chromium", "webkit")):
                if os.environ.get("INTAKE_BROWSER_ENGINE") not in (None, engine):
                    continue
                executable = os.environ.get(f"INTAKE_{engine.upper()}_EXECUTABLE")
                browser = getattr(playwright, engine).launch(executable_path=executable or None)
                try:
                    for offset, width in enumerate(WIDTHS):
                        exercise(browser, url, engine, width, 710000 + index * len(WIDTHS) + offset)
                finally:
                    browser.close()
                print(f"{engine}: {WIDTHS} passed")
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
