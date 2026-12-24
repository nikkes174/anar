"""Playwright acceptance checks for the disposable browser database only.

Run with tests/run_browser_qa.ps1. Browser engines are installed separately with
``uv run playwright install chromium webkit``. No real Telegram connection is used.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo

import asyncpg
from playwright.sync_api import Browser, Page, expect, sync_playwright


BASE = os.environ.get("BROWSER_TEST_URL", "")
DSN = os.environ.get("MINIAPP_DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://", 1)
OUTPUT = Path(os.environ.get("BROWSER_TEST_OUTPUT", "docs/qa/mobile-shell"))
WIDTHS = (320, 360, 375, 390, 414, 430, 768, 1024, 1440, 1920)
SECTIONS = ("overview", "schedule", "appointments", "clients", "orders", "consultations", "services",
            "programs", "materials", "payments", "settings", "analytics", "audit")
CLINIC = ZoneInfo("Europe/Moscow")


def guard_environment() -> None:
    url, db = urlsplit(BASE), urlsplit(DSN)
    if (url.scheme != "http" or url.hostname != "127.0.0.1" or url.port != 18488
            or db.scheme != "postgresql" or db.hostname != "127.0.0.1" or db.port != 55439
            or db.path != "/anar_test_browser" or os.environ.get("ANAR_TEST_DATABASE_ISOLATED") != "1"):
        raise RuntimeError("Browser QA requires the isolated local anar_test_browser database and QA ports")


def telegram_init_data() -> str:
    # Telegram launch data is single-use. Give every browser context its own exchange.
    fields = {"auth_date": str(int(time.time())), "query_id": f"playwright-qa-{uuid.uuid4().hex}",
              "user": json.dumps({"id": 123456, "first_name": "Тест"}, separators=(",", ":"), ensure_ascii=False)}
    secret = hmac.new(b"WebAppData", b"123456:synthetic-browser-token", hashlib.sha256).digest()
    check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def telegram_script() -> str:
    # Emulates SDK geometry/events only. No application DOM is changed.
    return """(() => {
      if (new URLSearchParams(location.search).has('qa-browser')) sessionStorage.setItem('qa-browser', '1');
      if (sessionStorage.getItem('qa-browser') === '1') return;
      const events = {};
      let safe = {top: 0, right: 0, bottom: 0, left: 0};
      let content = {top: 0, right: 0, bottom: 0, left: 0};
      window.__qaTelegram = {events, release() {
        if (innerWidth < 600) {
          safe = {top: 47, right: 0, bottom: 20, left: 0};
          content = {top: 48, right: 0, bottom: 0, left: 0};
        }
        for (const name of ['safeAreaChanged','contentSafeAreaChanged','fullscreenChanged','viewportChanged'])
          for (const fn of events[name] || []) fn();
      }};
      const app = {
        get platform() { return innerWidth < 600 ? 'ios' : 'tdesktop'; },
        initData: %s, get safeAreaInset() { return safe; }, get contentSafeAreaInset() { return content; },
        get viewportHeight() { return innerHeight; }, get viewportStableHeight() { return innerHeight; },
        onEvent(name, fn) { (events[name] ||= []).push(fn); }, ready() {},
        requestFullscreen() {
          this.isFullscreen = true;
        }, expand() {}, setHeaderColor() {}, setBackgroundColor() {}, setBottomBarColor() {}
      };
      window.Telegram = {WebApp: app};
    })();""" % json.dumps(telegram_init_data())


async def db_rows(local: datetime) -> list:
    connection = await asyncpg.connect(DSN)
    try:
        return await connection.fetch(
            "SELECT id, starts_at, ends_at, status FROM availability_slots "
            "WHERE (starts_at AT TIME ZONE 'Europe/Moscow') = $1::timestamp ORDER BY id", local)
    finally:
        await connection.close()


def rows_at(day: str, hour: str) -> list:
    # Playwright's sync API owns an event loop in this thread.
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, db_rows(datetime.fromisoformat(f"{day}T{hour}:00"))).result()


def interact(page: Page, selector: str, *, touch: bool) -> None:
    target = page.locator(selector)
    expect(target).to_be_visible()
    expect(target).to_be_enabled()
    if touch:
        target.tap()
    else:
        target.click()


def geometry(page: Page, mobile: bool, *, admin: bool = True) -> None:
    # Check clipped/overlapping controls in their actual scroll containers, not just document width.
    issues = page.evaluate("""() => {
      const errors = [], width = innerWidth;
      const active = [...document.querySelectorAll('dialog[open]')].at(-1);
      const tg = window.Telegram?.WebApp;
      const mobile = width <= 430;
      const safeTop = mobile ? Number(tg?.safeAreaInset?.top || 0) + Number(tg?.contentSafeAreaInset?.top || 0) : 0;
      const safeBottom = mobile ? innerHeight - Number(tg?.safeAreaInset?.bottom || 0) - Number(tg?.contentSafeAreaInset?.bottom || 0) : innerHeight;
      const controls = document.querySelectorAll('button, input:not([type=checkbox]), select, textarea, a[href]');
      for (const e of controls) {
        if (active && !active.contains(e)) continue;
        const r = e.getBoundingClientRect(), style = getComputedStyle(e);
        if (!r.width || !r.height || style.visibility === 'hidden' || style.display === 'none' ||
            r.right <= 0 || r.left >= width || r.bottom <= 0 || r.top >= innerHeight) continue;
        const name = e.getAttribute('data-testid') || e.getAttribute('aria-label') || e.textContent.trim().slice(0, 35) || e.tagName;
        if (r.left < -1 || r.right > width + 1) errors.push(name + ': viewport horizontal ' + JSON.stringify([r.left,r.right]));
        let p = e.parentElement, clipTop = safeTop, clipBottom = safeBottom;
        while (p && p !== document.body) {
          const ps = getComputedStyle(p), pr = p.getBoundingClientRect();
          if (/(hidden|clip|auto|scroll)/.test(ps.overflowX) && pr.width &&
              (r.left < pr.left - 1 || r.right > pr.right + 1)) {
            errors.push(name + ': clipped horizontally by ' + p.className); break;
          }
          if (/(hidden|clip|auto|scroll)/.test(ps.overflowY) && pr.height) {
            clipTop = Math.max(clipTop, pr.top); clipBottom = Math.min(clipBottom, pr.bottom);
          }
          p = p.parentElement;
        }
        const x = r.left + r.width / 2, y = r.top + r.height / 2;
        if (!e.matches(':disabled,[aria-disabled=true]') && x >= 0 && x < width && y >= clipTop && y < clipBottom) {
          const hit = document.elementFromPoint(x, y);
          if (hit && hit !== e && !e.contains(hit)) errors.push(name + ': covered by ' + hit.tagName + '.' + hit.className);
          if (mobile && e.matches('button,select,input,textarea') && (r.width < 43.5 || r.height < 43.5))
            errors.push(name + ': touch target ' + JSON.stringify([r.width,r.height]));
        }
      }
      return errors.slice(0, 12);
    }""")
    if issues:
        raise AssertionError(f"Horizontal control overflow: {issues}")
    if mobile and admin:
        top = page.locator(".admin-topbar").bounding_box()
        if top and top["y"] < 94:
            raise AssertionError(f"Header overlaps Telegram controls: {top}")
    dialog = page.locator("dialog[open]").last
    if dialog.count():
        box = dialog.bounding_box()
        if not box or (mobile and box["y"] < 94) or box["y"] + box["height"] > page.viewport_size["height"] + 1:
            raise AssertionError(f"Dialog outside safe viewport: {box}")
        body = dialog.locator("[data-dialog-body]")
        actions = dialog.locator("[data-dialog-actions]")
        if body.count() and actions.count():
            b, a = body.bounding_box(), actions.bounding_box()
            if b and a and b["y"] + b["height"] > a["y"] + 1:
                raise AssertionError(f"Dialog body overlaps actions: {b}, {a}")


def open_calendar(page: Page, selector: str, days: list[str], *, touch: bool) -> None:
    interact(page, selector, touch=touch)
    calendar = page.locator("[data-calendar-dialog]")
    expect(calendar).to_be_visible()
    for day in days:
        target = calendar.locator(f'[data-calendar-day="{day}"]')
        for _ in range(3):
            if target.count():
                break
            interact(page, "[data-calendar-dialog] [data-calendar-next]", touch=touch)
        expect(target).to_be_visible()
        if touch:
            target.tap()
        else:
            target.click()
        if not calendar.is_visible():
            break
    if calendar.is_visible():
        interact(page, "[data-calendar-dialog] [data-calendar-done]", touch=touch)
    expect(calendar).to_be_hidden()


def set_time(page: Page, field: str, hour: str, minute: str) -> None:
    control = page.locator(f'[data-time-picker="{field}"]:visible')
    control.locator("[data-time-hour]").select_option(hour)
    control.locator("[data-time-minute]").select_option(minute)


def navigate_section(page: Page, section: str, *, mobile: bool) -> None:
    if mobile:
        interact(page, "[data-sidebar-toggle]", touch=True)
        expect(page.locator("[data-sidebar-toggle]")).to_have_attribute("aria-expanded", "true")
    selector = f'[data-view-link="{section}"]' if section in SECTIONS[:3] else f'[data-console-view="{section}"]'
    interact(page, selector, touch=mobile)
    expect(page.locator(f'[data-view="{section}"]')).to_be_visible()
    if mobile:
        expect(page.locator("[data-sidebar-toggle]")).to_have_attribute("aria-expanded", "false")
        expect(page.locator("[data-sidebar]")).to_be_hidden()


def screenshot(page: Page, directory: Path, name: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(directory / f"{name}.png"), animations="disabled")


def schedule_flow(page: Page, directory: Path, engine: str) -> None:
    mobile = True
    offset = 7 if engine == "chromium" else 14
    today = datetime.now(CLINIC).date()
    days = [(today + timedelta(days=offset + i)).isoformat() for i in range(3)]
    navigate_section(page, "schedule", mobile=mobile)
    interact(page, '[data-mode="month"]', touch=mobile)
    expect(page.locator(".calendar-month__day:not(.is-empty)").first).to_be_visible()
    geometry(page, mobile)
    screenshot(page, directory, "schedule-month")
    interact(page, "[data-period-next]", touch=mobile)
    interact(page, "[data-period-prev]", touch=mobile)
    page.locator(".calendar-month__day:not(.is-empty)").first.tap()
    expect(page.locator('[data-mode="day"]')).to_have_class("is-active")
    open_calendar(page, "[data-date-picker]", [(today + timedelta(days=4)).isoformat()], touch=mobile)
    booked = page.locator(".calendar-slot--booked")
    expect(booked).to_have_count(1)
    observed_loader = []

    def appointment_response(route):
        try:
            expect(page.locator("[data-appointment-dialog] dna-loader[data-dialog-loader]")).to_be_visible()
            observed_loader.append(True)
        finally:
            route.continue_()

    page.route("**/api/admin/appointments/*", appointment_response)
    booked.tap()
    expect(page.locator("[data-detail-name]")).to_have_text("Тестовый клиент")
    assert observed_loader, "Appointment loading indicator was not shown in the dialog"
    expect(page.locator("[data-appointment-dialog] dna-loader[data-dialog-loader]")).to_have_count(0)
    geometry(page, mobile)
    screenshot(page, directory, "appointment")
    page.locator("[data-close-appointment]").first.tap()
    page.unroute("**/api/admin/appointments/*", appointment_response)
    interact(page, "[data-open-add]", touch=mobile)
    expect(page.locator("[data-slot-dialog]")).to_be_visible()
    expect(page.locator("[data-save-slot]")).to_be_enabled()
    submitted = []
    def track_save(request):
        if request.method == "POST" and "/api/admin/slots" in request.url:
            submitted.append(request.url)
    page.on("request", track_save)
    interact(page, "[data-save-slot]", touch=mobile)
    expect(page.locator("[data-slot-error]")).to_contain_text("Выберите хотя бы одну дату")
    assert not submitted, "Invalid form sent a save request"
    page.remove_listener("request", track_save)
    geometry(page, mobile)
    screenshot(page, directory, "slot-add")
    interact(page, "[data-add-date-input]", touch=mobile)
    expect(page.locator("[data-calendar-dialog]")).to_be_visible()
    geometry(page, mobile)
    screenshot(page, directory, "calendar")
    # Multi-select calendar stays open until Done.
    target = page.locator(f'[data-calendar-day="{days[0]}"]')
    for _ in range(3):
        if target.count():
            break
        interact(page, "[data-calendar-dialog] [data-calendar-next]", touch=mobile)
    target.tap()
    interact(page, "[data-calendar-dialog] [data-calendar-done]", touch=mobile)
    set_time(page, "start", "10", "00")
    set_time(page, "end", "11", "00")
    expect(page.locator("[data-save-slot]")).to_be_enabled()
    interact(page, "[data-save-slot]", touch=mobile)
    expect(page.locator("[data-slot-dialog]")).to_be_hidden()
    rows = rows_at(days[0], "10:00")
    assert len(rows) == 1 and rows[0]["status"] == "free", f"Single slot not persisted: {rows}"
    assert rows[0]["ends_at"] - rows[0]["starts_at"] == timedelta(hours=1)

    interact(page, "[data-open-add]", touch=mobile)
    page.locator("[data-slot-mode]").select_option("series")
    open_calendar(page, "[data-add-date-input]", days[1:], touch=mobile)
    set_time(page, "start", "10", "00")
    set_time(page, "end", "12", "00")
    page.locator('[data-slot-form] [name="duration_minutes"]').fill("60")
    # A real API failure keeps values and clears the loader; retry reaches PostgreSQL.
    page.route("**/api/admin/slots/bulk", lambda route: route.fulfill(
        status=503, content_type="application/json", body=json.dumps({"detail": "Тестовая ошибка"})))
    interact(page, "[data-save-slot]", touch=mobile)
    expect(page.locator("[data-slot-error]")).to_contain_text("Тестовая ошибка")
    expect(page.locator("[data-save-slot]")).to_be_enabled()
    expect(page.locator("[data-save-slot] dna-loader")).to_have_count(0)
    page.unroute("**/api/admin/slots/bulk")
    interact(page, "[data-save-slot]", touch=mobile)
    expect(page.locator("[data-slot-dialog]")).to_be_hidden()
    for day in days[1:]:
        for hour in ("10:00", "11:00"):
            assert len(rows_at(day, hour)) == 1, f"Series slot missing: {day} {hour}"

    open_calendar(page, "[data-date-picker]", [days[0]], touch=mobile)
    slot = page.locator(".calendar-slot--free").filter(has_text="10:00")
    expect(slot).to_have_count(1)
    slot.tap()
    expect(page.locator("[data-slot-dialog]")).to_be_visible()
    screenshot(page, directory, "slot-edit")
    set_time(page, "end", "10", "30")
    interact(page, "[data-save-slot]", touch=mobile)
    expect(page.locator("[data-slot-dialog]")).to_be_hidden()
    rows = rows_at(days[0], "10:00")
    assert len(rows) == 1 and rows[0]["ends_at"] - rows[0]["starts_at"] == timedelta(minutes=30), "Edit not persisted"
    expect(page.locator(".calendar-slot--free").filter(has_text="10:30")).to_be_visible()
    page.locator(".calendar-slot--free").filter(has_text="10:30").tap()
    interact(page, "[data-delete-slot]", touch=mobile)
    expect(page.locator("[data-confirm-dialog]")).to_be_visible()
    geometry(page, mobile)
    interact(page, "[data-confirm-dialog] [data-confirm-accept]", touch=mobile)
    expect(page.locator("[data-slot-dialog]")).to_be_hidden()
    assert not rows_at(days[0], "10:00"), "Deleted slot remains in PostgreSQL"
    page.reload()
    expect(page.locator("[data-page-title]")).to_be_visible()
    page.goto(BASE + "/miniapp/", wait_until="domcontentloaded")
    expect(page.locator('a[href="/admin/"]')).to_be_visible()
    interact(page, 'a[href="/admin/"]', touch=mobile)
    expect(page.locator("[data-today-count]")).not_to_have_text("—")
    navigate_section(page, "schedule", mobile=mobile)
    open_calendar(page, "[data-date-picker]", [days[1]], touch=mobile)
    expect(page.locator(".calendar-slot--free").filter(has_text="10:00")).to_be_visible()


def console_forms(page: Page) -> None:
    navigate_section(page, "services", mobile=True)
    consultation = page.locator('[data-service-list] form:has([name="consultation_minutes"])')
    accompaniment = page.locator('[data-service-list] form:has([name="duration_days"])')
    expect(consultation).to_have_count(1)
    expect(accompaniment).to_have_count(1)
    expect(consultation.locator('[name="duration_days"], [name="capacity"], [name="terms_version"]')).to_have_count(0)
    expect(accompaniment.locator('[name="consultation_minutes"], [name="terms_version"]')).to_have_count(0)
    expect(accompaniment.locator('[name="capacity"]')).to_have_attribute("placeholder", "Без ограничений")
    title = consultation.locator('[name="title"]')
    original_title = title.input_value()
    title.fill("Несохранённое название")
    price = accompaniment.locator('[name="price_rubles"]')
    price.fill("1234,56")
    with page.expect_request(lambda request: request.method == "PUT" and "/api/admin/services/" in request.url) as request:
        accompaniment.locator('button[type="submit"]').tap()
    payload = request.value.post_data_json
    assert payload["price_cents"] == 123456
    assert "consultation_minutes" not in payload
    assert payload["capacity"] is None
    assert isinstance(payload["terms_version"], str) and payload["terms_version"]
    expect(page.locator('[data-console-notification]')).to_contain_text("Изменения сохранены")
    expect(price).to_have_value("1234,56")
    expect(title).to_have_value("Несохранённое название")
    title.fill(original_title)
    navigate_section(page, "programs", mobile=True)
    create = page.locator("[data-template-create]")
    create.locator('[name="title"]').fill("Тестовый шаблон")
    create.locator('button[type="submit"]').tap()
    edit = page.locator("[data-template-list] form").filter(has=page.get_by_role("heading", name="Тестовый шаблон · v1"))
    expect(edit.locator('[name="title"]')).to_have_value("Тестовый шаблон")
    edit.locator('[name="title"]').fill("Изменённый шаблон")
    edit.locator('button[type="submit"]').tap()
    expect(page.get_by_role("heading", name="Изменённый шаблон · v2")).to_be_visible()
    navigate_section(page, "materials", mobile=True)
    create = page.locator("[data-material-create]")
    create.locator('[name="title"]').fill("Тестовый материал")
    create.locator('[name="content"]').fill("Тест")
    create.locator('button[type="submit"]').tap()
    edit = page.locator("[data-material-list] form").filter(has=page.get_by_role("heading", name="Тестовый материал"))
    expect(edit.locator('[name="title"]')).to_have_value("Тестовый материал")
    edit.locator('[name="title"]').fill("Изменённый материал")
    edit.locator('button[type="submit"]').tap()
    expect(page.locator("[data-material-list] form").filter(has=page.get_by_role("heading", name="Изменённый материал")).locator('[name="title"]')).to_have_value("Изменённый материал")
    navigate_section(page, "settings", mobile=True)
    ttl = page.locator('[data-settings-form] [name="reservation_ttl_seconds"]')
    expect(ttl).to_be_visible()
    ttl.fill(str(int(ttl.input_value()) + 1))
    page.locator('[data-settings-form] button[type="submit"]').tap()
    expect(page.locator('[data-console-notification]')).to_contain_text("Настройки сохранены")


def browser_without_telegram(page: Page, directory: Path) -> None:
    # Switch off the SDK in this tab while preserving the authenticated session.
    page.goto(BASE + "/miniapp/?qa-browser=1", wait_until="domcontentloaded")
    expect(page.locator('a[href="/admin/"]')).to_be_visible()
    assert not page.locator("html").evaluate("e => e.classList.contains('telegram-webapp')")
    interact(page, 'a[href="/admin/"]', touch=True)
    expect(page.locator("[data-page-title]")).to_be_visible()
    assert not page.locator("html").evaluate("e => e.classList.contains('telegram-webapp')")
    screenshot(page, directory, "browser-admin")


def client_calendar(page: Page, directory: Path, width: int) -> None:
    interact(page, '[aria-label="Выбрать услугу: Разовая консультация"]', touch=True)
    calendar = page.locator(".miniapp-calendar")
    expect(calendar).to_be_visible()
    geometry(page, True, admin=False)
    screenshot(page, directory, f"client-calendar-{width}")
    page.get_by_role("button", name="Следующий месяц").tap()
    page.get_by_role("button", name="Предыдущий месяц").tap()
    available = calendar.locator(".miniapp-date.is-available").first
    expect(available).to_be_visible()
    available.tap()
    expect(page.locator(".miniapp-slot").first).to_be_visible()
    page.get_by_role("button", name="Назад", exact=True).tap()
    expect(page.locator('a[href="/admin/"]')).to_be_visible()


def auth_failure(page: Page) -> None:
    intercepted = []
    def fail(route):
        expect(page.locator("dna-loader[data-initial-loader]")).to_be_visible()
        intercepted.append(True)
        route.abort("timedout")
    page.route("**/api/admin/auth/me", fail)
    page.goto(BASE + "/admin/", wait_until="domcontentloaded")
    expect(page.locator("dna-loader[data-initial-loader]")).to_have_count(0)
    assert intercepted, "Authentication request was not intercepted"
    expect(page.locator("[data-dna-announcement]")).to_be_visible()
    page.unroute("**/api/admin/auth/me")


def run_engine(browser: Browser, engine: str) -> None:
    directory = OUTPUT / engine
    for width in WIDTHS:
        mobile = width <= 430
        context = browser.new_context(viewport={"width": width, "height": 844 if mobile else 900},
                                      is_mobile=mobile, has_touch=mobile, device_scale_factor=1)
        try:
            context.add_init_script(telegram_script())
            context.route("https://**/*", lambda route: route.abort())
            page = context.new_page()
            page.set_default_timeout(12000)
            page.goto(BASE + "/miniapp/", wait_until="domcontentloaded")
            expect(page.locator('a[href="/admin/"]')).to_be_visible()
            screenshot(page, directory, f"miniapp-{width}")
            if width == 320:
                client_calendar(page, directory, width)
            interact(page, 'a[href="/admin/"]', touch=mobile)
            expect(page.locator("[data-page-title]")).to_be_visible()
            expect(page.locator("[data-today-count]")).not_to_have_text("—")
            if mobile:
                # Zero-valued SDK snapshots must retain the provisional fullscreen inset.
                top = page.locator(".admin-topbar").bounding_box()
                assert top and top["y"] >= 94, f"Missing provisional safe area: {top}"
                page.evaluate("window.__qaTelegram.release()")  # Deliver delayed SDK events.
                page.wait_for_function("getComputedStyle(document.documentElement).getPropertyValue('--app-safe-top').trim() === '47px'")
                page.wait_for_function("getComputedStyle(document.documentElement).getPropertyValue('--app-content-top').trim() === '48px'")
                page.wait_for_function("Math.abs(document.querySelector('.admin-topbar').getBoundingClientRect().top - 95) < 1")
            geometry(page, mobile)
            navigate_section(page, "schedule", mobile=mobile)
            expect(page.locator("[data-date-picker]")).to_be_visible()
            geometry(page, mobile)
            screenshot(page, directory, f"schedule-{width}")
            if width == 390:
                interact(page, "[data-sidebar-toggle]", touch=True)
                screenshot(page, directory, "menu")
                interact(page, "[data-sidebar-close]", touch=True)
                for section in SECTIONS:
                    navigate_section(page, section, mobile=True)
                    geometry(page, True)
                    screenshot(page, directory, f"admin-{section}")
                schedule_flow(page, directory, engine)
                console_forms(page)
                browser_without_telegram(page, directory)
                auth_failure(page)
        finally:
            context.unroute_all(behavior="wait")
            context.close()


def main() -> None:
    guard_environment()
    with sync_playwright() as playwright:
        for name in ("chromium", "webkit"):
            browser = getattr(playwright, name).launch()
            try:
                run_engine(browser, name)
            finally:
                browser.close()
    print(f"Playwright Chromium and WebKit passed. Screenshots: {OUTPUT}")


if __name__ == "__main__":
    main()
