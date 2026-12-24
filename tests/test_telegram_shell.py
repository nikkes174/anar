import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to exercise the Telegram shell")
class TelegramShellTest(unittest.TestCase):
    def test_geometry_and_delayed_fullscreen_values(self):
        script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[1], "utf8");
function setup(tg) {
  const props = {}, events = {}, viewportEvents = {}, classes = [];
  const root = { classList: { add: value => classes.push(value) },
    style: { setProperty: (key, value) => { props[key] = value; } } };
  const window = { Telegram: tg ? { WebApp: tg } : undefined, innerHeight: 800,
    visualViewport: { height: 700, offsetTop: 0, addEventListener: (name, fn) => { viewportEvents[name] = fn; } },
    addEventListener: (name, fn) => { events[name] = fn; } };
  vm.runInNewContext(source, { window, document: { documentElement: root } });
  return { props, events, viewportEvents, classes, window };
}
const handlers = {}, calls = [];
const tg = { platform: "ios", initData: "synthetic", isFullscreen: false,
  safeAreaInset: { top: 0, bottom: 0 }, contentSafeAreaInset: { top: 0, bottom: 0 },
  viewportHeight: 650, viewportStableHeight: 760, isVersionAtLeast: () => true,
  onEvent: (name, fn) => { handlers[name] = fn; }, requestFullscreen: () => calls.push("fullscreen"),
  ready: () => calls.push("ready"), expand: () => calls.push("expand"),
  setHeaderColor: color => calls.push(color), setBackgroundColor: color => calls.push(color),
  setBottomBarColor: color => calls.push(color) };
const shell = setup(tg);
assert.deepEqual(shell.classes, ["telegram-webapp"]);
assert.ok(calls.includes("fullscreen"));
assert.equal(shell.props["--app-device-fallback-top"], "47px");
assert.equal(shell.props["--app-content-fallback-top"], "48px");
assert.equal(shell.props["--app-visible-height"], "650px");
assert.equal(shell.props["--app-stable-height"], "760px");
assert.equal(calls.filter(x => x === "#28133D").length, 3);
for (const event of ["safeAreaChanged", "contentSafeAreaChanged", "fullscreenChanged", "fullscreenFailed", "viewportChanged"])
  assert.equal(typeof handlers[event], "function");
tg.isFullscreen = true;
handlers.fullscreenChanged();
assert.equal(shell.props["--app-content-fallback-top"], "48px");
tg.safeAreaInset = { top: 47, bottom: 34, left: 0, right: 0 };
handlers.safeAreaChanged();
assert.equal(shell.props["--app-device-fallback-top"], "0px");
assert.equal(shell.props["--app-content-fallback-top"], "48px");
tg.contentSafeAreaInset = { top: 48, bottom: 0, left: 0, right: 0 };
handlers.contentSafeAreaChanged();
assert.equal(shell.props["--app-content-fallback-top"], "0px");
assert.equal(parseInt(shell.props["--app-safe-top"]) + parseInt(shell.props["--app-content-top"]), 95);
assert.equal(shell.props["--app-safe-bottom"], "34px");
tg.viewportHeight = 620; handlers.viewportChanged();
assert.equal(shell.props["--app-visible-height"], "620px");
shell.window.visualViewport.height = 430; shell.window.visualViewport.offsetTop = 18;
shell.viewportEvents.resize();
assert.equal(shell.props["--app-visible-height"], "430px");
assert.equal(shell.props["--app-visible-top"], "18px");
shell.window.visualViewport.height = 700; shell.viewportEvents.scroll();
assert.equal(shell.props["--app-visible-height"], "620px");
handlers.fullscreenFailed();
assert.ok(calls.includes("expand"));
tg.safeAreaInset = undefined; tg.contentSafeAreaInset = undefined; handlers.safeAreaChanged();
assert.equal(shell.props["--app-safe-top"], "0px");
assert.equal(shell.props["--app-content-fallback-top"], "0px");
const plain = setup(null);
assert.deepEqual(plain.classes, []);
assert.equal(plain.props["--app-device-fallback-top"], undefined);
assert.equal(plain.props["--app-content-fallback-top"], undefined);
let expanded = false;
const legacy = setup({ platform: "android", initData: "synthetic", viewportHeight: 0,
  viewportStableHeight: 720, expand: () => { expanded = true; } });
assert.ok(expanded);
assert.equal(legacy.props["--app-content-fallback-top"], "0px");
legacy.window.visualViewport = null; legacy.events.resize();
assert.equal(legacy.props["--app-visible-height"], "720px");
const androidEvents = {};
const android = setup({ platform: "android", initData: "synthetic", requestFullscreen() {},
  onEvent: (name, fn) => { androidEvents[name] = fn; }, expand() {} });
assert.equal(android.props["--app-device-fallback-top"], "24px");
assert.equal(android.props["--app-content-fallback-top"], "48px");
androidEvents.fullscreenFailed();
assert.equal(android.props["--app-device-fallback-top"], "0px");
assert.equal(android.props["--app-content-fallback-top"], "0px");
"""
        path = Path(__file__).resolve().parents[1] / "fronted" / "miniapp" / "telegram-shell.js"
        result = subprocess.run(["node", "-e", script, str(path)], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shared_css_adds_device_and_content_insets(self):
        css = (Path(__file__).resolve().parents[1] / "fronted/miniapp/telegram-shell.css").read_text(encoding="utf-8")
        self.assertIn("--app-device-top: max(env(safe-area-inset-top, 0px), var(--app-safe-top, 0px)", css)
        self.assertIn("--app-effective-top: calc(var(--app-device-top) + max(var(--app-content-top, 0px), var(--app-content-fallback-top, 0px)))", css)
        for side in ("right", "bottom", "left"):
            self.assertIn(f"--app-effective-{side}: calc(var(--app-device-{side}) + var(--app-content-{side}, 0px))", css)
