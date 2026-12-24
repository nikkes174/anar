import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to exercise the Telegram shell")
class TelegramShellTest(unittest.TestCase):
    def test_fullscreen_insets_and_fallback(self):
        script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[1], "utf8");
function setup(tg) {
  const props = {}, events = {}, viewportEvents = {}, classes = [];
  const root = {
    classList: { add: value => classes.push(value) },
    style: { setProperty: (key, value) => { props[key] = value; } }
  };
  const window = {
    Telegram: tg ? { WebApp: tg } : undefined,
    innerHeight: 800,
    visualViewport: { height: 700, addEventListener: (name, fn) => { viewportEvents[name] = fn; } },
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
  contentSafeAreaInset: { top: 48, bottom: 0 },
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
assert.equal(shell.props["--app-content-top"], "48px");
assert.equal(shell.props["--app-safe-bottom"], "16px");
assert.equal(calls.filter(x => x === "#28133D").length, 3);
assert.ok(calls.includes("fullscreen"));
for (const event of ["safeAreaChanged", "contentSafeAreaChanged", "fullscreenChanged", "viewportChanged"]) {
  assert.equal(typeof handlers[event], "function");
}
tg.safeAreaInset.top = 30;
tg.contentSafeAreaInset.top = 52;
handlers.contentSafeAreaChanged();
assert.equal(shell.props["--app-safe-top"], "30px");
assert.equal(shell.props["--app-content-top"], "52px");
shell.window.visualViewport.height = 430;
shell.viewportEvents.resize();
assert.equal(shell.props["--app-visible-height"], "430px");
handlers.fullscreenFailed();
assert.ok(calls.includes("expand"));
let expanded = false;
const legacy = setup({ platform: "android", initData: "synthetic", expand: () => { expanded = true; } });
assert.equal(legacy.props["--app-content-top"], "56px");
assert.ok(expanded);
assert.deepEqual(setup(null).classes, []);
"""
        path = Path(__file__).resolve().parents[1] / "fronted" / "miniapp" / "telegram-shell.js"
        result = subprocess.run(["node", "-e", script, str(path)], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
