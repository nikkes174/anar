"""Client service descriptions. Run with uv run python -m unittest tests.browser_service_descriptions."""
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from tests.browser_client_navigation import StaticMiniApp
from tests.browser_telegram_mock import use_mock_telegram_sdk


class ServiceDescriptionsBrowserTest(unittest.TestCase):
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

    def test_description_is_formatted_and_escaped_on_both_screens(self):
        source = (
            "Первый абзац.\r\n\r\n• Первый пункт\n- Второй пункт\n"
            "Состав: - Анализ - Рекомендации\nЕщё • Третий • Четвёртый\n"
            '<img src=x onerror="window.injected = true">\n' + "Длинное описание. " * 60
        )
        expected = (
            "Первый абзац.\n\n• Первый пункт\n- Второй пункт\n"
            "Состав:\n- Анализ\n- Рекомендации\nЕщё\n• Третий\n• Четвёртый\n"
            '<img src=x onerror="window.injected = true">\n' + "Длинное описание. " * 60
        )
        service = {"id": 42, "type": "accompaniment", "title": "Сопровождение",
                   "description": source, "price_cents": 700000, "currency": "RUB", "duration_days": 30}
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        context = browser.new_context(viewport={"width": 375, "height": 812})
                        try:
                            use_mock_telegram_sdk(context)
                            context.add_init_script("""window.hapticEvents = [];
                              window.Telegram = {WebApp: {platform: 'ios', initData: '', ready() {},
                                onEvent() {}, requestFullscreen() {}, isVersionAtLeast() {return true;},
                                HapticFeedback: {impactOccurred(style) {window.hapticEvents.push(style);}}}};""")

                            def respond(route):
                                path = urlsplit(route.request.url).path
                                if path.endswith("/bootstrap"):
                                    data = {"client": {"id": 1, "first_name": "Тест"},
                                            "access": {"cabinet": False, "habits": False}}
                                elif path.endswith("/services"):
                                    data = {"services": [service]}
                                else:
                                    data = {}
                                route.fulfill(json=data)

                            context.route("**/api/**", respond)
                            page = context.new_page()
                            errors = []
                            page.on("pageerror", lambda error: errors.append(str(error)))
                            page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                            select = page.get_by_role("button", name="Выбрать услугу: Сопровождение")
                            card = page.locator(".miniapp-service-card")
                            expect(select).to_be_visible()
                            description = card.locator(".miniapp-service-description")
                            expect(description).to_be_hidden()
                            card.get_by_role("button", name="Подробнее: Сопровождение").click()
                            expect(description).to_be_visible()
                            self.assertEqual(description.text_content(), expected)
                            expect(description).to_have_css("white-space", "pre-wrap")
                            expect(description.locator("img")).to_have_count(0)
                            self.assertTrue(description.evaluate("el => el.scrollHeight <= el.clientHeight + 1"))
                            self.assertEqual(page.evaluate("window.hapticEvents"), ["soft"])
                            select.click()
                            expect(page.get_by_role("button", name="Оставить заявку")).to_be_visible()
                            checkout = page.locator("p.miniapp-service-description")
                            self.assertEqual(checkout.text_content(), expected)
                            expect(checkout).to_have_css("white-space", "pre-wrap")
                            expect(checkout.locator("img")).to_have_count(0)
                            self.assertIsNone(page.evaluate("window.injected ?? null"))
                            self.assertEqual(page.evaluate("window.hapticEvents"), ["soft", "soft"])
                            self.assertEqual(errors, [])
                        finally:
                            context.close()
                    finally:
                        browser.close()
