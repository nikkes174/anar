"""Service-card interaction regression. Run with uv run python -m unittest tests.browser_service_cards."""
import json
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from tests.browser_client_navigation import StaticMiniApp
from tests.browser_telegram_mock import use_mock_telegram_sdk


class ServiceCardsBrowserTest(unittest.TestCase):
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

    def test_touch_scroll_does_not_select_a_service(self):
        services = [{"id": n, "type": "consultation", "title": f"Консультация {n}",
                     "description": "Описание", "price_cents": 700000, "currency": "RUB",
                     "consultation_minutes": 60} for n in range(1, 15)]
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
                try:
                    use_mock_telegram_sdk(context)
                    context.add_init_script("""window.hapticEvents = [];
                      window.Telegram = {WebApp: {platform: 'android', initData: '', ready() {}, onEvent() {},
                        requestFullscreen() {}, isVersionAtLeast() {return true;},
                        HapticFeedback: {impactOccurred(style) {window.hapticEvents.push(style);}}}};""")

                    def respond(route):
                        path = urlsplit(route.request.url).path
                        data = ({"client": {"id": 1}, "access": {"cabinet": False, "habits": False}}
                                if path.endswith("/bootstrap") else {"services": services})
                        route.fulfill(json=data)

                    context.route("**/api/**", respond)
                    page = context.new_page()
                    page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                    card = page.get_by_role("button", name="Выбрать услугу: Консультация 2")
                    expect(card).to_be_visible()
                    box = card.bounding_box()
                    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
                    cdp = context.new_cdp_session(page)
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
                    for step in range(1, 9):
                        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove",
                            "touchPoints": [{"x": x, "y": y - step * 18}]})
                        page.wait_for_timeout(16)
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                    page.wait_for_function("document.querySelector('.miniapp-main').scrollTop > 30")
                    expect(page.get_by_role("button", name="Выбрать услугу: Консультация 1", exact=True)).to_have_count(1)
                    self.assertEqual(page.evaluate("window.hapticEvents"), [])
                finally:
                    context.close()
            finally:
                browser.close()

    def test_cards_and_optional_haptics(self):
        services = [
            {"id": 1, "type": "consultation", "title": "Разовая консультация",
             "description": "Описание консультации", "price_cents": 700000, "currency": "RUB",
             "consultation_minutes": 60},
            {"id": 2, "type": "accompaniment", "title": "Сопровождение",
             "description": "Описание сопровождения", "price_cents": 1000000, "currency": "RUB",
             "duration_days": 30},
        ]
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    for mode in ("supported", "missing", "throws"):
                        with self.subTest(engine=engine, haptics=mode):
                            context = browser.new_context(viewport={"width": 390, "height": 844},
                                                          has_touch=True)
                            try:
                                use_mock_telegram_sdk(context)
                                context.add_init_script("""window.hapticEvents = [];
                                  const mode = %s;
                                  const feedback = {impactOccurred(style) {
                                    window.hapticEvents.push(style);
                                    if (mode === 'throws') throw new Error('Unavailable');
                                  }};
                                  window.Telegram = {WebApp: {
                                    platform: 'ios', initData: '', ready() {}, onEvent() {},
                                    requestFullscreen() {}, isVersionAtLeast() {return true;},
                                    ...(mode === 'missing' ? {} : {HapticFeedback: feedback})
                                  }};
                                """ % json.dumps(mode))

                                def respond(route):
                                    path = urlsplit(route.request.url).path
                                    if path.endswith("/bootstrap"):
                                        data = {"client": {"id": 1, "first_name": "Тест"},
                                                "access": {"cabinet": False, "habits": False}}
                                    elif path.endswith("/services"):
                                        data = {"services": services}
                                    elif path.endswith("/availability"):
                                        data = {"dates": []}
                                    else:
                                        data = {}
                                    route.fulfill(json=data)

                                context.route("**/api/**", respond)
                                page = context.new_page()
                                errors = []
                                page.on("pageerror", lambda error: errors.append(str(error)))
                                page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                                consultation = page.get_by_role("button", name="Выбрать услугу: Разовая консультация")
                                accompaniment = page.get_by_role("button", name="Выбрать услугу: Сопровождение")
                                expect(consultation).to_be_visible()
                                expect(consultation).to_have_accessible_description(
                                    "7 000 ₽ 60 минут")
                                expect(consultation.locator("button")).to_have_count(0)
                                consultation.tap()
                                expect(page.get_by_role("heading", name="Выберите время")).to_be_visible()
                                expected = [] if mode == "missing" else ["soft"]
                                self.assertEqual(page.evaluate("window.hapticEvents"), expected)
                                page.get_by_role("button", name="Назад").click()
                                self.assertEqual(page.evaluate("window.hapticEvents"), expected * 2)
                                accompaniment.press("Enter")
                                expect(page.get_by_role("button", name="Оставить заявку")).to_be_visible()
                                self.assertEqual(page.evaluate("window.hapticEvents"), expected * 3)
                                self.assertEqual(errors, [])
                            finally:
                                context.close()
                finally:
                    browser.close()

    def test_disclosure_is_independent_and_only_one_is_open(self):
        services = [
            {"id": 1, "type": "consultation", "title": "Разовая консультация",
             "description": "Первый абзац.\n• Первый пункт", "price_cents": 700000,
             "currency": "RUB", "consultation_minutes": 60},
            {"id": 2, "type": "accompaniment", "title": "Сопровождение",
             "description": "Второе описание", "price_cents": 1000000,
             "currency": "RUB", "duration_days": 30},
            {"id": 3, "type": "consultation", "title": "Без описания",
             "description": "", "price_cents": 123456, "currency": "RUB"},
        ]
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    for width in (320, 1440):
                        with self.subTest(engine=engine, width=width):
                            context = browser.new_context(viewport={"width": width, "height": 850})
                            try:
                                use_mock_telegram_sdk(context)
                                context.add_init_script("""window.hapticEvents = [];
                                  window.Telegram = {WebApp: {platform: 'ios', initData: '', ready() {},
                                    onEvent() {}, requestFullscreen() {}, isVersionAtLeast() {return true;},
                                    HapticFeedback: {impactOccurred(s) {window.hapticEvents.push(s);}}}};""")

                                def respond(route):
                                    path = urlsplit(route.request.url).path
                                    data = ({"client": {"id": 1}, "access": {"cabinet": False, "habits": False}}
                                            if path.endswith("/bootstrap") else {"services": services})
                                    route.fulfill(json=data)

                                context.route("**/api/**", respond)
                                page = context.new_page()
                                page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                                first = page.locator('button[aria-controls="service-description-1"]')
                                second = page.locator('button[aria-controls="service-description-2"]')
                                expect(first).to_be_visible()
                                expect(first).to_have_accessible_name("Подробнее: Разовая консультация")
                                expect(first).to_have_attribute("aria-expanded", "false")
                                expect(page.get_by_text("Первый абзац.", exact=False)).to_be_hidden()
                                expect(page.get_by_role("button", name="Подробнее: Без описания")).to_have_count(0)
                                screenshot_dir = os.environ.get("ANAR_SERVICE_SCREENSHOT_DIR")
                                if screenshot_dir:
                                    target = Path(screenshot_dir)
                                    target.mkdir(parents=True, exist_ok=True)
                                    page.screenshot(path=str(target / f"{engine}-{width}-compact.png"), animations="disabled")
                                first.press("Enter")
                                expect(first).to_have_attribute("aria-expanded", "true")
                                expect(page.get_by_text("Первый абзац.", exact=False)).to_be_visible()
                                expect(page.get_by_role("heading", name="Выберите услугу")).to_be_visible()
                                self.assertEqual(page.evaluate("window.hapticEvents"), ["soft"])
                                second.click()
                                expect(first).to_have_attribute("aria-expanded", "false")
                                expect(second).to_have_attribute("aria-expanded", "true")
                                expect(page.get_by_text("Первый абзац.", exact=False)).to_be_hidden()
                                expect(page.get_by_text("Второе описание", exact=True)).to_be_visible()
                                self.assertEqual(page.evaluate("window.hapticEvents"), ["soft"] * 2)
                                page.emulate_media(reduced_motion="reduce")
                                self.assertEqual(page.locator('#service-description-2').evaluate(
                                    "el => getComputedStyle(el).animationName"), "none")
                                self.assertLessEqual(second.locator("svg").evaluate(
                                    "el => parseFloat(getComputedStyle(el).transitionDuration)"), 0.001)
                                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                                for card in page.locator(".miniapp-service-card").all():
                                    self.assertTrue(card.evaluate("el => el.scrollWidth <= el.clientWidth + 1"))
                                if screenshot_dir:
                                    page.screenshot(path=str(target / f"{engine}-{width}-expanded.png"), animations="disabled")
                                page.get_by_role("button", name="Выбрать услугу: Сопровождение").click()
                                expect(page.get_by_role("button", name="Оставить заявку")).to_be_visible()
                                self.assertEqual(page.evaluate("window.hapticEvents"), ["soft"] * 3)
                            finally:
                                context.close()
                finally:
                    browser.close()
