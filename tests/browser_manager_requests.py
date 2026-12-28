"""Client manager-chat routing. Run with uv run python -m unittest tests.browser_manager_requests."""
import json
import mimetypes
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from tests.browser_client_navigation import StaticMiniApp
from tests.browser_telegram_mock import use_mock_telegram_sdk


class StaticAdmin(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        root = Path(__file__).resolve().parents[1]
        if path in ("/admin", "/admin/"):
            file = root / "admin_frontend/index.html"
        elif path.startswith("/admin/assets/"):
            name = path.removeprefix("/admin/assets/")
            if not name or "/" in name or "\\" in name or name in (".", ".."):
                self.send_error(404)
                return
            file = root / "admin_frontend/assets" / name
            if not file.is_file():
                file = root / "fronted/miniapp" / name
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


class ManagerRequestBrowserTest(unittest.TestCase):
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

    def test_manager_chat_is_explicit_and_does_not_start_booking(self):
        services = [
            {"id": 1, "type": "consultation", "title": "Тестовая консультация & план",
             "description": "Описание", "price_cents": 700000, "currency": "RUB",
             "consultation_minutes": 60, "manager_request_enabled": True},
            {"id": 2, "type": "accompaniment", "title": "Тестовое сопровождение",
             "description": "Описание", "price_cents": 1000000, "currency": "RUB",
             "duration_days": 30, "manager_request_enabled": True},
            {"id": 3, "type": "consultation", "title": "Обычная консультация",
             "description": "Описание", "price_cents": 700000, "currency": "RUB",
             "consultation_minutes": 60, "manager_request_enabled": False},
        ]
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        context = browser.new_context(viewport={"width": 390, "height": 844})
                        try:
                            use_mock_telegram_sdk(context)
                            context.add_init_script("""window.chatLinks = []; window.hapticEvents = [];
                              window.Telegram = {WebApp: {platform: 'ios', initData: '', ready() {}, onEvent() {},
                                requestFullscreen() {}, isVersionAtLeast() {return true;},
                                openTelegramLink(url) {window.chatLinks.push(url);},
                                HapticFeedback: {impactOccurred(style) {window.hapticEvents.push(style);}}}};""")
                            requests = []

                            def respond(route):
                                path = urlsplit(route.request.url).path
                                requests.append((route.request.method, path))
                                if path.endswith("/bootstrap"):
                                    data = {"client": {"id": 1}, "access": {"cabinet": False, "habits": False}}
                                elif path.endswith("/services"):
                                    data = {"services": services}
                                elif path.endswith("/availability"):
                                    data = {"dates": []}
                                else:
                                    data = {"scheduled": True}
                                route.fulfill(json=data)

                            context.route("**/api/**", respond)
                            page = context.new_page()
                            # A reminder deep link must not open the personal chat without a tap.
                            page.goto(self.base + "/miniapp/?screen=consultation&service_id=1", wait_until="domcontentloaded")
                            card = page.get_by_role("button", name="Связаться с менеджером: Тестовая консультация & план")
                            expect(card).to_be_visible()
                            self.assertEqual(page.evaluate("window.chatLinks"), [])
                            page.get_by_role("button", name="Подробнее: Тестовая консультация & план").click()
                            self.assertEqual(page.evaluate("window.chatLinks"), [])
                            card.click()
                            page.get_by_role("button", name="Все услуги").click()
                            page.get_by_role("button", name="Связаться с менеджером: Тестовое сопровождение").click()
                            links = page.evaluate("window.chatLinks")
                            self.assertEqual(len(links), 2)
                            for link, service in zip(links, services):
                                parsed = urlsplit(link)
                                self.assertEqual((parsed.scheme, parsed.netloc, parsed.path), ("https", "t.me", "/anar_hism"))
                                self.assertEqual(parse_qs(parsed.query)["text"], [f'Здравствуйте! Интересует: «{service["title"]}»'])
                            expect(page.get_by_role("heading", name="Выберите услугу")).to_be_visible()
                            self.assertEqual(page.evaluate("window.hapticEvents"), ["soft"] * 4)
                            self.assertTrue(all(method == "GET" and path.endswith(("/bootstrap", "/services"))
                                                for method, path in requests), requests)
                            with page.expect_request(lambda request: request.url.endswith("/booking-activity")):
                                page.get_by_role("button", name="Выбрать услугу: Обычная консультация").click()
                            expect(page.get_by_role("heading", name="Выберите время")).to_be_visible()
                            self.assertEqual(page.evaluate("window.chatLinks"), links)
                        finally:
                            context.close()
                    finally:
                        browser.close()

    def test_browser_fallback_navigates_to_draft(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context()
                try:
                    use_mock_telegram_sdk(context)
                    context.add_init_script("""window.Telegram = {WebApp: {platform: 'web', initData: '',
                      ready() {}, onEvent() {}, isVersionAtLeast() {return true;}}};""")

                    def respond(route):
                        path = urlsplit(route.request.url).path
                        data = {"client": {"id": 1}, "access": {"cabinet": False}} if path.endswith("/bootstrap") else {
                            "services": [{"id": 1, "type": "consultation", "title": "Тест", "description": "",
                                          "price_cents": 100, "currency": "RUB", "manager_request_enabled": True}]}
                        route.fulfill(json=data)

                    context.route("**/api/**", respond)
                    context.route("https://t.me/**", lambda route: route.fulfill(content_type="text/html", body="Chat"))
                    page = context.new_page()
                    page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                    page.get_by_role("button", name="Связаться с менеджером: Тест").click()
                    page.wait_for_url("https://t.me/**")
                    self.assertEqual(parse_qs(urlsplit(page.url).query)["text"], ["Здравствуйте! Интересует: «Тест»"])
                finally:
                    context.close()
            finally:
                browser.close()

    def test_admin_service_manager_checkbox_create_and_edit(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), StaticAdmin)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                for engine in ("chromium", "webkit"):
                    with self.subTest(engine=engine):
                        browser = getattr(playwright, engine).launch()
                        try:
                            context = browser.new_context()
                            try:
                                use_mock_telegram_sdk(context)
                                context.add_init_script("window.Telegram = {WebApp: {initData: '', ready() {}, onEvent() {}}};")
                                services = [{"id": 1, "type": "consultation", "title": "Существующая",
                                             "description": "", "price_cents": 10000, "currency": "RUB",
                                             "terms_version": "test", "consultation_minutes": 60,
                                             "published": True, "manager_request_enabled": True}]
                                writes = []

                                def respond(route):
                                    request = route.request
                                    path = urlsplit(request.url).path
                                    if path == "/api/admin/auth/me":
                                        data = {"csrf_token": "synthetic"}
                                    elif path == "/api/admin/services" and request.method == "GET":
                                        data = {"services": services}
                                    elif path == "/api/admin/services" and request.method == "POST":
                                        payload = request.post_data_json
                                        writes.append(payload)
                                        services.append({**payload, "id": 2, "type": payload["service_type"],
                                                         "terms_version": "test", "version": 1})
                                        data = {"id": 2, "version": 1, "title": payload["title"]}
                                    elif path == "/api/admin/services/2" and request.method == "PUT":
                                        payload = request.post_data_json
                                        writes.append(payload)
                                        services[1].update(payload)
                                        data = {"id": 2, "version": 2, "title": payload["title"]}
                                    elif path == "/api/admin/dashboard":
                                        data = {"today_appointments": 0, "upcoming_appointments": 0,
                                                "free_slots_today": 0, "upcoming": []}
                                    else:
                                        data = {}
                                    route.fulfill(json=data)

                                context.route("**/api/**", respond)
                                page = context.new_page()
                                page.goto(f"http://127.0.0.1:{server.server_port}/admin/", wait_until="domcontentloaded")
                                page.get_by_role("button", name="Услуги", exact=True).click()
                                existing = page.locator("[data-service-list] form").filter(
                                    has=page.get_by_role("heading", name="Существующая"))
                                expect(existing.get_by_label("Отправлять заявку менеджеру")).to_be_checked()
                                page.get_by_role("button", name="Добавить услугу").click()
                                create = page.locator("[data-service-list] form").filter(
                                    has=page.get_by_role("heading", name="Новая услуга"))
                                checkbox = create.get_by_label("Отправлять заявку менеджеру")
                                expect(checkbox).not_to_be_checked()
                                create.locator('[name="title"]').fill("Новая тестовая услуга")
                                create.locator('[name="price_rubles"]').fill("100")
                                checkbox.check()
                                create.get_by_role("button", name="Сохранить").click()
                                edit = page.locator("[data-service-list] form").filter(
                                    has=page.get_by_role("heading", name="Новая тестовая услуга"))
                                expect(edit.get_by_label("Отправлять заявку менеджеру")).to_be_checked()
                                self.assertIs(writes[0]["manager_request_enabled"], True)
                                edit.get_by_label("Отправлять заявку менеджеру").uncheck()
                                edit.get_by_role("button", name="Сохранить").click()
                                expect(page.locator("[data-console-notification]")).to_contain_text("Изменения сохранены")
                                self.assertEqual(len(writes), 2)
                                self.assertIs(writes[1]["manager_request_enabled"], False)
                                page.get_by_role("button", name="Обзор", exact=True).click()
                                page.get_by_role("button", name="Услуги", exact=True).click()
                                expect(edit.get_by_label("Отправлять заявку менеджеру")).not_to_be_checked()
                                expect(existing.get_by_label("Отправлять заявку менеджеру")).to_be_checked()
                            finally:
                                context.close()
                        finally:
                            browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
