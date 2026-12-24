import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to exercise the Telegram shell")
class TelegramShellTest(unittest.TestCase):
    def test_css_uses_one_effective_safe_area_inset(self):
        root = Path(__file__).resolve().parents[1]
        for path in (root / "fronted/miniapp/theme.css", root / "admin_frontend/assets/admin.css"):
            css = path.read_text(encoding="utf-8")
            self.assertIn("--inset-top: max(env(safe-area-inset-top, 0px), var(--app-safe-top, 0px), var(--app-content-top, 0px), var(--app-content-fallback-top, 0px))", css)
            self.assertNotRegex(css, r"--(?:shell-top|inset-top):\s*calc\([^;]*--app-content-top")
        admin_css = (root / "admin_frontend/assets/admin.css").read_text(encoding="utf-8")
        self.assertIn("--shell-top: var(--inset-top);", admin_css)

    def test_fullscreen_insets_viewport_changes_and_fallback(self):
        script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[1], "utf8");
(async () => {
function setup(tg) {
  const props = {}, events = {}, viewportEvents = {}, classes = [];
  const root = {
    classList: { add: value => classes.push(value) },
    style: { setProperty: (key, value) => { props[key] = value; } }
  };
  const window = {
    Telegram: tg ? { WebApp: tg } : undefined,
    innerHeight: 800,
    visualViewport: { height: 700, offsetTop: 0, addEventListener: (name, fn) => { viewportEvents[name] = fn; } },
    addEventListener: (name, fn) => { events[name] = fn; }
  };
  vm.runInNewContext(source, { window, document: { documentElement: root } });
  return { props, events, viewportEvents, classes, window };
}
const calls = [];
const handlers = {};
const tg = {
  platform: "ios", initData: "synthetic",
  safeAreaInset: { top: 20, bottom: 16 },
  contentSafeAreaInset: undefined,
  viewportHeight: 650, viewportStableHeight: 760,
  isVersionAtLeast: () => true,
  onEvent: (name, fn) => { handlers[name] = fn; },
  requestFullscreen: () => calls.push("fullscreen"),
  ready: () => calls.push("ready"),
  setHeaderColor: color => calls.push(color),
  setBackgroundColor: color => calls.push(color),
  setBottomBarColor: color => calls.push(color),
  expand: () => calls.push("expand")
};
const shell = setup(tg);
assert.deepEqual(shell.classes, ["telegram-webapp"]);
assert.equal(shell.props["--app-safe-top"], "20px");
assert.equal(shell.props["--app-content-top"], "0px");
assert.equal(shell.props["--app-content-fallback-top"], "56px");
assert.equal(shell.props["--app-safe-bottom"], "16px");
assert.equal(shell.props["--app-visible-height"], "650px");
assert.equal(shell.props["--app-stable-height"], "760px");
assert.equal(calls.filter(x => x === "#28133D").length, 3);
assert.ok(calls.includes("fullscreen"));
for (const event of ["safeAreaChanged", "contentSafeAreaChanged", "fullscreenChanged", "viewportChanged"]) {
  assert.equal(typeof handlers[event], "function");
}
tg.safeAreaInset.top = 30;
tg.contentSafeAreaInset = { top: 52, bottom: 0 };
handlers.contentSafeAreaChanged();
assert.equal(shell.props["--app-safe-top"], "30px");
assert.equal(shell.props["--app-content-top"], "52px");
assert.equal(shell.props["--app-content-fallback-top"], "0px");
tg.contentSafeAreaInset.top = 0;
handlers.contentSafeAreaChanged();
assert.equal(shell.props["--app-content-top"], "0px");
assert.equal(shell.props["--app-content-fallback-top"], "0px");
tg.viewportHeight = 620;
handlers.viewportChanged();
assert.equal(shell.props["--app-visible-height"], "620px");
shell.window.visualViewport.height = 430;
shell.window.visualViewport.offsetTop = 18;
shell.viewportEvents.resize();
assert.equal(shell.props["--app-visible-height"], "430px");
assert.equal(shell.props["--app-visible-top"], "18px");
shell.window.visualViewport.height = 700;
shell.viewportEvents.scroll();
assert.equal(shell.props["--app-visible-height"], "620px");
handlers.fullscreenFailed();
assert.ok(calls.includes("expand"));
const rejectedHandlers = {};
let rejectExpanded = false;
const rejected = setup({ platform: "android", initData: "synthetic", viewportHeight: 600,
  viewportStableHeight: 800, onEvent: (name, fn) => { rejectedHandlers[name] = fn; },
  isVersionAtLeast: () => true, requestFullscreen: () => Promise.reject(new Error("unsupported")),
  expand: () => { rejectExpanded = true; } });
await new Promise(resolve => setImmediate(resolve));
assert.ok(rejectExpanded);
assert.equal(rejected.props["--app-visible-height"], "600px");
rejected.window.visualViewport = null;
rejected.events.resize();
assert.equal(rejected.props["--app-visible-height"], "600px");
const stableOnly = setup({ platform: "ios", initData: "synthetic", viewportHeight: 0, viewportStableHeight: 720,
  onEvent: () => {}, expand: () => {} });
stableOnly.window.visualViewport = null;
stableOnly.events.resize();
assert.equal(stableOnly.props["--app-visible-height"], "720px");
let expanded = false;
const legacy = setup({ platform: "android", initData: "synthetic", expand: () => { expanded = true; } });
assert.equal(legacy.props["--app-content-fallback-top"], "56px");
assert.equal(legacy.props["--app-content-top"], "0px");
assert.ok(expanded);
assert.deepEqual(setup(null).classes, []);
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        path = Path(__file__).resolve().parents[1] / "fronted" / "miniapp" / "telegram-shell.js"
        result = subprocess.run(["node", "-e", script, str(path)], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
