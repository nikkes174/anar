import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to exercise the Mini App")
class RepeatBookingTest(unittest.TestCase):
    def test_repeat_booking_starts_followup_for_selected_service(self):
        script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[1], "utf8");
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.events = {}; }
  append(...children) { this.children.push(...children); }
  setAttribute() {}
  addEventListener(name, handler) { this.events[name] = handler; }
}
const calls = [];
const context = { window: {}, document: { getElementById: () => null, createElement: tag => new Element(tag) }, calls };
// Expose the real closure for the test; replace only network and rendering boundaries.
const end = source.lastIndexOf("})();");
assert.ok(end >= 0);
const appSource = source.slice(0, end) + `
  render = () => {};
  loadMonth = async () => { calls.push({ month: true }); };
  request = async (path, options) => { calls.push({ path, body: options.body }); return {}; };
  globalThis.app = { state, renderAppointments };
})();`;
async function loadApp() {
  const sandbox = vm.createContext(context);
  const entry = path.resolve(process.argv[1]);
  const modules = new Map();
  function getModule(filename) {
    if (!modules.has(filename)) {
      const code = filename === entry ? appSource : fs.readFileSync(filename, "utf8");
      modules.set(filename, new vm.SourceTextModule(code, { context: sandbox, identifier: filename }));
    }
    return modules.get(filename);
  }
  const app = getModule(entry);
  await app.link((specifier, parent) => getModule(path.resolve(path.dirname(parent.identifier), specifier)));
  await app.evaluate();
}
function findButton(element) {
  if (element.tag === "button" && element.textContent === "Оформить снова") return element;
  for (const child of element.children) { const found = findButton(child); if (found) return found; }
}
async function run() {
  await loadApp();
  const { state, renderAppointments } = context.app;
  state.services = [{ id: 42, type: "consultation" }];
  state.cabinetData = { orders: { orders: [{ service_id: 42, amount_cents: 100, currency: "RUB" }] } };
  const main = new Element("main");
  renderAppointments(main);
  const button = findButton(main);
  assert.ok(button);
  assert.equal(calls.length, 0);
  for (let i = 0; i < 2; i++) {
    button.events.click();
    await Promise.resolve();
    assert.equal(state.page, "booking");
    const activity = calls.filter(call => call.path === "/api/miniapp/booking-activity");
    assert.equal(activity.length, i + 1);
    assert.equal(activity[i].body.state, "started");
    assert.equal(activity[i].body.service_id, 42);
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
"""
        path = Path(__file__).resolve().parents[1] / "fronted" / "miniapp" / "app.js"
        result = subprocess.run(["node", "--experimental-vm-modules", "-e", script, str(path)], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
