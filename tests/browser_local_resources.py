"""Offline frontend smoke with the real vendored Telegram SDK and a synthetic bridge.

Run with uv run python -m unittest tests.browser_local_resources.
"""
import os
import socket
import threading
import time
import unittest
from urllib.parse import urlencode, urlsplit
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
import uvicorn


class LocalResourcesBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Serve the actual versioned bundles and CSP without connecting to a database.
        with patch.dict(os.environ, {"APP_ENV": "testing", "MINIAPP_DATABASE_URL": ""}):
            from miniapp.api import create_app
            from miniapp.config import CoreSettings
            app = create_app(CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": ""}))
        cls.socket = socket.socket()
        cls.socket.bind(("127.0.0.1", 0))
        cls.socket.listen()
        cls.base = f"http://127.0.0.1:{cls.socket.getsockname()[1]}"
        cls.server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        cls.thread = threading.Thread(target=cls.server.run, kwargs={"sockets": [cls.socket]}, daemon=True)
        cls.thread.start()
        deadline = time.monotonic() + 10
        while not cls.server.started and cls.thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.02)
        if not cls.server.started:
            raise RuntimeError("Local test server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        cls.socket.close()

    def test_sdk_fonts_safe_area_and_retry_without_external_resources(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    context = browser.new_context(viewport={"width": 390, "height": 844},
                                                  is_mobile=True, has_touch=True)
                    try:
                        context.add_init_script("""window.bridgeMessages = [];
                          window.TelegramWebviewProxy = {postEvent: (name, data) =>
                            window.bridgeMessages.push([name, data])};""")
                        external, requests = [], []
                        failing = [True]

                        def route_request(route):
                            url = route.request.url
                            requests.append(url)
                            if not url.startswith(self.base + "/"):
                                external.append(url)
                                route.abort()
                                return
                            path = urlsplit(url).path
                            if not path.startswith("/api/"):
                                route.continue_()
                            elif failing[0]:
                                route.abort()
                            elif path.endswith("/bootstrap"):
                                route.fulfill(json={"client": {"id": 1, "first_name": "Тест"},
                                                    "access": {"cabinet": True, "accompaniment": False}, "contacts": {}})
                            elif path.endswith("/services"):
                                route.fulfill(json={"services": []})
                            else:
                                route.fulfill(json={"program": None, "next_appointment": None, "tasks_today": []})

                        context.route("**/*", route_request)
                        init = urlencode({"user": '{"id":123,"first_name":"Тест"}', "auth_date": "1700000000", "hash": "synthetic"})
                        fragment = urlencode({"tgWebAppData": init, "tgWebAppVersion": "8.0", "tgWebAppPlatform": "ios"})
                        page = context.new_page()
                        page.goto(self.base + "/miniapp/#" + fragment, wait_until="domcontentloaded")
                        expect(page.get_by_role("alertdialog")).to_be_visible()
                        failing[0] = False
                        page.get_by_role("button", name="Повторить").click()
                        expect(page.get_by_role("navigation", name="Разделы кабинета")).to_be_visible()
                        self.assertIn("web_app_request_fullscreen", page.evaluate("window.bridgeMessages.map(x => x[0])"))
                        page.evaluate("""() => {
                          const bridge = window.Telegram.WebView;
                          bridge.receiveEvent('safe_area_changed', {top: 47, bottom: 34, left: 0, right: 0});
                          bridge.receiveEvent('content_safe_area_changed', {top: 48, bottom: 0, left: 0, right: 0});
                          bridge.receiveEvent('fullscreen_changed', {is_fullscreen: true});
                        }""")
                        self.assertEqual(page.evaluate("Telegram.WebApp.safeAreaInset.top + Telegram.WebApp.contentSafeAreaInset.top"), 95)
                        self.assertTrue(page.evaluate("Telegram.WebApp.isFullscreen"))
                        self.assertTrue(page.evaluate("""async () => {
                          const fonts = await document.fonts.load('400 16px Manrope', 'Привет');
                          return fonts.length > 0 && fonts.every(font => font.status === 'loaded');
                        }"""))
                        self.assertTrue(any("manrope-cyrillic.woff2" in url for url in requests))
                        self.assertEqual(external, [])
                    finally:
                        context.close()
                        browser.close()

    def test_admin_bundle_and_startup_retry_without_external_resources(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    context = browser.new_context(viewport={"width": 390, "height": 844})
                    try:
                        external, requests = [], []
                        failing = [True]

                        def respond(route):
                            url = route.request.url
                            requests.append(url)
                            if not url.startswith(self.base + "/"):
                                external.append(url)
                                route.abort()
                            elif not urlsplit(url).path.startswith("/api/"):
                                route.continue_()
                            elif failing[0]:
                                route.abort()
                            elif urlsplit(url).path.endswith("/auth/me"):
                                route.fulfill(json={"csrf_token": "synthetic"})
                            else:
                                route.fulfill(json={"today_appointments": 0, "upcoming_appointments": 0,
                                                    "free_slots_today": 0, "upcoming": []})

                        context.route("**/*", respond)
                        page = context.new_page()
                        response = page.goto(self.base + "/admin/", wait_until="domcontentloaded")
                        self.assertIn("script-src 'self'", response.headers["content-security-policy"])
                        expect(page.get_by_role("alertdialog")).to_be_visible()
                        failing[0] = False
                        page.get_by_role("button", name="Повторить").click()
                        expect(page.get_by_role("heading", name="Обзор", exact=True).first).to_be_visible()
                        self.assertTrue(page.evaluate("""async () => {
                          const fonts = await Promise.all([document.fonts.load('400 16px Manrope', 'Привет'),
                            document.fonts.load('400 16px Unbounded', 'ANAR')]);
                          return fonts.every(face => face.length && face.every(font => font.status === 'loaded'));
                        }"""))
                        self.assertTrue(any("/admin/assets/" in url and url.endswith("/telegram-web-app.js") for url in requests))
                        self.assertTrue(any("/admin/assets/" in url and url.endswith("/manrope-cyrillic.woff2") for url in requests))
                        self.assertEqual(external, [])
                    finally:
                        context.close()
                        browser.close()
