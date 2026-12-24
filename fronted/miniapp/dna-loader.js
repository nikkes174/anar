(() => {
  const loading = new Set();
  const overlayCounts = new WeakMap();
  const buttonStates = new WeakMap();
  let announcementTimer;

  class DnaLoader extends HTMLElement {
    connectedCallback() {
      this.setAttribute("role", this.hasAttribute("data-action-indicator") ? "img" : "status");
      if (!this.hasAttribute("aria-label")) this.setAttribute("aria-label", "Загрузка");
      this.setAttribute("aria-live", this.hasAttribute("data-action-indicator") ? "off" : "polite");
      this.innerHTML = `
        <svg class="dna-loader__helix" viewBox="0 0 64 84" aria-hidden="true" focusable="false">
          <path class="dna-loader__strand dna-loader__strand--primary"
            d="M20 5 C20 13 44 18 44 26 C44 34 20 42 20 50 C20 58 44 66 44 74 C44 78 36 81 32 82"/>
          <path class="dna-loader__strand dna-loader__strand--secondary"
            d="M44 5 C44 13 20 18 20 26 C20 34 44 42 44 50 C44 58 20 66 20 74 C20 78 28 81 32 82"/>
          <g class="dna-loader__rungs">
            <line x1="23" y1="8" x2="41" y2="8"/>
            <line x1="28" y1="17" x2="36" y2="17"/>
            <line x1="41" y1="27" x2="23" y2="27"/>
            <line x1="47" y1="37" x2="17" y2="37"/>
            <line x1="41" y1="47" x2="23" y2="47"/>
            <line x1="28" y1="57" x2="36" y2="57"/>
            <line x1="23" y1="67" x2="41" y2="67"/>
            <line x1="17" y1="77" x2="47" y2="77"/>
          </g>
        </svg>`;
    }
  }

  if (!customElements.get("dna-loader")) customElements.define("dna-loader", DnaLoader);

  function create(size = "medium", label = "Загрузка") {
    const loader = document.createElement("dna-loader");
    loader.setAttribute("size", size);
    loader.setAttribute("aria-label", label);
    return loader;
  }

  function setButton(button, label = button.textContent.trim()) {
    if (!button || buttonStates.has(button)) return;
    buttonStates.set(button, {
      nodes: [...button.childNodes],
      disabled: button.disabled,
      ariaLabel: button.getAttribute("aria-label"),
      ariaBusy: button.getAttribute("aria-busy")
    });
    button.dataset.dnaLoading = "true";
    button.disabled = true;
    button.setAttribute("aria-label", label);
    button.setAttribute("aria-busy", "true");
    const loader = create("compact", label);
    loader.setAttribute("data-action-indicator", "");
    loader.setAttribute("aria-hidden", "true");
    button.replaceChildren(loader);
  }

  function restoreButton(button, label) {
    if (!button || !buttonStates.has(button)) return;
    const saved = buttonStates.get(button);
    button.replaceChildren(...saved.nodes);
    button.disabled = saved.disabled;
    if (saved.ariaBusy === null) button.removeAttribute("aria-busy");
    else button.setAttribute("aria-busy", saved.ariaBusy);
    if (saved.ariaLabel === null) button.removeAttribute("aria-label");
    else button.setAttribute("aria-label", saved.ariaLabel);
    buttonStates.delete(button);
    delete button.dataset.dnaLoading;
  }

  function begin({ surface = "admin", size = "medium", label = "Загрузка" } = {}) {
    if (document.querySelector("dna-loader[data-initial-loader]")) return () => {};
    const token = Symbol("dna-loading");
    const active = document.activeElement;
    const button = active && active.matches("button") ? active : document.querySelector("button[data-dna-loading='true']");
    if (size === "compact" && button) {
      const shouldRestoreButton = button.dataset.dnaLoading !== "true";
      setButton(button);
      loading.add(token);
      return () => end(token, button, shouldRestoreButton);
    }
    loading.add(token);
    const openDialogs = document.querySelectorAll("dialog[open]");
    const target = openDialogs[openDialogs.length - 1] || document.body;
    let overlay = [...target.children].find(child => child.matches("dna-loader[data-request-overlay]"));
    if (!overlay) {
      overlay = create(size, label);
      overlay.dataset.requestOverlay = "";
      overlay.dataset.surface = surface;
      if (target !== document.body) overlay.dataset.dialogLoader = "";
      target.append(overlay);
    }
    overlayCounts.set(overlay, (overlayCounts.get(overlay) || 0) + 1);
    return () => end(token, null, false, overlay);
  }

  function end(token, button, shouldRestoreButton = true, overlay = null) {
    loading.delete(token);
    if (button && shouldRestoreButton) restoreButton(button);
    if (overlay) {
      const remaining = (overlayCounts.get(overlay) || 1) - 1;
      if (remaining) overlayCounts.set(overlay, remaining);
      else { overlayCounts.delete(overlay); overlay.remove(); }
    }
  }

  function announce(message, { error = false } = {}) {
    let notice = document.querySelector("[data-dna-announcement]");
    if (!notice) {
      notice = document.createElement("div");
      notice.dataset.dnaAnnouncement = "";
      notice.className = "dna-loader-announcement";
      notice.setAttribute("role", "status");
      document.body.append(notice);
    }
    notice.setAttribute("role", error ? "alert" : "status");
    notice.textContent = String(message || "");
    notice.hidden = false;
    clearTimeout(announcementTimer);
    announcementTimer = setTimeout(() => { notice.hidden = true; }, 6000);
  }

  async function requestJSON(url, options = {}) {
    const controller = new AbortController();
    const external = options.signal;
    let timedOut = false;
    const abort = () => controller.abort();
    if (external?.aborted) abort();
    else external?.addEventListener("abort", abort, { once: true });
    const timer = setTimeout(() => { timedOut = true; controller.abort(); }, 20000);
    try {
      const response = await fetch(url, { ...options, signal: controller.signal });
      let data = null;
      if (response.status !== 204) {
        try { data = await response.json(); }
        catch (error) { if (controller.signal.aborted) throw error; }
      }
      return { response, data };
    } catch (error) {
      if (timedOut) throw Object.assign(new Error("Время ожидания истекло. Проверьте соединение и повторите попытку."), { status: 0 });
      if (external?.aborted) throw Object.assign(new Error("Запрос отменён."), { status: 0 });
      throw Object.assign(new Error("Нет соединения. Проверьте интернет и повторите попытку."), { status: 0 });
    } finally {
      clearTimeout(timer);
      external?.removeEventListener("abort", abort);
    }
  }

  window.DNALoader = { begin, create, setButton, restoreButton, announce, requestJSON };
})();
