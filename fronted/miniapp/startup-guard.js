// This script runs before the Telegram SDK so a failed script load can be recovered.
(() => {
  let settled = false;
  let failed = false;
  let timer = setTimeout(fail, 30000);

  function showFailure() {
    if (!document.body || document.querySelector(".startup-retry")) return;
    document.querySelector("dna-loader[data-initial-loader]")?.remove();
    const panel = document.createElement("section");
    panel.className = "startup-retry" + (document.body.classList.contains("admin-page") ? " startup-retry--admin" : "");
    panel.setAttribute("role", "alertdialog");
    panel.setAttribute("aria-modal", "true");
    panel.setAttribute("aria-labelledby", "startup-retry-title");
    const title = document.createElement("h1");
    title.id = "startup-retry-title";
    title.textContent = "Не удалось подключиться";
    const message = document.createElement("p");
    message.textContent = "Проверьте соединение и повторите попытку.";
    const retry = document.createElement("button");
    retry.type = "button";
    retry.textContent = "Повторить";
    retry.addEventListener("click", () => window.location.reload());
    panel.append(title, message, retry);
    document.body.append(panel);
    for (const sibling of document.body.children) if (sibling !== panel) sibling.inert = true;
    retry.focus({ preventScroll: true });
  }

  function fail() {
    if (settled) return;
    failed = true;
    clearTimeout(timer);
    if (document.body) showFailure();
    else document.addEventListener("DOMContentLoaded", showFailure, { once: true });
  }

  function started() {
    if (settled || failed) return;
    clearTimeout(timer);
    timer = setTimeout(fail, 90000);
  }

  function ready() {
    if (failed) return;
    if (!window.Telegram?.WebApp) { fail(); return; }
    settled = true;
    clearTimeout(timer);
  }

  window.addEventListener("error", event => {
    if (event.target instanceof HTMLScriptElement && event.target.hasAttribute("data-startup-critical")) fail();
  }, true);
  document.addEventListener("DOMContentLoaded", () => {
    if (!window.Telegram?.WebApp) fail();
  }, { once: true });
  window.StartupGuard = { started, ready, fail };
})();
