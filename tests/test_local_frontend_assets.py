import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException

from miniapp.assets import AssetBundle


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "fronted" / "miniapp"


class LocalAssetBundleTest(unittest.TestCase):
    def test_font_content_participates_in_version_and_is_served_immutably(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "index.html").write_text('<link href="/assets/local-fonts.css">', encoding="utf-8")
            (root / "local-fonts.css").write_text('src: url(./font.woff2);', encoding="utf-8")
            font = root / "font.woff2"
            font.write_bytes(b"wOF2-first")
            first = AssetBundle(root, root, "/assets")
            response = first.asset(first.version, font.name)
            self.assertEqual(response.body, b"wOF2-first")
            self.assertEqual(response.media_type, "font/woff2")
            self.assertIn("immutable", response.headers["cache-control"])
            self.assertEqual(first.page().headers["cache-control"], "no-store")
            font.write_bytes(b"wOF2-second")
            second = AssetBundle(root, root, "/assets")
            self.assertNotEqual(first.version, second.version)
            with self.assertRaises(HTTPException) as error:
                second.asset(first.version, font.name)
            self.assertEqual(error.exception.status_code, 404)

    def test_local_font_faces_reference_bundled_cyrillic_and_latin(self):
        css = (FRONTEND / "local-fonts.css").read_text(encoding="utf-8")
        import re

        files = re.findall(r'url\(\./([^)]*\.woff2)\)', css)
        self.assertTrue(files)
        self.assertTrue(all((FRONTEND / name).read_bytes().startswith(b"wOF2") for name in files))
        for family in ("manrope", "unbounded"):
            for subset in ("cyrillic", "latin"):
                self.assertIn(f"{family}-{subset}.woff2", files)
        self.assertNotIn("https://", css)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for frontend behavior tests")
class StartupGuardTest(unittest.TestCase):
    def test_failed_sdk_and_timeout_offer_retry_without_overriding_success(self):
        script = r'''
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const source = fs.readFileSync(process.argv[1], 'utf8');
function setup() {
  const events = {}, timers = new Map(); let id = 0, reloads = 0;
  class Element {
    constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.events = {}; this.classList = { contains: () => false }; }
    setAttribute(k, v) { this.attrs[k] = v; }
    hasAttribute(k) { return k in this.attrs; }
    append(...children) { this.children.push(...children); }
    addEventListener(k, fn) { this.events[k] = fn; }
    focus() {}
  }
  class Script extends Element {}
  const body = new Element('body');
  const document = { body, createElement: tag => new Element(tag),
    querySelector: selector => selector === '.startup-retry' ? body.children.find(x => x.className?.includes('startup-retry')) : null,
    addEventListener: (k, fn) => { events['doc:' + k] = fn; } };
  const window = { location: { reload: () => reloads++ }, addEventListener: (k, fn) => { events[k] = fn; } };
  vm.runInNewContext(source, { window, document, HTMLScriptElement: Script,
    setTimeout: fn => { timers.set(++id, fn); return id; }, clearTimeout: key => timers.delete(key) });
  return { window, body, events, timers, Script, reloads: () => reloads };
}
const failed = setup();
const sdk = new failed.Script('script'); sdk.setAttribute('data-startup-critical', '');
failed.events.error({ target: sdk });
const panel = failed.body.children[0];
assert.equal(panel.attrs.role, 'alertdialog');
panel.children[2].events.click(); assert.equal(failed.reloads(), 1);
assert.equal(failed.timers.size, 0);
const timeout = setup(); [...timeout.timers.values()][0]();
assert.equal(timeout.body.children.length, 1);
const success = setup(); success.window.Telegram = { WebApp: {} };
success.window.StartupGuard.started(); success.window.StartupGuard.ready();
assert.equal(success.timers.size, 0); success.window.StartupGuard.fail();
assert.equal(success.body.children.length, 0);
'''
        result = subprocess.run(["node", "-e", script, str(FRONTEND / "startup-guard.js")],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_telegram_bridge_updates_safe_area_and_fullscreen_without_affecting_auth(self):
        script = r'''
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const source = fs.readFileSync(process.argv[1], 'utf8');
function setup(version) {
  const handlers = {}, callbacks = {}, sent = [], received = [];
  const app = { initData: 'signed-synthetic-data', isVersionAtLeast: v => version >= Number(v) };
  const bridge = { initParams: {}, onEvent: (name, fn) => { handlers[name] = fn; },
    postEvent: (...args) => sent.push(args),
    callEventCallbacks: (name, invoke) => (callbacks[name] || []).forEach(invoke) };
  for (const name of ['safeAreaChanged', 'contentSafeAreaChanged', 'fullscreenChanged', 'fullscreenFailed'])
    callbacks['webview:' + name] = [payload => received.push([name, payload])];
  vm.runInNewContext(source, { window: { Telegram: { WebApp: app, WebView: bridge } } });
  return { app, handlers, sent, received };
}
const current = setup(8);
assert.equal(current.app.initData, 'signed-synthetic-data');
assert.deepEqual(current.sent.map(x => x[0]), ['web_app_request_safe_area', 'web_app_request_content_safe_area']);
current.handlers.safe_area_changed(null, { top: 47, bottom: 34 });
current.handlers.content_safe_area_changed(null, { top: 48 });
assert.equal(current.app.safeAreaInset.top + current.app.contentSafeAreaInset.top, 95);
current.handlers.safe_area_changed(null, { top: -1 });
assert.equal(current.app.safeAreaInset.top, 47);
current.app.requestFullscreen();
assert.equal(current.sent.at(-1)[0], 'web_app_request_fullscreen');
current.handlers.fullscreen_changed(null, { is_fullscreen: true });
assert.equal(current.app.isFullscreen, true);
current.handlers.fullscreen_failed(null, { error: 'UNSUPPORTED' });
assert.equal(current.received.at(-1)[0], 'fullscreenFailed');
current.app.setBottomBarColor('#28133D');
assert.equal(current.sent.at(-1)[0], 'web_app_set_bottom_bar_color');
const old = setup(7);
assert.equal(old.sent.length, 0);
assert.throws(() => old.app.requestFullscreen(), /Unsupported/);
'''
        result = subprocess.run(["node", "-e", script, str(FRONTEND / "telegram-compat.js")],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
