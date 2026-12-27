"""Client navigation browser regression. Run with uv run python -m unittest tests.browser_client_navigation.

Set ANAR_NAV_SCREENSHOT_DIR to save viewport screenshots. All API responses are synthetic.
"""
import mimetypes
import os
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ASSETS = Path(__file__).resolve().parents[1] / "fronted" / "miniapp"
WIDTHS = (320, 360, 390, 430, 768)


class StaticMiniApp(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/miniapp/", "/miniapp"):
            file = ASSETS / "index.html"
        elif path.startswith("/miniapp/assets/"):
            name = path.removeprefix("/miniapp/assets/")
            if not name or "/" in name or "\\" in name or name in (".", ".."):
                self.send_error(404)
                return
            file = ASSETS / name
        else:
            self.send_error(404)
            return
        if not file.is_file():
            self.send_error(404)
            return
        content = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *_):
        pass


class ClientNavigationBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), StaticMiniApp)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def exercise(self, browser, engine, width, paid):
        height = 844 if width < 768 else 1024
        context = browser.new_context(viewport={"width": width, "height": height})
        errors, forbidden_requests = [], []
        try:
            context.add_init_script("""window.Telegram = { WebApp: {
              platform: 'ios', initData: 'synthetic', isFullscreen: true,
              safeAreaInset: {top: 47, bottom: 34, left: 0, right: 0},
              contentSafeAreaInset: {top: 48, bottom: 0, left: 0, right: 0},
              onEvent() {}, ready() {}, requestFullscreen() {}, isVersionAtLeast() {return true;}
            }};""")
            context.route("https://**/*", lambda route: route.abort())

            def respond(route):
                path = urlsplit(route.request.url).path
                responses = {
                    "/api/miniapp/bootstrap": {"client": {"id": 1, "first_name": "Тест", "timezone": "Europe/Moscow"},
                        "access": {"cabinet": True, "accompaniment": paid}, "contacts": {}},
                    "/api/miniapp/services": {"services": [{"id": 1, "type": "consultation", "title": "Консультация",
                        "description": "Описание услуги", "price_cents": 700000, "currency": "RUB"}]},
                    "/api/miniapp/cabinet/summary": {"program": None, "next_appointment": None, "tasks_today": []},
                    "/api/miniapp/cabinet/appointments": {"appointments": []},
                    "/api/miniapp/cabinet/orders": {"orders": []},
                    "/api/miniapp/cabinet/materials": {"materials": [{"id": 1, "title": "Памятка консультации", "type": "text", "content": "Текст"}]},
                    "/api/miniapp/cabinet/tasks": {"tasks": []},
                    "/api/miniapp/cabinet/progress": {"programs": []},
                    "/api/miniapp/cabinet/profile": {"first_name": "Тест", "notifications_enabled": True},
                    "/api/miniapp/habits": {"today": date.today().isoformat(), "date": date.today().isoformat(), "habits": [], "week": []},
                }
                if path not in responses:
                    forbidden_requests.append(path)
                    route.fulfill(status=404, json={"detail": "Not found"})
                else:
                    route.fulfill(json=responses[path])

            context.route("**/api/**", respond)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
            nav = page.get_by_role("navigation", name="Разделы кабинета")
            expect(nav).to_be_visible()
            expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
            buttons = nav.locator(".miniapp-nav-item")
            expect(buttons).to_have_count(5)
            expected = ["Главная", "Записи", "Услуги", "Привычки" if paid else "Материалы", "Ещё"]
            for i, label in enumerate(expected):
                expect(buttons.nth(i)).to_have_accessible_name(label)
            expect(nav.get_by_role("button", name="Главная")).to_have_attribute("aria-current", "page")
            # Each control and label must fit its own cell and the visible viewport.
            geometry = nav.evaluate("""nav => {
              const n = nav.getBoundingClientRect();
              return {nav: {left:n.left, right:n.right, top:n.top, bottom:n.bottom},
                width: document.documentElement.scrollWidth, height: innerHeight,
                cells: [...nav.querySelectorAll('.miniapp-nav-item')].map(el => {
                  const r=el.getBoundingClientRect(), l=el.querySelector('.miniapp-nav-label').getBoundingClientRect();
                  return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,labelLeft:l.left,labelRight:l.right};
                })};
            }""")
            self.assertLessEqual(geometry["width"], width)
            self.assertGreaterEqual(geometry["nav"]["left"], 0)
            self.assertLessEqual(geometry["nav"]["right"], width)
            self.assertLessEqual(geometry["nav"]["bottom"], height - 34)
            previous = None
            for cell in geometry["cells"]:
                self.assertGreaterEqual(cell["left"], geometry["nav"]["left"])
                self.assertLessEqual(cell["right"], geometry["nav"]["right"])
                self.assertGreaterEqual(cell["labelLeft"], cell["left"] - 1)
                self.assertLessEqual(cell["labelRight"], cell["right"] + 1)
                if previous:
                    self.assertGreaterEqual(cell["left"], previous["right"])
                    self.assertLess(abs(cell["bottom"] - previous["bottom"]), 2)
                previous = cell

            output = os.environ.get("ANAR_NAV_SCREENSHOT_DIR")
            if output:
                directory = Path(output) / engine
                directory.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(directory / f"{width}-{'paid' if paid else 'unpaid'}-home.png"))

            nav.get_by_role("button", name="Записи", exact=True).click()
            expect(page.get_by_role("heading", name="Мои записи и услуги")).to_be_visible()
            expect(nav.get_by_role("button", name="Записи")).to_have_attribute("aria-current", "page")
            nav.get_by_role("button", name="Услуги", exact=True).click()
            expect(nav.get_by_role("button", name="Услуги")).to_have_attribute("aria-current", "page")
            expect(page.get_by_text("Консультация", exact=True)).to_be_visible()
            nav.get_by_role("button", name="Главная", exact=True).click()
            more = nav.get_by_role("button", name="Ещё", exact=True)
            more.click()
            expect(more).to_have_attribute("aria-expanded", "true")
            menu = page.locator("#cabinet-more-menu")
            expect(menu).to_be_visible()
            menu.evaluate("el => Promise.all(el.getAnimations().map(animation => animation.finished))")
            menu_box, nav_box = menu.bounding_box(), nav.bounding_box()
            self.assertIsNotNone(menu_box)
            self.assertIsNotNone(nav_box)
            self.assertGreaterEqual(menu_box["x"], 0)
            self.assertGreaterEqual(menu_box["y"], 95)
            self.assertLessEqual(menu_box["x"] + menu_box["width"], width)
            self.assertLessEqual(menu_box["y"] + menu_box["height"], nav_box["y"])
            if output and width == 390:
                page.screenshot(path=str(directory / f"{width}-{'paid' if paid else 'unpaid'}-more.png"))
            for label in ("Задачи", "Прогресс"):
                expect(menu.get_by_role("button", name=label, exact=True)).to_have_count(1 if paid else 0)
            page.keyboard.press("Escape")
            expect(menu).to_be_hidden()
            expect(more).to_be_focused()
            more.click()
            page.get_by_role("heading", name="Главная", exact=True).click()
            expect(menu).to_be_hidden()
            more.click()
            menu.get_by_role("button", name="Профиль", exact=True).click()
            expect(page.get_by_role("heading", name="Профиль", exact=True)).to_be_visible()
            expect(menu).to_be_hidden()
            expect(more).to_have_attribute("aria-current", "page")
            nav.get_by_role("button", name="Привычки" if paid else "Материалы", exact=True).click()
            expect(page.get_by_role("heading", name="Мои привычки" if paid else "Материалы", exact=True)).to_be_visible()
            page.emulate_media(reduced_motion="reduce")
            page.wait_for_function("""() => {
              const button = document.querySelector('.miniapp-nav-item');
              return matchMedia('(prefers-reduced-motion: reduce)').matches && button
                && parseFloat(getComputedStyle(button).transitionDuration) < 0.01;
            }""")
            # Simulate a smaller visual viewport, as when a keyboard opens.
            page.set_viewport_size({"width": width, "height": 480})
            geometry = page.wait_for_function("""() => {
              const nav = document.querySelector('.miniapp-bottom-nav');
              if (!nav || getComputedStyle(document.documentElement).getPropertyValue('--app-visible-height').trim() !== '480px') return false;
              const box = nav.getBoundingClientRect();
              return box.height > 0 && box.bottom <= 447 ? {top: box.top, bottom: box.bottom} : false;
            }""").json_value()
            self.assertGreater(geometry["top"], 0)
            self.assertLessEqual(geometry["bottom"], 480 - 34 + 1)
            self.assertEqual(errors, [])
            self.assertEqual(forbidden_requests, [])
        finally:
            context.close()

    def test_navigation_at_mobile_and_tablet_widths(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    for width in WIDTHS:
                        for paid in (False, True):
                            with self.subTest(engine=engine, width=width, paid=paid):
                                self.exercise(browser, engine, width, paid)
                finally:
                    browser.close()
