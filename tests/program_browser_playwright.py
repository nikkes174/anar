"""Browser acceptance for accompaniment management on a dedicated local QA database.

Set MINIAPP_DATABASE_URL to an empty anar_test_programs_browser database,
ANAR_TEST_DATABASE_ISOLATED=1 and BROWSER_TEST_URL to the local test API.
The API must use the synthetic token and ADM_IDS=123456.
"""
from __future__ import annotations

import asyncio
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import asyncpg
from playwright.sync_api import expect, sync_playwright

from tests.browser_playwright import telegram_script
from tests.browser_telegram_mock import use_mock_telegram_sdk


def database_url() -> str:
    url = os.environ.get("MINIAPP_DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://", 1)
    parsed = urlsplit(url)
    if (os.environ.get("ANAR_TEST_DATABASE_ISOLATED") != "1"
            or parsed.hostname != "127.0.0.1" or not re.fullmatch(r"/anar_test_programs_browser(?:_v\d+)?", parsed.path)):
        raise RuntimeError("Нужна отдельная локальная БД anar_test_programs_browser")
    return url


async def seed() -> None:
    connection = await asyncpg.connect(database_url())
    try:
        async with connection.transaction():
            if await connection.fetchval("SELECT count(*) FROM users"):
                raise RuntimeError("Для браузерной проверки нужна пустая тестовая БД")
            service = await connection.fetchrow("SELECT id,current_version FROM services WHERE service_type='accompaniment' LIMIT 1")
            for index, name in enumerate(("QA Chromium 390", "QA Chromium 1440", "QA WebKit 390", "QA WebKit 1440")):
                user_id = await connection.fetchval(
                    "INSERT INTO users(telegram_user_id,first_name,timezone) VALUES($1,$2,'Europe/Moscow') RETURNING id",
                    900001 + index, name)
                order_id, program_id = uuid.uuid4(), uuid.uuid4()
                await connection.execute(
                    """INSERT INTO orders(id,client_id,service_id,service_version,service_state,amount_cents,currency,
                       terms_version,idempotency_key,request_fingerprint)
                       VALUES($1,$2,$3,$4,'awaiting_start',123450,'RUB','qa',$5,$6)""",
                    order_id, user_id, service["id"], service["current_version"], str(order_id), "a" * 64)
                await connection.execute(
                    "INSERT INTO programs(id,order_id,client_id,status,duration_days) VALUES($1,$2,$3,'awaiting_start',30)",
                    program_id, order_id, user_id)
    finally:
        await connection.close()


async def verify(name: str) -> None:
    connection = await asyncpg.connect(database_url())
    try:
        row = await connection.fetchrow(
            """SELECT p.status,p.duration_days,count(pp.id) AS periods
               FROM programs p JOIN users u ON u.id=p.client_id
               LEFT JOIN program_periods pp ON pp.program_id=p.id
               WHERE u.first_name=$1 GROUP BY p.id""", name)
        assert row and row["status"] == "active" and row["periods"] == 3, row
    finally:
        await connection.close()


def run() -> None:
    base = os.environ.get("BROWSER_TEST_URL", "")
    parsed = urlsplit(base)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1":
        raise RuntimeError("Нужен локальный тестовый API")
    database_url()
    if os.environ.get("BROWSER_TEST_REUSE_SEED") != "1":
        asyncio.run(seed())
    with sync_playwright() as playwright:
        for engine in os.environ.get("BROWSER_TEST_ENGINES", "chromium,webkit").split(","):
            executable = os.environ.get(f"BROWSER_TEST_{engine.upper()}_EXECUTABLE")
            options = {"executable_path": executable} if executable else {}
            browser = getattr(playwright, engine).launch(**options)
            try:
                for width in (390, 1440):
                    mobile = width < 600
                    name = f"QA {'Chromium' if engine == 'chromium' else 'WebKit'} {width}"
                    context = browser.new_context(viewport={"width": width, "height": 844 if mobile else 900},
                                                  is_mobile=mobile, has_touch=mobile)
                    context.add_init_script(telegram_script())
                    use_mock_telegram_sdk(context)
                    context.route("https://**/*", lambda route: route.abort())
                    page = context.new_page()
                    page.set_default_timeout(15000)
                    try:
                        page.goto(base + "/miniapp/")
                        page.locator('a[href="/admin/"]').click()
                        if mobile:
                            page.locator("[data-sidebar-toggle]").click()
                        page.locator('[data-console-view="programs"]').click()
                        page.locator('[data-program-tab="awaiting_start"]').click()
                        card = page.locator(".admin-program-card").filter(has_text=name)
                        expect(card).to_be_visible()
                        card.get_by_role("button", name="Назначить период").click()
                        dialog = page.locator("[data-program-dialog]")
                        dialog.locator('[name="duration_days"]').fill("14")
                        dialog.locator('[name="payment_status"]').select_option("paid")
                        dialog.locator("[data-program-submit]").click()
                        page.locator("[data-confirm-accept]").click()
                        expect(dialog).to_be_hidden()
                        page.locator('[data-program-tab="active"]').click()
                        expect(card).to_be_visible()
                        card.get_by_role("button", name="Продлить ведение", exact=True).click()
                        dialog.locator('[name="duration_days"]').fill("9")
                        dialog.locator("[data-program-submit]").click()
                        page.locator("[data-confirm-accept]").click()
                        expect(dialog).to_be_hidden()
                        card.get_by_text("Другие действия").click()
                        card.get_by_role("button", name="Поставить на паузу").click()
                        with page.expect_response(lambda r: r.url.endswith("/pause") and r.request.method == "POST") as response:
                            page.locator("[data-confirm-accept]").click()
                        assert response.value.ok
                        page.locator('[data-program-tab="paused"]').click()
                        expect(card.locator(".admin-program-badge")).to_have_text("На паузе")
                        card.get_by_text("Другие действия").click()
                        card.get_by_role("button", name="Возобновить").click()
                        with page.expect_response(lambda r: r.url.endswith("/resume") and r.request.method == "POST") as response:
                            page.locator("[data-confirm-accept]").click()
                        assert response.value.ok
                        page.locator('[data-program-tab="active"]').click()
                        expect(card.locator(".admin-program-badge")).to_have_text("Активно")
                        card.get_by_text("Другие действия").click()
                        card.get_by_role("button", name="Завершить").click()
                        with page.expect_response(lambda r: r.url.endswith("/finish") and r.request.method == "POST") as response:
                            page.locator("[data-confirm-accept]").click()
                        assert response.value.ok
                        page.locator('[data-program-tab="archived"]').click()
                        expect(card.locator(".admin-program-badge")).to_have_text("Завершено")
                        card.get_by_role("button", name="Продлить ведение", exact=True).click()
                        dialog.locator("[data-program-submit]").click()
                        page.locator("[data-confirm-accept]").click()
                        expect(dialog).to_be_hidden()
                        with ThreadPoolExecutor(max_workers=1) as pool:
                            pool.submit(asyncio.run, verify(name)).result()
                        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
                        print(f"{engine} {width}px: OK", flush=True)
                    finally:
                        context.close()
            finally:
                browser.close()


if __name__ == "__main__":
    run()
