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
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

from tests.habit_browser_seed import client_name, client_tid, database_url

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


def run_flow(browser, engine, width):
    name = client_name(engine, width)
    tag = 1 + WIDTHS.index(width) + (10 if engine == "webkit" else 0)
    # Distinct synthetic client addresses keep independent sessions below the real auth rate limit.
    context, client = make_context(browser, width, client_tid(engine, width), name, tag)
    admin_context, admin = make_context(browser, width, 123456, "Habit QA Admin", tag + 30)
    own_name, doctor_name = f"Walk {engine} {width}", f"Water {engine} {width}"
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
        client.get_by_role("button", name="Статистика", exact=True).click()
        client.get_by_role("button", name="30 дней", exact=True).click()
        client.get_by_role("button", name="Весь период", exact=True).click()
        expect(client.get_by_text("Активность", exact=True)).to_be_visible()
        geometry(client)
        capture(client, engine, width, "client-stats")
        client.get_by_role("button", name="Все привычки", exact=True).click()
        client.get_by_role("button", name="История", exact=True).click()
        expect(client.get_by_role("dialog")).to_be_visible()
        client.get_by_role("button", name="Закрыть", exact=True).click()

        admin.goto(BASE + "/miniapp/", wait_until="domcontentloaded")
        admin.get_by_role("link", name="Админка").click()
        expect(admin.locator("[data-page-title]")).to_be_visible()
        if width < 600:
            admin.locator("[data-sidebar-toggle]").click()
        admin.locator('[data-console-view="habits"]').click()
        search = admin.locator("[data-habit-client-search]")
        search.get_by_label("Поиск клиента").fill(name)
        search.get_by_role("button", name="Найти").click()
        card = admin.locator("[data-habit-client-list] .habit-card").filter(has_text=name)
        expect(card).to_be_visible()
        geometry(admin)
        capture(admin, engine, width, "admin-clients")
        card.get_by_role("button", name="Открыть трекер").click()
        tracker = admin.locator("[data-habit-client-detail]")
        expect(tracker.get_by_text(own_name, exact=True)).to_be_visible()
        tracker.get_by_role("button", name="Назначить привычку").click()
        dialog = admin.get_by_role("dialog")
        dialog.get_by_label("Название", exact=True).fill(doctor_name)
        dialog.get_by_label("Периодичность").select_option("interval")
        dialog.get_by_label("Интервал в днях").fill("2")
        geometry(admin)
        capture(admin, engine, width, "admin-assign")
        dialog.get_by_role("button", name="Сохранить", exact=True).click()
        expect(tracker.get_by_text(doctor_name, exact=True)).to_be_visible()
        tracker.get_by_role("button", name="Статистика", exact=True).click()
        expect(tracker.get_by_text("Активность", exact=True)).to_be_visible()
        geometry(admin)
        capture(admin, engine, width, "admin-stats")
        client.reload(wait_until="domcontentloaded")
        client.get_by_role("button", name="Привычки", exact=True).click()
        expect(client.get_by_text(doctor_name, exact=True)).to_be_visible()
        client.get_by_role("button", name="Выполнить: " + doctor_name).click()
        expect(client.get_by_role("button", name="Отменить отметку: " + doctor_name)).to_be_visible()
        client.get_by_role("button", name="Все привычки", exact=True).click()
        doctor_card = client.locator(".habit-card").filter(has_text=doctor_name)
        expect(doctor_card.get_by_role("button", name="Изменить")).to_have_count(0)
        expect(doctor_card.get_by_role("button", name="Архивировать")).to_have_count(0)
        own_card = client.locator(".habit-card").filter(has_text=own_name)
        own_card.get_by_role("button", name="Изменить").click()
        dialog = client.get_by_role("dialog")
        dialog.get_by_label("Название", exact=True).fill(own_name + " edited")
        dialog.get_by_role("button", name="Сохранить", exact=True).click()
        edited = client.locator(".habit-card").filter(has_text=own_name + " edited")
        expect(edited).to_be_visible()
        edited.get_by_role("button", name="Архивировать").click()
        client.get_by_role("dialog").get_by_role("button", name="Архивировать").click()
        expect(edited).to_contain_text("В архиве")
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
