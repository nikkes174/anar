"""Visual control checks against a local API server with synthetic responses.

Set BROWSER_TEST_URL to the local server URL, then run this module with uv.
"""
import os
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def main():
    base = os.environ.get("BROWSER_TEST_URL", "")
    parsed = urlsplit(base)
    if parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1"} or not parsed.port:
        raise RuntimeError("BROWSER_TEST_URL must point to a local test server")

    def respond(route):
        path = urlsplit(route.request.url).path
        if path == "/api/miniapp/bootstrap":
            data = {"client": {"id": 1, "first_name": "Тест", "timezone": "Europe/Moscow"},
                    "access": {"cabinet": True, "accompaniment": True, "habits": True}, "is_admin": True, "contacts": {}}
        elif path == "/api/miniapp/services":
            data = {"services": [{"id": 1, "type": "consultation", "title": "Консультация",
                                  "description": "Приём специалиста", "price_cents": 700000, "currency": "RUB"}]}
        elif path == "/api/miniapp/cabinet/summary":
            data = {"program": None, "next_appointment": None, "tasks_today": []}
        elif path == "/api/miniapp/habits":
            today = date.today().isoformat()
            data = {"date": today, "today": today, "week": [], "habits": []}
        elif path == "/api/admin/auth/me":
            data = {"csrf_token": "synthetic", "timezone": "Europe/Moscow"}
        elif path == "/api/admin/settings":
            data = {"clinic_timezone": "Europe/Moscow"}
        elif path == "/api/admin/dashboard":
            data = {"today_appointments": 1, "upcoming_appointments": 1, "free_slots_today": 0,
                    "upcoming": [{"id": "test-appointment", "date": date.today().isoformat(),
                                  "start": "10:00", "end": "11:00", "patient_name": "Тестовый клиент",
                                  "duration_minutes": 60}]}
        elif path == "/api/admin/consultations/test-appointment":
            data = {"id": "test-appointment", "patient_name": "Тестовый клиент", "status": "scheduled",
                    "service_name": "Консультация", "amount_cents": 700000}
        elif path == "/api/admin/programs":
            data = {"programs": [{"id": "test-program", "client_name": "Тестовый клиент", "status": "active",
                                  "starts_on": date.today().isoformat(),
                                  "ends_on": (date.today() + timedelta(days=30)).isoformat(),
                                  "duration_days": 30, "amount_cents": 700000, "payment_status": "unpaid",
                                  "current_period_id": "test-period"}]}
        else:
            data = {"habits": [], "clients": [], "slots": [], "appointments": [], "orders": [],
                    "materials": [], "tasks": [], "upcoming": [], "days": [], "total": 0}
        route.fulfill(json=data)

    def check_page(page):
        assert page.evaluate("""() => document.documentElement.scrollWidth <=
            document.documentElement.clientWidth"""), "Horizontal page overflow"
        for control in page.locator(".miniapp-button:visible, .admin-button:visible, .habit-button:visible").all():
            radius = control.evaluate("el => getComputedStyle(el).borderTopLeftRadius")
            assert radius in {"999px", "50%"}, f"Unexpected button radius {radius}"
        for dialog in page.locator("dialog[open]").all():
            box = dialog.bounding_box()
            viewport = page.viewport_size
            assert box and box["x"] >= -1 and box["y"] >= -1, box
            assert box["x"] + box["width"] <= viewport["width"] + 1, box
            assert box["y"] + box["height"] <= viewport["height"] + 1, box

    def capture(page, engine, width, name):
        output = os.environ.get("BROWSER_TEST_OUTPUT")
        if output and width in (390, 1440):
            folder = Path(output)
            folder.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(folder / f"{engine}-{width}-{name}.png"), animations="disabled")

    with sync_playwright() as playwright:
        for engine in ("chromium", "webkit"):
            executable = os.environ.get(f"BROWSER_{engine.upper()}_EXECUTABLE")
            browser = getattr(playwright, engine).launch(**({"executable_path": executable} if executable else {}))
            try:
                for width in (320, 390, 1440):
                    context = browser.new_context(viewport={"width": width, "height": 844 if width < 600 else 900},
                                                  has_touch=width < 600)
                    context.route("https://**/*", lambda route: route.abort())
                    context.route("**/api/**", respond)
                    page = context.new_page()
                    page.goto(base + "/miniapp/", wait_until="domcontentloaded")
                    expect(page.get_by_role("button", name="Выбрать услугу")).to_be_visible()
                    count = page.locator("#dna-background-global canvas").count()
                    assert 0 < count <= (12 if width < 640 else 28), count
                    check_page(page)
                    capture(page, engine, width, "home")
                    page.get_by_role("button", name="Привычки", exact=True).click()
                    page.get_by_role("button", name="Добавить", exact=True).click()
                    expect(page.get_by_role("dialog")).to_be_visible()
                    check_page(page)
                    capture(page, engine, width, "habit-dialog")
                    page.get_by_role("button", name="Закрыть", exact=True).click()
                    page.get_by_role("button", name="Главная", exact=True).click()
                    page.get_by_role("button", name="Выбрать услугу").click()
                    expect(page.get_by_role("heading", name="Консультация")).to_be_visible()
                    check_page(page)
                    page.goto(base + "/admin/", wait_until="domcontentloaded")
                    expect(page.get_by_role("heading", name="Обзор")).to_be_visible()
                    page.get_by_role("button", name="Тестовый клиент").click()
                    expect(page.locator("[data-appointment-dialog]")).to_be_visible()
                    check_page(page)
                    page.locator("[data-appointment-dialog] [data-close-appointment]").first.click()
                    if width < 600:
                        page.get_by_role("button", name="Открыть меню").click()
                    page.get_by_role("button", name="Расписание", exact=True).click()
                    page.get_by_role("button", name="Добавить время", exact=True).click()
                    expect(page.get_by_role("dialog")).to_be_visible()
                    check_page(page)
                    capture(page, engine, width, "schedule-dialog")
                    page.locator("[data-add-date-input]").click()
                    expect(page.locator("[data-calendar-dialog]")).to_be_visible()
                    check_page(page)
                    page.get_by_role("button", name="Закрыть", exact=True).last.click()
                    page.locator("[data-slot-dialog] [data-close-slot]").first.click()
                    if width < 600:
                        page.get_by_role("button", name="Открыть меню").click()
                    page.get_by_role("button", name="Сопровождение", exact=True).click()
                    page.get_by_role("button", name="Продлить ведение").click()
                    expect(page.locator("[data-program-dialog]")).to_be_visible()
                    check_page(page)
                    page.locator("[data-program-dialog] [data-program-close]").first.click()
                    page.get_by_text("Другие действия").click()
                    page.get_by_role("button", name="Отметить оплату").click()
                    expect(page.locator("[data-confirm-dialog]")).to_be_visible()
                    check_page(page)
                    context.close()
                    print(f"{engine}: {width}px OK", flush=True)
            finally:
                browser.close()


if __name__ == "__main__":
    main()
