"""Client haptics regression checks. Run with uv run python -m unittest tests.browser_global_haptics."""
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from tests.browser_client_navigation import StaticMiniApp
from tests.browser_telegram_mock import use_mock_telegram_sdk


class ClientHapticsBrowserTest(unittest.TestCase):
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

    def context(self, browser, mode="supported"):
        context = browser.new_context(viewport={"width": 390, "height": 844})
        context.set_default_timeout(5000)
        use_mock_telegram_sdk(context)
        context.add_init_script("""window.hapticEvents = [];
          const mode = %s;
          const feedback = { impactOccurred(style) {
            window.hapticEvents.push(style);
            if (mode === 'throws') throw new Error('Haptics unavailable');
          }};
          window.Telegram = {WebApp: {
            platform: 'ios', initData: '', ready() {}, onEvent() {}, requestFullscreen() {},
            isVersionAtLeast() {return true;},
            ...(mode === 'missing' ? {} : {HapticFeedback: feedback})
          }};""" % json.dumps(mode))
        return context

    def assert_events(self, page, count):
        self.assertEqual(page.evaluate("window.hapticEvents"), ["soft"] * count)

    def test_client_navigation_services_and_habit_dialog(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    context = self.context(browser)
                    try:
                        def respond(route):
                            path = urlsplit(route.request.url).path
                            if path.endswith("/bootstrap"):
                                data = {"client": {"id": 1, "first_name": "Тест"},
                                        "access": {"cabinet": True, "accompaniment": True, "habits": True}}
                            elif path.endswith("/services"):
                                data = {"services": [{"id": 1, "type": "consultation", "title": "Консультация",
                                    "description": "Описание", "price_cents": 700000, "currency": "RUB"}]}
                            elif path.endswith("/habits"):
                                data = {"today": "2026-01-15", "date": "2026-01-15", "habits": [], "week": []}
                            elif path.endswith("/availability"):
                                data = {"dates": []}
                            else:
                                data = {"program": None, "next_appointment": None, "tasks_today": []}
                            route.fulfill(json=data)
                        context.route("**/api/**", respond)
                        page = context.new_page()
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                        expect(page.get_by_role("button", name="Привычки", exact=True)).to_be_visible()
                        self.assert_events(page, 0)
                        page.get_by_role("button", name="Привычки", exact=True).click()
                        page.get_by_role("button", name="Добавить", exact=True).click()
                        dialog = page.get_by_role("dialog")
                        expect(dialog).to_be_visible()
                        self.assert_events(page, 2)
                        dialog.get_by_label("Название", exact=True).fill("Тест")
                        self.assert_events(page, 2)
                        dialog.get_by_label("Периодичность").focus()
                        dialog.get_by_label("Периодичность").press("ArrowDown")
                        dialog.get_by_label("Периодичность").press("Enter")
                        self.assert_events(page, 3)
                        dialog.get_by_role("button", name="Отмена").click()
                        expect(dialog).not_to_be_visible()
                        self.assert_events(page, 4)
                        page.get_by_role("button", name="Ещё", exact=True).click()
                        page.get_by_role("button", name="Услуги", exact=True).click()
                        page.get_by_role("button", name="Выбрать услугу: Консультация", exact=True).click()
                        expect(page.get_by_role("heading", name="Выберите время")).to_be_visible()
                        self.assert_events(page, 7)
                        self.assertEqual(errors, [])
                    finally:
                        context.close()
                finally:
                    browser.close()

    def test_native_controls_and_optional_api(self):
        fixture = """<!doctype html><html><head>
          <script src="/miniapp/assets/haptic-feedback.js" defer></script></head><body>
          <form id="form"><label><input type="checkbox" id="check">Уведомления</label>
          <label>Период<select id="select"><option>День</option><option>Неделя</option></select></label>
          <label>Название<input id="text" required></label>
          <label><input type="radio" name="choice">Первый</label>
          <button type="submit">Сохранить</button><button type="button" disabled>Недоступно</button></form>
          <button id="programmatic" type="button" onclick="window.programmaticClicks = (window.programmaticClicks || 0) + 1">Программно</button>
          <div style="height: 200vh">Прокрутка</div>
          <script>document.querySelector('form').addEventListener('submit', event => {
            event.preventDefault(); window.submits = (window.submits || 0) + 1;
          });</script></body></html>"""
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    for mode in ("supported", "missing", "throws"):
                        with self.subTest(engine=engine, mode=mode):
                            context = self.context(browser, mode)
                            try:
                                context.route("**/haptic-fixture", lambda route: route.fulfill(
                                    content_type="text/html; charset=utf-8", body=fixture))
                                page = context.new_page()
                                errors = []
                                page.on("pageerror", lambda error: errors.append(str(error)))
                                page.goto(self.base + "/haptic-fixture", wait_until="load")
                                expected = lambda count: 0 if mode == "missing" else count
                                page.get_by_text("Уведомления", exact=True).click()
                                self.assert_events(page, expected(1))
                                page.get_by_label("Период").focus()
                                page.get_by_label("Период").press("ArrowDown")
                                page.get_by_label("Период").press("Enter")
                                self.assert_events(page, expected(2))
                                page.get_by_label("Название").fill("Тест")
                                self.assert_events(page, expected(2))
                                page.get_by_role("button", name="Сохранить").click()
                                self.assertEqual(page.evaluate("window.submits"), 1)
                                self.assert_events(page, expected(3))
                                page.get_by_label("Первый").check()
                                self.assert_events(page, expected(4))
                                disabled = page.get_by_role("button", name="Недоступно")
                                expect(disabled).to_be_disabled()
                                box = disabled.bounding_box()
                                page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                                self.assert_events(page, expected(4))
                                page.evaluate("document.querySelector('#programmatic').click()")
                                self.assertEqual(page.evaluate("window.programmaticClicks"), 1)
                                page.mouse.wheel(0, 600)
                                self.assert_events(page, expected(4))
                                self.assertEqual(errors, [])
                            finally:
                                context.close()
                finally:
                    browser.close()
