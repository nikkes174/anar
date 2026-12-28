"""Browser checks for optional service prices and private attachments."""
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from tests.browser_client_navigation import StaticMiniApp
from tests.browser_manager_requests import StaticAdmin
from tests.browser_telegram_mock import use_mock_telegram_sdk


class ServiceAttachmentBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers = []
        for handler in (StaticAdmin, StaticMiniApp):
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            cls.servers.append((server, thread))

    @classmethod
    def tearDownClass(cls):
        for server, thread in cls.servers:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_admin_upload_and_optional_price(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        context = browser.new_context()
                        try:
                            use_mock_telegram_sdk(context)
                            context.add_init_script("window.Telegram = {WebApp: {initData: '', ready() {}, onEvent() {}}};")
                            # WebKit does not expose File bodies through request.post_data_buffer.
                            context.add_init_script("""(() => {
                              const fetch = window.fetch.bind(window);
                              window.fetch = async (url, options) => {
                                if (String(url).endsWith('/service-attachments') && options?.body instanceof Blob) {
                                  window.uploadBytes = [...new Uint8Array(await options.body.arrayBuffer())];
                                }
                                return fetch(url, options);
                              };
                            })();""")
                            services, writes, uploads = [], [], []

                            def respond(route):
                                request = route.request
                                path = urlsplit(request.url).path
                                if path == "/api/admin/auth/me":
                                    data = {"csrf_token": "synthetic"}
                                elif path == "/api/admin/service-attachments":
                                    uploads.append(request.headers.get("x-file-name"))
                                    data = {"id": "11111111-1111-1111-1111-111111111111", "filename": "guide.pdf"}
                                elif path == "/api/admin/services" and request.method == "GET":
                                    data = {"services": services}
                                elif path == "/api/admin/services" and request.method == "POST":
                                    payload = request.post_data_json
                                    writes.append(payload)
                                    services.append({**payload, "id": 1, "type": payload["service_type"],
                                                     "terms_version": "test", "version": 1,
                                                     "attachment_filename": "guide.pdf"})
                                    data = {"id": 1, "version": 1, "title": payload["title"]}
                                elif path == "/api/admin/services/1" and request.method == "PUT":
                                    payload = request.post_data_json
                                    writes.append(payload)
                                    services[0].update(payload)
                                    data = {"id": 1, "version": len(writes), "title": payload["title"]}
                                elif path == "/api/admin/dashboard":
                                    data = {"today_appointments": 0, "upcoming_appointments": 0, "free_slots_today": 0, "upcoming": []}
                                else:
                                    data = {}
                                route.fulfill(json=data)

                            context.route("**/api/**", respond)
                            page = context.new_page()
                            page.goto(f"http://127.0.0.1:{self.servers[0][0].server_port}/admin/")
                            page.get_by_role("button", name="Услуги", exact=True).click()
                            page.get_by_role("button", name="Добавить услугу").click()
                            create = page.locator("[data-service-list] form").filter(has=page.get_by_role("heading", name="Новая услуга"))
                            create.locator('[name="title"]').fill("Тестовая услуга")
                            create.get_by_label("Порядок отображения").fill("4")
                            create.locator('input[type="file"]').set_input_files({"name": "guide.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7\ntest"})
                            create.get_by_role("button", name="Сохранить").click()
                            edit = page.locator("[data-service-list] form").filter(has=page.get_by_role("heading", name="Тестовая услуга"))
                            expect(edit.get_by_text("guide.pdf")).to_be_visible()
                            self.assertEqual(uploads, ["guide.pdf"])
                            self.assertEqual(page.evaluate("window.uploadBytes"), list(b"%PDF-1.7\ntest"))
                            self.assertIsNone(writes[0]["price_cents"])
                            self.assertEqual(writes[0]["sort_order"], 4)
                            self.assertEqual(writes[0]["attachment_id"], services[0]["attachment_id"])
                            edit.locator('[name="price_rubles"]').fill("0")
                            edit.get_by_label("Порядок отображения").fill("2")
                            edit.get_by_role("button", name="Удалить файл").click()
                            edit.get_by_role("button", name="Сохранить").click()
                            expect(page.locator("[data-console-notification]")).to_contain_text("Изменения сохранены")
                            self.assertEqual(writes[1]["price_cents"], 0)
                            self.assertEqual(writes[1]["sort_order"], 2)
                            self.assertIsNone(writes[1]["attachment_id"])
                            self.assertEqual(len(uploads), 1)
                        finally:
                            context.close()
                    finally:
                        browser.close()

    def test_client_card_without_price_shows_only_title(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        context = browser.new_context(viewport={"width": 390, "height": 844})
                        try:
                            use_mock_telegram_sdk(context)
                            context.add_init_script("window.Telegram = {WebApp: {initData: '', ready() {}, onEvent() {}}};")
                            services = [{"id": 1, "type": "consultation", "title": "Без цены", "description": "Описание", "price_cents": None, "consultation_minutes": 60},
                                        {"id": 2, "type": "consultation", "title": "Нулевая цена", "description": "Описание", "price_cents": 0, "currency": "RUB"}]
                            def respond(route):
                                path = urlsplit(route.request.url).path
                                route.fulfill(json={"client": {"id": 1}, "access": {"cabinet": False, "habits": False}}
                                              if path.endswith("/bootstrap") else {"services": services})
                            context.route("**/api/**", respond)
                            page = context.new_page()
                            page.goto(f"http://127.0.0.1:{self.servers[1][0].server_port}/miniapp/")
                            card = page.get_by_role("button", name="Выбрать услугу: Без цены")
                            expect(card).to_be_visible()
                            self.assertEqual(card.inner_text().strip(), "Без цены")
                            expect(page.get_by_role("button", name="Выбрать услугу: Нулевая цена")).to_contain_text("0")
                        finally:
                            context.close()
                    finally:
                        browser.close()
