"""Real Chromium/WebKit habit flows against the synthetic, isolated browser database.

Run after migrations and tests.habit_browser_seed, with BROWSER_TEST_URL pointing
to the local API and ANAR_TEST_DATABASE_ISOLATED=1. Telegram SDK is simulated.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo

from playwright.sync_api import expect, sync_playwright

from tests.habit_browser_seed import client_name, client_tid, database_url
from tests.browser_telegram_mock import use_mock_telegram_sdk

WIDTHS = (320, 360, 375, 390, 414, 430, 1440)
TOKEN = "123456:synthetic-habit-browser"
BASE = os.environ.get("BROWSER_TEST_URL", "")
OUTPUT = Path(os.environ.get("BROWSER_TEST_OUTPUT", "docs/qa/habit-tracker"))


def telegram_script(tid, name):
    fields = {"auth_date": str(int(time.time())), "query_id": f"habit-qa-{uuid.uuid4().hex}",
              "user": json.dumps({"id": tid, "first_name": name}, separators=(",", ":"))}
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return """(() => {
      const events = {};
      const app = {
        platform: innerWidth < 600 ? 'ios' : 'tdesktop',
        initData: %s, isFullscreen: false,
        safeAreaInset: {top: 47, bottom: 20, left: 0, right: 0},
        contentSafeAreaInset: {top: 48, bottom: 0, left: 0, right: 0},
        get viewportHeight() {return innerHeight}, get viewportStableHeight() {return innerHeight},
        onEvent(name, fn) {(events[name] ||= []).push(fn)}, ready() {}, expand() {},
        requestFullscreen() {this.isFullscreen = true; for (const fn of events.fullscreenChanged || []) fn()},
        setHeaderColor() {}, setBackgroundColor() {}, setBottomBarColor() {}
      };
      window.Telegram = {WebApp: app};
    })();""" % json.dumps(urlencode(fields))


def make_context(browser, width, tid, name, address_tag=1):
    mobile = width < 600
    context = browser.new_context(viewport={"width": width, "height": 844 if mobile else 900},
                                  is_mobile=mobile, has_touch=mobile, device_scale_factor=1,
                                  extra_http_headers={"X-Forwarded-For": f"198.18.0.{address_tag}"})
    context.add_init_script(telegram_script(tid, name))
    use_mock_telegram_sdk(context)
    context.route("https://**/*", lambda route: route.abort())
    page = context.new_page()
    page.set_default_timeout(25000)
    return context, page


def geometry(page):
    result = page.evaluate("""() => ({
      width: document.documentElement.clientWidth,
      scroll: document.documentElement.scrollWidth,
      dialog: (() => { const el = document.querySelector('dialog[open]'); if (!el) return null;
        const r = el.getBoundingClientRect(); return {left:r.left, right:r.right, top:r.top, bottom:r.bottom}; })(),
      height: innerHeight
    })""")
    assert result["scroll"] <= result["width"], result
    if result["dialog"]:
        box = result["dialog"]
        assert box["left"] >= -1 and box["right"] <= result["width"] + 1, result
        assert box["top"] >= 0 and box["bottom"] <= result["height"] + 1, result


def capture(page, engine, width, name):
    if width not in (390, 1440):
        return
    expect(page.locator("[data-request-overlay], [data-initial-loader], [data-dna-loading]")).to_have_count(0)
    folder = OUTPUT / engine
    folder.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(folder / f"{name}-{width}.png"), animations="disabled")


def check_date_recovery(client, own_name, engine, width):
    # Reject the actual next-week request. The old day's cards must disappear.
    client.route("**/api/miniapp/habits?date=*", lambda route: route.fulfill(
        status=503, json={"detail": "Не удалось загрузить дату"}))
    client.get_by_role("button", name="Следующая неделя").click()
    expect(client.get_by_role("alert")).to_contain_text("Не удалось загрузить дату")
    expect(client.locator(".habit-check")).to_have_count(0)
    expect(client.get_by_text(own_name, exact=True)).to_have_count(0)
    capture(client, engine, width, "client-date-error")
    client.unroute("**/api/miniapp/habits?date=*")
    client.get_by_role("button", name="Повторить").click()
    expect(client.get_by_text(own_name, exact=True)).to_be_visible()
    with client.expect_request(lambda request: urlsplit(request.url).path == "/api/miniapp/habits"
                               and not urlsplit(request.url).query):
        client.get_by_role("button", name="Сегодня").click()
    expect(client.locator('.habit-week__day[aria-current="date"][aria-pressed="true"]')).to_have_count(1)
    expect(client.get_by_text(own_name, exact=True)).to_be_visible()


def check_stats_loader(page):
    # Hold the real request until the statistics loader is observable.
    held = []
    pattern = "**/api/miniapp/habits/stats?period=7"
    page.route(pattern, lambda route: held.append(route))
    page.get_by_role("button", name="Статистика", exact=True).click()
    expect(page.locator('dna-loader[aria-label="Загрузка привычек"]')).to_be_visible()
    assert held, "Statistics request was not intercepted"
    held.pop().continue_()
    expect(page.get_by_text("Активность", exact=True)).to_be_visible()
    page.unroute(pattern)


def run_flow(browser, engine, width):
    name = client_name(engine, width)
    tag = 1 + WIDTHS.index(width) + (10 if engine == "webkit" else 0)
    # Distinct synthetic client addresses keep independent sessions below the real auth rate limit.
    context, client = make_context(browser, width, client_tid(engine, width), name, tag)
    admin_context, admin = make_context(browser, width, 123456, "Habit QA Admin", tag + 30)
    own_name, doctor_name = f"Walk {engine} {width}", f"Water {engine} {width}"
    description = ("Пейте воду небольшими порциями в течение дня. " * 5).strip()
    try:
        client.goto(BASE + "/miniapp/", wait_until="domcontentloaded")
        client.get_by_role("button", name="Привычки", exact=True).click()
        expect(client.get_by_text("Привычек пока нет.", exact=True)).to_be_visible()
        geometry(client)
        capture(client, engine, width, "client-empty")
        client.get_by_role("button", name="Добавить", exact=True).click()
        dialog = client.get_by_role("dialog")
        expect(dialog).to_be_visible()
        geometry(client)
        capture(client, engine, width, "client-form")
        dialog.get_by_label("Название", exact=True).fill(own_name)
        dialog.get_by_label("Описание (необязательно)").fill("Прогулка после завтрака")
        dialog.get_by_role("button", name="Дата начала", exact=True).click()
        picker = client.get_by_role("dialog").last
        expect(picker.get_by_role("heading", name="Выберите дату")).to_be_visible()
        picker.locator('button[aria-pressed="true"]').click()
        dialog.get_by_label("Периодичность").select_option("weekdays")
        dialog.get_by_role("button", name="Пн", exact=True).click()
        dialog.get_by_label("Периодичность").select_option("daily")
        dialog.get_by_role("button", name="Сохранить", exact=True).click()
        expect(dialog).not_to_be_visible()
        expect(client.get_by_text(own_name, exact=True)).to_be_visible()
        if width == 390:
            check_date_recovery(client, own_name, engine, width)
        client.get_by_role("button", name="Выполнить: " + own_name).click()
        expect(client.get_by_role("button", name="Отменить отметку: " + own_name)).to_be_visible()
        expect(client.get_by_text("Все привычки выполнены", exact=True)).to_be_visible()
        geometry(client)
        capture(client, engine, width, "client-tracker")
        client.get_by_role("button", name="Отменить отметку: " + own_name).click()
        expect(client.get_by_role("button", name="Выполнить: " + own_name)).to_be_visible()
        # An unsuccessful write must restore the previous state and show an error.
        client.route("**/api/miniapp/habits/*/marks/*", lambda route: route.fulfill(status=503, json={"detail": "Тестовая ошибка"}))
        client.get_by_role("button", name="Выполнить: " + own_name).click()
        expect(client.get_by_role("alert")).to_contain_text("Тестовая ошибка")
        expect(client.get_by_role("button", name="Выполнить: " + own_name)).to_be_visible()
        client.unroute("**/api/miniapp/habits/*/marks/*")
        if width == 390:
            check_stats_loader(client)
        else:
            client.get_by_role("button", name="Статистика", exact=True).click()
        client.get_by_role("button", name="30 дней", exact=True).click()
        client.get_by_role("button", name="Весь период", exact=True).click()
        expect(client.get_by_text("Активность", exact=True)).to_be_visible()
        geometry(client)
        capture(client, engine, width, "client-stats")
        client.get_by_role("button", name="Все привычки", exact=True).click()
        # The card has no history button; history remains available in statistics.
        expect(client.get_by_role("button", name="История", exact=True)).to_have_count(0)
        client.get_by_role("button", name="По дням", exact=True).click()
        with client.expect_response(lambda response: "/marks/" in response.url and response.request.method == "PUT") as mark:
            client.get_by_role("button", name="Выполнить: " + own_name).click()
        assert mark.value.ok
        expect(client.locator(".screen-reveal-item, .screen-reveal-particles")).to_have_count(0)
        client.get_by_role("button", name="Все привычки", exact=True).click()

        admin.goto(BASE + "/miniapp/", wait_until="domcontentloaded")
        admin.get_by_role("link", name="Админка").click()
        expect(admin.locator("[data-page-title]")).to_be_visible()
        if width < 600:
            admin.locator("[data-sidebar-toggle]").click()
        admin.locator('[data-console-view="habits"]').click()
        search = admin.locator("[data-habit-client-search]")
        search.get_by_label("Поиск клиента").fill(name)
        if width == 390:
            held = []
            admin.route("**/api/admin/habits/clients?*", lambda route: held.append(route))
            search.get_by_role("button", name="Найти").click()
            expect(admin.locator('dna-loader[aria-label="Загрузка списка клиентов"]')).to_be_visible()
            assert held, "Client list request was not intercepted"
            held.pop().continue_()
            admin.unroute("**/api/admin/habits/clients?*")
        else:
            with admin.expect_response(lambda response: "/api/admin/habits/clients?" in response.url) as search_response:
                search.get_by_role("button", name="Найти").click()
            assert search_response.value.ok, search_response.value.status
            assert any(item["name"] == name for item in search_response.value.json()["clients"]), (
                search_response.value.url, search_response.value.json())
        card = admin.locator("[data-habit-client-list] .habit-card").filter(has_text=name)
        expect(card).to_be_visible()
        if width == 390:
            expect(card).to_contain_text("За 7 дней: 100% · За 30 дней: 100%")
        geometry(admin)
        capture(admin, engine, width, "admin-clients")
        card.get_by_role("button", name="Открыть трекер").click()
        tracker = admin.locator("[data-habit-client-detail]")
        expect(tracker.get_by_text(own_name, exact=True)).to_be_visible()
        tracker.get_by_role("button", name="Назначить привычку").click()
        dialog = admin.get_by_role("dialog")
        dialog.get_by_label("Название", exact=True).fill(doctor_name)
        dialog.get_by_label("Описание (необязательно)").fill(description)
        dialog.get_by_label("Периодичность").select_option("interval")
        dialog.get_by_label("Интервал в днях").fill("1" if width == 390 else "2")
        if width == 390:
            today = datetime.now(ZoneInfo("Europe/Moscow")).date()
            yesterday = today - timedelta(days=1)
            dialog.get_by_role("button", name="Дата начала", exact=True).click()
            picker = admin.get_by_role("dialog").last
            if (yesterday.year, yesterday.month) != (today.year, today.month):
                picker.get_by_role("button", name="Предыдущий месяц").click()
            picker.locator(".habit-day-choice").nth(yesterday.day - 1).click()
        geometry(admin)
        capture(admin, engine, width, "admin-assign")
        dialog.get_by_role("button", name="Сохранить", exact=True).click()
        expect(tracker.get_by_text(doctor_name, exact=True)).to_be_visible()
        expect(card).to_contain_text("Активных: 2 · Назначено специалистом: 1")
        if width == 390:
            expect(card).to_contain_text("За 7 дней: 50% · За 30 дней: 50%")
            tracker.get_by_label("Источник").select_option("doctor")
            tracker.get_by_label("Статус").select_option("active")
            doctor_card = tracker.locator(".habit-card").filter(has_text=doctor_name)
            doctor_card.get_by_role("button", name="Изменить").click()
            edit_dialog = admin.get_by_role("dialog")
            edit_dialog.get_by_label("Описание (необязательно)").fill(description + " Уточнение.")
            edit_dialog.get_by_role("button", name="Сохранить", exact=True).click()
            expect(edit_dialog).not_to_be_visible()
            expect(tracker.get_by_label("Источник")).to_have_value("doctor")
            expect(tracker.get_by_label("Статус")).to_have_value("active")
            expect(doctor_card).to_contain_text("Уточнение.")
            expect(card).to_contain_text("Активных: 2 · Назначено специалистом: 1")
        tracker.get_by_role("button", name="Статистика", exact=True).click()
        expect(tracker.get_by_text("Активность", exact=True)).to_be_visible()
        geometry(admin)
        capture(admin, engine, width, "admin-stats")
        client.reload(wait_until="domcontentloaded")
        client.get_by_role("button", name="Привычки", exact=True).click()
        expect(client.get_by_text(doctor_name, exact=True)).to_be_visible()
        doctor_card = client.locator(".habit-card").filter(has_text=doctor_name)
        expect(doctor_card).to_contain_text("Назначено специалистом")
        if width == 390:
            doctor_card.get_by_text("Читать полностью", exact=True).click()
            expect(doctor_card.get_by_text("Свернуть", exact=True)).to_be_visible()
            expect(doctor_card.locator("details p")).to_be_visible()
            expect(doctor_card.locator("details p")).to_contain_text("Уточнение.")
            capture(client, engine, width, "client-assigned-description")
            doctor_card.get_by_text("Свернуть", exact=True).click()
            expect(doctor_card.locator("details p")).not_to_be_visible()
            expect(doctor_card.get_by_text("Читать полностью", exact=True)).to_be_visible()
        client.get_by_role("button", name="Выполнить: " + doctor_name).click()
        expect(client.get_by_role("button", name="Отменить отметку: " + doctor_name)).to_be_visible()
        client.get_by_role("button", name="Все привычки", exact=True).click()
        doctor_card = client.locator(".habit-card").filter(has_text=doctor_name)
        expect(doctor_card.get_by_role("button", name="Изменить привычку", exact=False)).to_have_count(0)
        expect(doctor_card.get_by_role("button", name="Удалить привычку", exact=False)).to_have_count(0)
        own_card = client.locator(".habit-card").filter(has_text=own_name)
        own_card.get_by_role("button", name="Изменить привычку", exact=False).click()
        dialog = client.get_by_role("dialog")
        dialog.get_by_label("Название", exact=True).fill(own_name + " edited")
        dialog.get_by_role("button", name="Сохранить", exact=True).click()
        edited = client.locator(".habit-card").filter(has_text=own_name + " edited")
        expect(edited).to_be_visible()
        edited.get_by_role("button", name="Удалить привычку", exact=False).click()
        confirmation = client.get_by_role("dialog", name="Удалить привычку?")
        expect(confirmation).to_be_visible()
        confirmation.get_by_role("button", name="Отмена").click()
        expect(edited).to_be_visible()
        edited.get_by_role("button", name="Удалить привычку", exact=False).click()
        with client.expect_response(lambda response: response.url.endswith("/archive") and response.request.method == "POST") as archive:
            client.get_by_role("dialog", name="Удалить привычку?").get_by_role("button", name="Удалить", exact=True).click()
        assert archive.value.ok
        expect(edited).to_have_count(0)
        client.get_by_role("button", name="Статистика", exact=True).click()
        client.get_by_role("button", name="Весь период", exact=True).click()
        history = client.locator("details.habit-history").filter(has_text=own_name + " edited")
        expect(history).to_be_visible()
        history.locator("summary").click()
        expect(history.get_by_text("Выполнено", exact=True).first).to_be_visible()
        client.get_by_role("button", name="Все привычки", exact=True).click()
        expect(client.locator(".habit-card").filter(has_text=own_name + " edited")).to_have_count(0)
        if width == 390:
            tracker.get_by_role("button", name="Привычки", exact=True).click()
            doctor_card = tracker.locator(".habit-card").filter(has_text=doctor_name)
            doctor_card.get_by_role("button", name="Архивировать").click()
            admin.get_by_role("dialog").get_by_role("button", name="Архивировать").click()
            expect(tracker.get_by_label("Источник")).to_have_value("doctor")
            expect(tracker.get_by_label("Статус")).to_have_value("active")
            expect(card).to_contain_text("Активных: 0 · Назначено специалистом: 0")
            expect(tracker.get_by_text(doctor_name, exact=True)).to_have_count(0)
    finally:
        context.close()
        admin_context.close()


def main():
    database_url()
    parsed = urlsplit(BASE)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.port != 18489:
        raise RuntimeError("Use the local QA server at http://127.0.0.1:18489")
    with sync_playwright() as playwright:
        for engine in ("chromium", "webkit"):
            browser = getattr(playwright, engine).launch()
            try:
                for width in WIDTHS:
                    print(f"{engine}: {width}px", flush=True)
                    run_flow(browser, engine, width)
            finally:
                browser.close()
    print(f"Habit browser checks passed. Screenshots: {OUTPUT}")


if __name__ == "__main__":
    main()
