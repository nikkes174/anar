"""Browser regression for access transitions. Set BROWSER_TEST_URL to a local API server."""
import json
import os
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


class PaidAccessBrowserTests(unittest.TestCase):
    def test_access_changes_without_sign_in(self):
        base = os.environ.get("BROWSER_TEST_URL", "")
        parsed = urlsplit(base)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"} or not parsed.port:
            self.fail("BROWSER_TEST_URL must point to a local test server")
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        context = browser.new_context(viewport={"width": 390, "height": 844})
                        access = {"paid": False, "habits": False}

                        def respond(route):
                            path = urlsplit(route.request.url).path
                            if path == "/api/miniapp/bootstrap":
                                data = {"client": {"id": 1, "first_name": "Тест", "timezone": "Europe/Moscow"},
                                        "access": {"cabinet": True, "accompaniment": access["paid"], "habits": access["habits"]}, "contacts": {}}
                            elif path == "/api/miniapp/services":
                                data = {"services": []}
                            elif path == "/api/miniapp/cabinet/summary":
                                data = {"program": {"id": "program", "status": "completed"},
                                        "next_appointment": None, "tasks_today": []}
                            elif path == "/api/miniapp/cabinet/programs/program/renewal-request":
                                data = {"requested": True, "reused": False}
                            elif path == "/api/miniapp/cabinet/materials":
                                data = {"materials": [{"id": "consultation", "title": "Материал консультации",
                                                       "type": "text", "content": "Памятка"}]}
                            elif path == "/api/miniapp/cabinet/tasks":
                                data = {"tasks": []}
                            elif path == "/api/miniapp/habits":
                                data = {"today": "2026-01-15", "date": "2026-01-15", "habits": [], "week": []}
                            else:
                                route.fulfill(status=404, body=json.dumps({"detail": "Not found"}))
                                return
                            route.fulfill(json=data)

                        context.route("https://**/*", lambda route: route.abort())
                        context.route("**/api/**", respond)
                        page = context.new_page()
                        page.goto(base + "/miniapp/", wait_until="domcontentloaded")
                        locked = page.get_by_text("Функционал станет доступен после начала оплаченного периода сопровождения.")
                        expect(locked).to_be_visible()
                        expect(page.get_by_role("button", name="Привычки", exact=True)).to_have_count(0)
                        page.get_by_role("button", name="Продлить сопровождение").click()
                        expect(page.get_by_text("Заявка на продление отправлена специалисту.")).to_be_visible()
                        page.get_by_role("button", name="Материалы", exact=True).click()
                        expect(page.get_by_text("Материал консультации", exact=True)).to_be_visible()
                        expect(page.get_by_role("navigation", name="Разделы кабинета").locator(".miniapp-nav-item")).to_have_count(4)
                        access["paid"] = True
                        access["habits"] = True
                        page.evaluate("window.dispatchEvent(new Event('focus'))")
                        expect(page.get_by_role("button", name="Привычки", exact=True)).to_be_visible()
                        page.get_by_role("button", name="Ещё", exact=True).click()
                        page.get_by_role("button", name="Задачи", exact=True).click()
                        access["paid"] = False
                        page.evaluate("window.dispatchEvent(new Event('focus'))")
                        expect(locked).to_be_visible()
                        # A paid completed consultation can keep habits available independently.
                        expect(page.get_by_role("button", name="Привычки", exact=True)).to_be_visible()
                        page.get_by_role("button", name="Привычки", exact=True).click()
                        expect(page.get_by_role("button", name="Привычки", exact=True)).to_be_visible()
                        access["habits"] = False
                        page.evaluate("window.dispatchEvent(new Event('focus'))")
                        expect(page.get_by_role("button", name="Привычки", exact=True)).to_have_count(0)
                        page.get_by_role("button", name="Ещё", exact=True).click()
                        menu = page.locator("#cabinet-more-menu")
                        expect(menu.get_by_role("button", name="Задачи", exact=True)).to_have_count(0)
                        expect(menu.get_by_role("button", name="Прогресс", exact=True)).to_have_count(0)
                        expect(menu.get_by_role("button", name="Услуги", exact=True)).to_be_visible()
                        expect(menu.get_by_role("button", name="Записи", exact=True)).to_be_visible()
                        context.close()
                    finally:
                        browser.close()


if __name__ == "__main__":
    unittest.main()
