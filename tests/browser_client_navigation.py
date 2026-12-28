"""Client navigation browser regression. Run with uv run python -m unittest tests.browser_client_navigation.

Set ANAR_NAV_SCREENSHOT_DIR to save viewport screenshots and ANAR_NAV_VIDEO_DIR
to record the 390px paid startup. All API responses are synthetic.
"""
import base64
import mimetypes
import os
import re
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from tests.browser_telegram_mock import use_mock_telegram_sdk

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
    def visual_context(self, browser, engine, width, dpr, mode="webgl", paid=True, reduced_motion=False):
        context = browser.new_context(viewport={"width": width, "height": 844 if width < 768 else 1000},
                                      device_scale_factor=dpr, is_mobile=width < 768, has_touch=width < 768,
                                      reduced_motion="reduce" if reduced_motion else "no-preference")
        use_mock_telegram_sdk(context)
        platform = "ios" if engine == "webkit" else ("android" if width < 768 else "tdesktop")
        context.add_init_script("""window.Telegram = { WebApp: {
          platform: '%s', initData: 'synthetic', isFullscreen: true,
          safeAreaInset: {top: 47, bottom: 34, left: 0, right: 0},
          contentSafeAreaInset: {top: 48, bottom: 0, left: 0, right: 0},
          onEvent() {}, ready() {}, requestFullscreen() {}, isVersionAtLeast() {return true;}
        }};""" % platform)
        if mode == "fallback":
            context.add_init_script("""const getContext = HTMLCanvasElement.prototype.getContext;
              HTMLCanvasElement.prototype.getContext = function(type, ...args) {
                return type === 'webgl2' ? null : getContext.call(this, type, ...args);
              };""")
        elif mode == "failure":
            context.add_init_script("""window.failGlassFrame = true; window.glFrames = 0;
              const draw = WebGL2RenderingContext.prototype.drawArrays;
              const getError = WebGL2RenderingContext.prototype.getError;
              WebGL2RenderingContext.prototype.drawArrays = function(...args) {
                window.glFrames++;
                if (!window.failGlassFrame) return draw.apply(this, args);
              };
              WebGL2RenderingContext.prototype.getError = function() {
                return window.failGlassFrame ? this.INVALID_OPERATION : getError.call(this);
              };""")
        context.route("https://**/*", lambda route: route.abort())

        def respond(route):
            path = urlsplit(route.request.url).path
            data = {
                "/api/miniapp/bootstrap": {"client": {"id": 1, "first_name": "Тест"},
                    "access": {"cabinet": True, "accompaniment": paid, "habits": paid}, "contacts": {}},
                "/api/miniapp/services": {"services": []},
                "/api/miniapp/cabinet/summary": {"program": None, "next_appointment": None, "tasks_today": []},
                "/api/miniapp/cabinet/materials": {"materials": []},
                "/api/miniapp/cabinet/profile": {"first_name": "Тест", "notifications_enabled": True},
                "/api/miniapp/cabinet/appointments": {"appointments": []},
                "/api/miniapp/cabinet/orders": {"orders": []},
                "/api/miniapp/cabinet/tasks": {"tasks": []},
                "/api/miniapp/cabinet/progress": {"programs": []},
                "/api/miniapp/habits": {"today": "2026-01-15", "date": "2026-01-15", "habits": [], "week": []},
            }.get(path)
            if data is None:
                route.fulfill(status=404, json={"detail": "Not found"})
            else:
                route.fulfill(json=data)

        context.route("**/api/**", respond)
        return context

    def assert_selection_geometry(self, page, nav):
        self.assert_lens_settled(page)
        geometry = nav.evaluate("""nav => {
          const selected = nav.querySelectorAll('.miniapp-nav-item[aria-current="page"]');
          if (selected.length !== 1) throw Error('Expected one active tab');
          const button = selected[0], lens = nav.querySelector('.liquid-nav__lens');
          const label = button.querySelector('.miniapp-nav-label');
          const range = document.createRange(); range.selectNodeContents(label);
          const rect = r => ({left:r.left, right:r.right, top:r.top, bottom:r.bottom});
          const a = button.getBoundingClientRect(), l = lens.getBoundingClientRect();
          const s = getComputedStyle(lens), b = getComputedStyle(button);
          const text = getComputedStyle(label);
          const habits = nav.querySelector('[data-cabinet-tab="habits"]') ||
            [...nav.querySelectorAll('.miniapp-nav-item')].find(x => x.textContent.includes('Привычки'));
          const h = habits?.getBoundingClientRect(), n = nav.getBoundingClientRect();
          return {button:rect(a), lens:rect(l), text:rect(range.getBoundingClientRect()),
            icon:rect(button.querySelector('.miniapp-nav-icon').getBoundingClientRect()),
            lines:range.getClientRects().length, opacity:s.opacity, background:s.backgroundImage,
            radius:s.borderTopLeftRadius, border:s.borderTopWidth, borderColor:s.borderTopColor,
            blur:s.backdropFilter || s.webkitBackdropFilter, shadow:s.boxShadow,
            color:text.color, weight:text.fontWeight, buttonWeight:b.fontWeight,
            center:h ? (h.left+h.right-n.left-n.right)/2 : null};
        }""")
        self.assertEqual(geometry["opacity"], "1")
        self.assertIn("gradient", geometry["background"])
        self.assertIn("rgba(", geometry["background"])
        self.assertEqual(geometry["radius"], "22px")
        self.assertEqual(geometry["border"], "1px")
        self.assertIn("rgba(", geometry["borderColor"])
        self.assertIn("blur(3px)", geometry["blur"])
        self.assertNotEqual(geometry["shadow"], "none")
        self.assertEqual(geometry["color"], "rgb(255, 255, 255)")
        self.assertEqual(geometry["weight"], "600")
        self.assertEqual(geometry["buttonWeight"], "600")
        self.assertEqual(geometry["lines"], 1)
        a, lens = geometry["button"], geometry["lens"]
        inset_x, inset_y = (1, 3) if page.viewport_size["width"] <= 340 else (3, 5)
        for side, inset in (("left", inset_x), ("right", -inset_x), ("top", inset_y), ("bottom", -inset_y)):
            self.assertAlmostEqual(lens[side], a[side] + inset, delta=1, msg=side)
        for element in ("text", "icon"):
            bounds = geometry[element]
            for container in (a, lens):
                self.assertGreaterEqual(bounds["left"], container["left"] - 1, (element, geometry))
                self.assertLessEqual(bounds["right"], container["right"] + 1, (element, geometry))
                self.assertGreaterEqual(bounds["top"], container["top"] - 1, (element, geometry))
                self.assertLessEqual(bounds["bottom"], container["bottom"] + 1, (element, geometry))
        if geometry["center"] is not None:
            self.assertLess(abs(geometry["center"]), 1, "Central tab must be centered")

    def selection_pixels(self, page, nav, filename=None):
        self.assert_selection_geometry(page, nav)
        page.wait_for_function("""() => {
          const nav = document.querySelector('.miniapp-bottom-nav');
          return !nav.getAnimations({subtree:true}).some(a => a.playState === 'running');
        }""")
        shot = nav.screenshot(scale="css", animations="disabled")
        if filename:
            filename.parent.mkdir(parents=True, exist_ok=True)
            filename.write_bytes(shot)
        # Capture the surface under the actual text while preserving its shadow
        # and layout. Sampling the lens edge measures the highlight instead.
        style = page.add_style_tag(content='''
          .miniapp-nav-item[aria-current="page"] .miniapp-nav-label {
            -webkit-text-fill-color: transparent !important;
          }
        ''')
        try:
            surface = nav.screenshot(scale="css", animations="disabled")
        finally:
            style.evaluate("el => el.remove()")
        geometry = nav.evaluate("""nav => {
          const n=nav.getBoundingClientRect();
          const range=document.createRange();
          range.selectNodeContents(nav.querySelector('[aria-current="page"] .miniapp-nav-label'));
          const label=range.getBoundingClientRect();
          return {x:label.left-n.left,y:label.top-n.top,w:label.width,h:label.height,nx:n.width,ny:n.height};
        }""")
        pixels = page.evaluate("""async ({png,g}) => {
          const image=new Image(); image.src='data:image/png;base64,'+png; await image.decode();
          const canvas=document.createElement('canvas'); canvas.width=image.width; canvas.height=image.height;
          const ctx=canvas.getContext('2d'); ctx.drawImage(image,0,0);
          return [.25,.5,.75].map(x=>{
            const px=Math.round((g.x+g.w*x)*image.width/g.nx);
            const py=Math.round((g.y+g.h*.5)*image.height/g.ny);
            return [...ctx.getImageData(px,py,1,1).data];
          });
        }""", {"png": base64.b64encode(surface).decode("ascii"), "g": geometry})
        for r, g, b, a in pixels:
            self.assertEqual(a, 255)
            self.assertGreater(b, r, pixels)
            self.assertGreater(b, g, pixels)
            # White labels must remain legible over the actual composited surface.
            channels = [v / 255 for v in (r, g, b)]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
            luminance = sum(v * w for v, w in zip(linear, (.2126, .7152, .0722)))
            self.assertGreaterEqual(1.05 / (luminance + .05), 4.5, pixels)
        return pixels

    def assert_similar_glass(self, first, second):
        # The background is animated and the lens transmits it. Compare the
        # composited surfaces with a tolerance for the underlying DNA frame.
        distance = sum(abs(a - b) for p, q in zip(first, second)
                       for a, b in zip(p[:3], q[:3])) / (len(first) * 3)
        self.assertLessEqual(distance, 45, (first, second))

    def test_selection_pixels_across_devices_and_renderers(self):
        output_dir = os.environ.get("ANAR_NAV_SELECTION_DIR")
        output = Path(output_dir) if output_dir else None
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    for width in (320, 360, 375, 390, 430, 1440):
                        for dpr in (1, 2, 3):
                            for paid in (False, True):
                                reference = {}
                                for mode in ("webgl", "fallback"):
                                    with self.subTest(engine=engine, width=width, dpr=dpr, paid=paid, mode=mode):
                                        context = self.visual_context(browser, engine, width, dpr, mode, paid, True)
                                        try:
                                            page = context.new_page()
                                            page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                                            nav = page.get_by_role("navigation", name="Разделы кабинета")
                                            expect(nav).to_have_attribute("data-glass-mode", mode)
                                            if mode == "webgl":
                                                expect(nav).to_have_attribute("data-glass-ready", "")
                                            else:
                                                expect(nav).not_to_have_attribute("data-glass-ready", "")
                                            tabs = [("home", "Главная"), ("materials", "Материалы")]
                                            if paid:
                                                tabs.append(("habits", "Привычки"))
                                            tabs.extend([("profile", "Профиль"), ("more", "Ещё")])
                                            expect(nav.locator(".miniapp-nav-item")).to_have_count(len(tabs))
                                            for key, label in tabs:
                                                if key == "more":
                                                    nav.get_by_role("button", name=label, exact=True).click()
                                                    nav.get_by_role("button", name="Услуги", exact=True).click()
                                                elif key != "home":
                                                    nav.get_by_role("button", name=label, exact=True).click()
                                                selected = nav.get_by_role("button", name=label, exact=True)
                                                expect(selected).to_have_attribute("aria-current", "page")
                                                self.assert_selection_geometry(page, nav)
                                                sample = paid and ((engine == "webkit" and width == 390 and dpr == 3) or
                                                                   (engine == "chromium" and width == 1440 and dpr == 1))
                                                if sample:
                                                    filename = output / f"{engine}-{width}-dpr{dpr}-{mode}-{key}.png" if output else None
                                                    pixels = self.selection_pixels(page, nav, filename)
                                                    if mode == "webgl":
                                                        reference[key] = pixels
                                                    else:
                                                        self.assert_similar_glass(reference[key], pixels)
                                        finally:
                                            context.close()
                finally:
                    browser.close()

    def test_selection_survives_failed_render_and_context_loss(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        context = self.visual_context(browser, engine, 390, 3, "failure")
                        try:
                            page = context.new_page()
                            page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                            nav = page.get_by_role("navigation", name="Разделы кабинета")
                            expect(nav).to_have_attribute("data-glass-mode", "webgl")
                            page.wait_for_function("window.glFrames > 0")
                            expect(nav).not_to_have_attribute("data-glass-ready", "")
                            failed = self.selection_pixels(page, nav)
                            page.evaluate("window.failGlassFrame = false")
                            nav.get_by_role("button", name="Привычки", exact=True).click()
                            expect(nav).to_have_attribute("data-glass-ready", "")
                            expect(nav.get_by_role("button", name="Привычки", exact=True)).to_have_attribute("aria-current", "page")
                            self.selection_pixels(page, nav)
                            nav.get_by_role("button", name="Главная", exact=True).click()
                            ready = self.selection_pixels(page, nav)
                            # The lens is translucent; moving DNA changes the
                            # pixels beneath it. Both states must remain legible.
                            self.assert_similar_glass(failed, ready)
                            supported = page.evaluate("""() => {
                              const gl = document.querySelector('.liquid-nav__canvas').getContext('webgl2');
                              window.testLoss = gl?.getExtension('WEBGL_lose_context');
                              if (!window.testLoss) return false;
                              window.testLoss.loseContext(); return true;
                            }""")
                            self.assertTrue(supported, "WebGL loss extension is required")
                            expect(nav).to_have_attribute("data-glass-mode", "fallback")
                            lost = self.selection_pixels(page, nav)
                            self.assert_similar_glass(lost, ready)
                        finally:
                            context.close()
                    finally:
                        browser.close()

    def assert_central_tab_colors(self, nav):
        home = nav.get_by_role("button", name="Главная", exact=True)
        materials = nav.get_by_role("button", name="Материалы", exact=True)
        habits = nav.get_by_role("button", name="Привычки", exact=True)
        self.assert_lens_settled(nav.page)
        expect(home).to_have_css("color", "rgb(255, 255, 255)")
        active = home.evaluate("el => getComputedStyle(el).color")
        inactive = materials.evaluate("el => getComputedStyle(el).color")
        for color, state in ((inactive, "inactive"), (active, "active")):
            if state == "active":
                habits.click()
                expect(habits).to_have_attribute("aria-current", "page")
                self.assert_lens_settled(nav.page)
            expect(habits).to_have_css("color", color)
            expect(habits.locator(".miniapp-nav-label")).to_have_css("color", color)
            expect(habits.locator(".miniapp-nav-icon svg")).to_have_css("stroke", color)
        home.click()
        expect(home).to_have_attribute("aria-current", "page")
        self.assert_lens_settled(nav.page)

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
        options = {"viewport": {"width": width, "height": height}}
        video_dir = os.environ.get("ANAR_NAV_VIDEO_DIR") if width == 390 and paid else None
        if video_dir:
            video_directory = Path(video_dir) / engine
            video_directory.mkdir(parents=True, exist_ok=True)
        context = browser.new_context(**options)
        use_mock_telegram_sdk(context)
        errors, forbidden_requests = [], []
        page = None
        try:
            context.add_init_script("""window.Telegram = { WebApp: {
              platform: 'ios', initData: 'synthetic', isFullscreen: true,
              safeAreaInset: {top: 47, bottom: 34, left: 0, right: 0},
              contentSafeAreaInset: {top: 48, bottom: 0, left: 0, right: 0},
              onEvent() {}, ready() {}, requestFullscreen() {}, isVersionAtLeast() {return true;}
            }};""")
            if width == 390 and paid:
                context.add_init_script("""window.revealEvents = 0;
                  new MutationObserver(records => {
                    for (const record of records) {
                      if (record.type === 'attributes' && record.target.classList.contains('screen-reveal-item')) window.revealEvents++;
                    }
                  }).observe(document, {subtree: true, attributes: true, attributeFilter: ['class']});
                """)
            context.route("https://**/*", lambda route: route.abort())

            def respond(route):
                path = urlsplit(route.request.url).path
                responses = {
                    "/api/miniapp/bootstrap": {"client": {"id": 1, "first_name": "Тест", "timezone": "Europe/Moscow"},
                        "access": {"cabinet": True, "accompaniment": paid, "habits": paid}, "contacts": {}},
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
            if video_dir:
                video_context = browser.new_context(**options, record_video_dir=str(video_directory),
                    record_video_size={"width": width, "height": height})
                use_mock_telegram_sdk(video_context)
                video_page = None
                try:
                    video_context.add_init_script("""window.Telegram = { WebApp: {
                      platform: 'ios', initData: 'synthetic', isFullscreen: true,
                      safeAreaInset: {top: 47, bottom: 34, left: 0, right: 0},
                      contentSafeAreaInset: {top: 48, bottom: 0, left: 0, right: 0},
                      onEvent() {}, ready() {}, requestFullscreen() {}, isVersionAtLeast() {return true;}
                    }};""")
                    video_context.route("https://**/*", lambda route: route.abort())
                    video_context.route("**/api/**", respond)
                    video_page = video_context.new_page()
                    video_page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                    expect(video_page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
                    video_page.wait_for_function("""() => !document.querySelector('.screen-reveal-item, .screen-reveal-particles')
                      && !document.querySelector('.miniapp-bottom-nav').getAnimations().length""")
                    video_page.wait_for_timeout(200)  # Hold the completed frame for the recording.
                finally:
                    video_context.close()
                if video_page and video_page.video:
                    Path(video_page.video.path()).replace(video_directory / "startup.webm")
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
            nav = page.get_by_role("navigation", name="Разделы кабинета")
            expect(nav).to_be_visible()
            expect(nav).to_have_attribute("data-glass-mode", "webgl")
            expect(nav).to_have_attribute("data-glass-ready", "")
            original_nav = nav.element_handle()
            self.assertIsNotNone(original_nav)
            self.assertEqual(nav.locator("canvas.liquid-nav__canvas").count(), 1)
            expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
            buttons = nav.locator(".miniapp-nav-item")
            expected = ["Главная", "Материалы", *(["Привычки"] if paid else []), "Профиль", "Ещё"]
            expect(buttons).to_have_count(len(expected))
            expect(nav).to_have_attribute("data-tab-count", str(len(expected)))
            for i, label in enumerate(expected):
                expect(buttons.nth(i)).to_have_accessible_name(label)
            home = nav.get_by_role("button", name="Главная")
            expect(home).to_have_attribute("aria-current", "page")
            self.assertNotEqual(home.evaluate("el => getComputedStyle(el).color"),
                                nav.get_by_role("button", name="Материалы").evaluate("el => getComputedStyle(el).color"))
            self.assertEqual(nav.locator(".miniapp-nav-item--central").count(), int(paid))
            if paid:
                expect(nav.locator(".miniapp-nav-item--central")).to_have_accessible_name("Привычки")
            self.assertNotRegex(page.title(), re.compile("Анар|Сулейманов", re.I))
            self.assertNotRegex(page.locator('meta[name="description"]').get_attribute("content") or "",
                                re.compile("Анар|Сулейманов", re.I))
            self.assertNotRegex(page.locator("body").inner_text(), re.compile("Анар|Сулейманов", re.I))
            page.wait_for_function("""() => !document.querySelector('.screen-reveal-item, .screen-reveal-particles')
              && !document.querySelector('.miniapp-bottom-nav').getAnimations().length""")
            if width == 390 and paid:
                self.assertGreater(page.evaluate("window.revealEvents"), 0, "Initial content should reveal")
                before = page.evaluate("window.revealEvents")
                with page.expect_response(lambda response: response.url.endswith("/api/miniapp/cabinet/summary")) as refresh:
                    home.click()
                self.assertTrue(refresh.value.ok)
                page.wait_for_function("!document.querySelector('.screen-reveal-item, .screen-reveal-particles')")
                self.assertEqual(page.evaluate("window.revealEvents"), before, "Same screen must not replay its entrance")
                self.assert_central_tab_colors(nav)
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

            more = nav.get_by_role("button", name="Ещё", exact=True)
            more.click()
            menu = page.locator("#cabinet-more-menu")
            expect(menu).to_be_visible()
            for label in ("Услуги", "Записи", "Задачи", "Прогресс"):
                expect(menu.get_by_role("button", name=label, exact=True)).to_have_count(
                    1 if paid or label in ("Услуги", "Записи") else 0)
            expect(menu.get_by_role("button", name="Материалы", exact=True)).to_have_count(0)
            menu.get_by_role("button", name="Записи", exact=True).click()
            expect(page.get_by_role("heading", name="Мои записи и услуги")).to_be_visible()
            expect(more).to_have_attribute("aria-current", "page")
            self.assertTrue(nav.evaluate("(el, original) => el === original", original_nav))
            self.assert_lens_settled(page)
            more.click()
            expect(menu.get_by_role("button", name="Записи", exact=True)).to_have_attribute("aria-current", "page")
            menu.get_by_role("button", name="Услуги", exact=True).click()
            expect(more).to_have_attribute("aria-current", "page")
            expect(page.get_by_text("Консультация", exact=True)).to_be_visible()
            self.assertTrue(nav.evaluate("(el, original) => el === original", original_nav))
            self.assert_lens_settled(page)
            nav.get_by_role("button", name="Главная", exact=True).click()
            self.assert_lens_settled(page)
            more.click()
            expect(more).to_have_attribute("aria-expanded", "true")
            menu = page.locator("#cabinet-more-menu")
            expect(menu).to_be_visible()
            expect(menu.get_by_role("button", name="Материалы", exact=True)).to_have_count(0)
            page.wait_for_function("""() => {
              const canvas = document.querySelector('.liquid-nav__canvas').getBoundingClientRect();
              const menu = document.querySelector('#cabinet-more-menu').getBoundingClientRect();
              return canvas.top <= menu.top && canvas.bottom >= menu.bottom;
            }""")
            menu.evaluate("el => Promise.all(el.getAnimations().map(animation => animation.finished))")
            menu_box, nav_box = menu.bounding_box(), nav.bounding_box()
            self.assertIsNotNone(menu_box)
            self.assertIsNotNone(nav_box)
            self.assertGreaterEqual(menu_box["x"], 0)
            self.assertGreaterEqual(menu_box["y"], 95)
            self.assertLessEqual(menu_box["x"] + menu_box["width"], width)
            self.assertLessEqual(menu_box["y"] + menu_box["height"], nav_box["y"])
            if output:
                page.wait_for_function("""() => !document.querySelector('.screen-reveal-item, .screen-reveal-particles')
                  && !document.querySelector('.miniapp-bottom-nav').getAnimations().length""")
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
            nav.get_by_role("button", name="Профиль", exact=True).click()
            expect(page.get_by_role("heading", name="Профиль", exact=True)).to_be_visible()
            expect(menu).to_be_hidden()
            expect(nav.get_by_role("button", name="Профиль", exact=True)).to_have_attribute("aria-current", "page")
            nav.get_by_role("button", name="Привычки" if paid else "Материалы", exact=True).click()
            expect(page.get_by_role("heading", name="Мои привычки" if paid else "Материалы", exact=True)).to_be_visible()
            if width == 390 and paid:
                self.assert_spring_motion(page, nav)
                self.assert_context_recovery(page, nav)
                nav.get_by_role("button", name="Профиль", exact=True).click()
                expect(page.locator(".screen-reveal-item").first).to_be_attached()
            original_nav.dispose()
            page.emulate_media(reduced_motion="reduce")
            if width == 390 and paid:
                expect(page.locator(".screen-reveal-item, .screen-reveal-particles")).to_have_count(0)
            page.wait_for_function("""() => {
              const button = document.querySelector('.miniapp-nav-item');
              return matchMedia('(prefers-reduced-motion: reduce)').matches && button
                && parseFloat(getComputedStyle(button).transitionDuration) < 0.01;
            }""")
            if width == 390 and paid:
                nav.get_by_role("button", name="Главная", exact=True).click()
                expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
                expect(page.locator(".screen-reveal-item, .screen-reveal-particles")).to_have_count(0)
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
            self.assert_lens_settled(page)
            self.assertEqual(errors, [])
            self.assertEqual(forbidden_requests, [])
        finally:
            context.close()

    def assert_lens_settled(self, page):
        page.wait_for_function("""() => {
          const active = document.querySelector('.miniapp-nav-item[aria-current="page"]');
          const lens = document.querySelector('.liquid-nav__lens');
          if (!active || !lens) return false;
          const a = active.getBoundingClientRect(), l = lens.getBoundingClientRect();
          const [x, y] = matchMedia('(max-width: 340px)').matches ? [1, 3] : [3, 5];
          return !document.querySelector('.miniapp-bottom-nav').hasAttribute('data-selection-moving') &&
            Math.abs(a.left + x - l.left) < 1 && Math.abs(a.top + y - l.top) < 1 &&
            Math.abs(a.width - 2*x - l.width) < 1 && Math.abs(a.height - 2*y - l.height) < 1;
        }""")

    def assert_context_recovery(self, page, nav):
        supported = page.evaluate("""() => {
          const gl = document.querySelector('.liquid-nav__canvas').getContext('webgl2');
          window.testGlassLoss = gl?.getExtension('WEBGL_lose_context');
          return Boolean(window.testGlassLoss);
        }""")
        self.assertTrue(supported, "WebGL loss extension is required for this regression")
        page.evaluate("window.testGlassLoss.loseContext()")
        expect(nav).to_have_attribute("data-glass-mode", "fallback")
        nav.get_by_role("button", name="Ещё", exact=True).click()
        expect(page.locator("#cabinet-more-menu")).to_be_visible()
        page.keyboard.press("Escape")
        page.evaluate("window.testGlassLoss.restoreContext()")
        expect(nav).to_have_attribute("data-glass-mode", "webgl", timeout=15000)
        expect(nav).to_have_attribute("data-glass-ready", "")
        self.assertEqual(nav.locator("canvas.liquid-nav__canvas").count(), 1)

    def assert_spring_motion(self, page, nav):
        # Observe the real lens while a user changes tabs, without changing the DOM.
        nav.get_by_role("button", name="Профиль", exact=True).click()
        self.assert_lens_settled(page)
        widths = nav.evaluate("""nav => ['Главная','Профиль'].map(name =>
          [...nav.querySelectorAll('.miniapp-nav-item')].find(el => el.textContent.trim() === name)
            .getBoundingClientRect().width)""")
        self.assertLess(abs(widths[0] - widths[1]), 1, "Use equally sized tabs to measure stretch")
        page.evaluate("""() => {
          const lens = document.querySelector('.liquid-nav__lens');
          window.testLensPositions = [lens.getBoundingClientRect().left];
          window.testLensWidths = [lens.getBoundingClientRect().width];
          window.testLensFrameBounds = [];
          window.testLensObserver = new MutationObserver(() => {
            const l = lens.getBoundingClientRect(), n = lens.parentElement.getBoundingClientRect();
            window.testLensPositions.push(l.left);
            window.testLensWidths.push(l.width);
            window.testLensFrameBounds.push([l.left - n.left, n.right - l.right]);
          });
          window.testLensObserver.observe(lens, {attributes: true, attributeFilter: ['style']});
        }""")
        nav.get_by_role("button", name="Главная", exact=True).click()
        self.assert_lens_settled(page)
        positions, observed_widths, frame_bounds = page.evaluate("""() => {
          window.testLensObserver.disconnect();
          return [window.testLensPositions, window.testLensWidths, window.testLensFrameBounds];
        }""")
        self.assertGreater(len(set(round(x) for x in positions)), 2, "Lens should move between tabs")
        inset_x = 1 if page.viewport_size["width"] <= 340 else 3
        self.assertLessEqual(max(observed_widths), (max(widths) - 2 * inset_x) * 1.02 + 1, "Lens stretch exceeds 2%")
        for left, right in frame_bounds:
            self.assertGreater(left, 1, "Lens touches the left frame")
            self.assertGreater(right, 1, "Lens touches the right frame")

    def test_reveal_waits_for_cabinet_data(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    for slow in (False, True):
                        with self.subTest(engine=engine, slow=slow):
                            context = browser.new_context(viewport={"width": 390, "height": 844})
                            use_mock_telegram_sdk(context)
                            try:
                                context.add_init_script("""window.Telegram = {WebApp: {
                                  platform: 'ios', initData: 'synthetic', onEvent() {}, ready() {},
                                  requestFullscreen() {}, isVersionAtLeast() {return true;}
                                }};
                                window.reveals = 0;
                                document.addEventListener('animationstart', event => {
                                  if (event.animationName.startsWith('screen-')) window.reveals++;
                                });""")
                                context.route("https://**/*", lambda route: route.abort())
                                held = []
                                def respond(route):
                                    path = urlsplit(route.request.url).path
                                    if path.endswith("/bootstrap"):
                                        route.fulfill(json={"client": {"id": 1, "first_name": "Тест"},
                                            "access": {"cabinet": True, "accompaniment": False, "habits": False}, "contacts": {}})
                                    elif path.endswith("/services"):
                                        route.fulfill(json={"services": []})
                                    elif path.endswith("/cabinet/summary"):
                                        if slow and not held:
                                            held.append(route)
                                        else:
                                            route.fulfill(json={"program": None, "next_appointment": None, "tasks_today": []})
                                    else:
                                        route.fulfill(status=404, json={"detail": "Not found"})
                                context.route("**/api/**", respond)
                                page = context.new_page()
                                page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                                if slow:
                                    expect(page.locator('dna-loader[aria-label="Загрузка раздела"]')).to_be_visible()
                                    nav = page.get_by_role("navigation", name="Разделы кабинета")
                                    expect(nav).to_be_visible()
                                    page.wait_for_timeout(1100)  # Simulate a slow API response.
                                    self.assertTrue(held)
                                    self.assertEqual(page.evaluate("window.reveals"), 0)
                                    expect(page.get_by_role("heading", name="Главная", exact=True)).to_have_count(0)
                                    held[0].fulfill(json={"program": None, "next_appointment": None, "tasks_today": []})
                                expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
                                if slow:
                                    self.assertEqual(nav.evaluate("el => getComputedStyle(el).opacity"), "1")
                                    self.assertFalse(nav.evaluate("""el => el.getAnimations().some(animation =>
                                      animation.effect?.getKeyframes().some(frame => 'opacity' in frame))"""),
                                      "Already visible navigation must not fade out when content arrives")
                                page.wait_for_function("window.reveals > 0")
                                page.wait_for_function("!document.querySelector('.screen-reveal-item, .screen-reveal-particles')")
                                before = page.evaluate("window.reveals")
                                with page.expect_response(lambda r: r.url.endswith("/cabinet/summary")):
                                    page.get_by_role("button", name="Главная", exact=True).click()
                                expect(page.get_by_role("heading", name="Главная", exact=True)).to_be_visible()
                                self.assertEqual(page.evaluate("window.reveals"), before)
                            finally:
                                context.close()
                finally:
                    browser.close()

    def test_touch_navigation_keeps_glass_inside_safe_viewport(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    for width in (320, 390, 430):
                        for fallback in (False, True):
                            with self.subTest(engine=engine, width=width, fallback=fallback):
                                context = browser.new_context(
                                    viewport={"width": width, "height": 844},
                                    is_mobile=True, has_touch=True, device_scale_factor=3,
                                )
                                use_mock_telegram_sdk(context)
                                try:
                                    platform = "ios" if engine == "webkit" else "android"
                                    context.add_init_script("""window.Telegram = {WebApp: {
                                      platform: '""" + platform + """', initData: 'synthetic',
                                      isFullscreen: true,
                                      safeAreaInset: {top: 47, bottom: 34, left: 0, right: 0},
                                      contentSafeAreaInset: {top: 48, bottom: 0, left: 0, right: 0},
                                      onEvent() {}, ready() {}, requestFullscreen() {}, isVersionAtLeast() {return true;}
                                    }};""")
                                    if fallback:
                                        context.add_init_script("""const originalGetContext = HTMLCanvasElement.prototype.getContext;
                                          HTMLCanvasElement.prototype.getContext = function(type, ...args) {
                                            return type === 'webgl2' ? null : originalGetContext.call(this, type, ...args);
                                          };""")
                                    context.route("https://**/*", lambda route: route.abort())

                                    def respond(route):
                                        path = urlsplit(route.request.url).path
                                        if path.endswith("/bootstrap"):
                                            route.fulfill(json={"client": {"id": 1, "first_name": "Тест"},
                                                "access": {"cabinet": True, "accompaniment": True, "habits": True}, "contacts": {}})
                                        elif path.endswith("/services"):
                                            route.fulfill(json={"services": []})
                                        elif path.endswith("/habits"):
                                            route.fulfill(json={"today": date.today().isoformat(),
                                                "date": date.today().isoformat(), "habits": [], "week": []})
                                        else:
                                            route.fulfill(json={"program": None, "next_appointment": None, "tasks_today": []})

                                    context.route("**/api/**", respond)
                                    page = context.new_page()
                                    page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                                    nav = page.get_by_role("navigation", name="Разделы кабинета")
                                    expect(nav).to_have_attribute("data-glass-mode", "fallback" if fallback else "webgl")
                                    if not fallback:
                                        expect(nav).to_have_attribute("data-glass-ready", "")
                                    buttons = nav.locator(".miniapp-nav-item")
                                    expect(buttons).to_have_count(5)
                                    for index, label in enumerate(("Главная", "Материалы", "Привычки", "Профиль", "Ещё")):
                                        expect(buttons.nth(index)).to_have_accessible_name(label)
                                    geometry = nav.evaluate("""nav => {
                                      const rect = el => {const r = el.getBoundingClientRect();
                                        return {left:r.left, right:r.right, top:r.top, bottom:r.bottom, width:r.width, height:r.height};};
                                      return {panel:rect(nav), viewportWidth:document.documentElement.clientWidth,
                                        viewportHeight:innerHeight, scrollWidth:document.documentElement.scrollWidth,
                                        canvas:rect(nav.querySelector('.liquid-nav__canvas')),
                                        sphere:rect(nav.querySelector('.miniapp-nav-item--central .miniapp-nav-icon')),
                                        cells:[...nav.querySelectorAll('.miniapp-nav-item')].map(el => ({
                                          button:rect(el), label:rect(el.querySelector('.miniapp-nav-label'))
                                        }))};
                                    }""")
                                    panel = geometry["panel"]
                                    self.assertGreater(panel["left"], 0)
                                    self.assertLess(panel["right"], geometry["viewportWidth"])
                                    self.assertLessEqual(panel["bottom"], geometry["viewportHeight"] - 34)
                                    self.assertLessEqual(geometry["scrollWidth"], width)
                                    self.assertAlmostEqual(geometry["sphere"]["width"], geometry["sphere"]["height"], delta=1)
                                    for cell in geometry["cells"]:
                                        button, label = cell["button"], cell["label"]
                                        self.assertGreaterEqual(label["left"], button["left"] - 1)
                                        self.assertLessEqual(label["right"], button["right"] + 1)
                                        self.assertGreaterEqual(button["top"], panel["top"])
                                        self.assertLessEqual(button["bottom"], panel["bottom"])
                                    if not fallback:
                                        canvas = geometry["canvas"]
                                        self.assertGreaterEqual(canvas["left"], -1)
                                        self.assertLessEqual(canvas["right"], geometry["viewportWidth"] + 1)
                                        self.assertGreaterEqual(canvas["top"], -1)
                                        self.assertLessEqual(canvas["bottom"], geometry["viewportHeight"] + 1)
                                    habits = nav.get_by_role("button", name="Привычки", exact=True)
                                    habits.tap()
                                    expect(habits).to_have_attribute("aria-current", "page")
                                    expect(page.get_by_role("heading", name="Мои привычки", exact=True)).to_be_visible()
                                    nav.get_by_role("button", name="Ещё", exact=True).tap()
                                    expect(page.locator("#cabinet-more-menu")).to_be_visible()
                                    nav.get_by_role("button", name="Главная", exact=True).tap()
                                    expect(nav.get_by_role("button", name="Главная", exact=True)).to_have_attribute("aria-current", "page")
                                finally:
                                    context.close()
                finally:
                    browser.close()

    def test_webgl_unavailable_uses_working_fallback(self):
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                with self.subTest(engine=engine):
                    browser = getattr(playwright, engine).launch()
                    try:
                        context = browser.new_context(viewport={"width": 390, "height": 844})
                        use_mock_telegram_sdk(context)
                        context.add_init_script("""window.Telegram = {WebApp: {
                          initData: 'synthetic', onEvent() {}, ready() {}, isVersionAtLeast() {return false;}
                        }};
                        const originalGetContext = HTMLCanvasElement.prototype.getContext;
                        HTMLCanvasElement.prototype.getContext = function(type, ...args) {
                          return type === 'webgl2' ? null : originalGetContext.call(this, type, ...args);
                        };""")
                        context.route("https://**/*", lambda route: route.abort())

                        def respond(route):
                            path = urlsplit(route.request.url).path
                            if path.endswith("/bootstrap"):
                                route.fulfill(json={"client": {"id": 1, "first_name": "Тест"},
                                                    "access": {"cabinet": True, "accompaniment": True, "habits": True}, "contacts": {}})
                            elif path.endswith("/services"):
                                route.fulfill(json={"services": []})
                            elif path.endswith("/habits"):
                                route.fulfill(json={"today": date.today().isoformat(), "date": date.today().isoformat(),
                                                    "habits": [], "week": []})
                            else:
                                route.fulfill(json={"program": None, "next_appointment": None, "tasks_today": []})

                        context.route("**/api/**", respond)
                        page = context.new_page()
                        page.goto(self.base + "/miniapp/", wait_until="domcontentloaded")
                        nav = page.get_by_role("navigation", name="Разделы кабинета")
                        expect(nav).to_have_attribute("data-glass-mode", "fallback")
                        expect(nav.locator(".liquid-nav__canvas")).to_be_hidden()
                        active = nav.locator('.miniapp-nav-item[aria-current="page"]')
                        expect(active).to_have_css("color", "rgb(255, 255, 255)")
                        foreground = [int(n) for n in re.findall(r"\d+", active.evaluate(
                            "el => getComputedStyle(el).color"))[:3]]
                        def luminance(color):
                            channels = [n / 255 for n in color[:3]]
                            channels = [n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4 for n in channels]
                            return sum(n * weight for n, weight in zip(channels, (.2126, .7152, .0722)))
                        # Use composited screenshot pixels: transparent gradient stops
                        # are not opaque black and cannot be evaluated as such.
                        contrast = [(luminance(foreground) + .05) / (luminance(pixel) + .05)
                                    for pixel in self.selection_pixels(page, nav)]
                        self.assertGreaterEqual(min(contrast), 4.5)
                        self.assert_central_tab_colors(nav)
                        nav.get_by_role("button", name="Ещё", exact=True).click()
                        expect(page.locator("#cabinet-more-menu")).to_be_visible()
                        nav.get_by_role("button", name="Главная", exact=True).click()
                        expect(nav.get_by_role("button", name="Главная")).to_have_attribute("aria-current", "page")
                        context.close()
                    finally:
                        browser.close()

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
