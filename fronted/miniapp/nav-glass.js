import { createGlassRenderer } from "./glass-renderer.js";

// Spring constants and integration follow the MIT-licensed upstream nav-glass.js.
// The active tab stays visible on touch, keyboard and pointer devices.
export function createLiquidNav(nav) {
  const lens = nav.querySelector(".liquid-nav__lens");
  const canvas = nav.querySelector(".liquid-nav__canvas");
  if (!lens || !canvas) return { update() {}, destroy() {} };

  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const events = new AbortController();
  const options = { signal: events.signal };
  const state = [0, 0, 0, 0], target = [0, 0, 0, 0], velocity = [0, 0, 0, 0];
  const stiffness = 320, damping = 24;
  let renderer = createGlassRenderer(nav);
  let active = null, frame = 0, idleTimer = 0, lastTime = 0, lastPaint = 0, pointer = null, pointerTimer = 0;
  let disposed = false, navWidth = 0;
  const telegram = window.Telegram?.WebApp;

  function mode() {
    // A context alone does not guarantee that a frame has been drawn.
    nav.classList.add("is-glass-fallback");
    nav.dataset.glassMode = renderer ? "webgl" : "fallback";
    delete nav.dataset.glassReady;
  }
  mode();

  function measure(link) {
    const parent = nav.getBoundingClientRect(), rect = link.getBoundingClientRect();
    navWidth = nav.clientWidth;
    const style = getComputedStyle(nav);
    const insetX = parseFloat(style.getPropertyValue("--nav-lens-inset-x"));
    const insetY = parseFloat(style.getPropertyValue("--nav-lens-inset-y"));
    return [rect.left - parent.left - nav.clientLeft + insetX, rect.top - parent.top - nav.clientTop + insetY,
      rect.width - insetX * 2, rect.height - insetY * 2];
  }

  function paintSelection(moving) {
    const [baseX, baseY, baseWidth, baseHeight] = state;
    if (!state.every(Number.isFinite) || baseWidth <= 0 || baseHeight <= 0) {
      delete nav.dataset.selectionReady;
      delete nav.dataset.selectionMoving;
      lens.classList.remove("is-visible");
      return;
    }
    // Stretch along the direction of travel, then settle back into the tab.
    const stretch = moving ? Math.min(0.02, Math.abs(velocity[0]) / 9000) : 0;
    const width = baseWidth * (1 + stretch), height = baseHeight * (1 - stretch * 0.25);
    // The spring can overshoot the first or last tab. Keep the lens inside the frame.
    const x = Math.max(3, Math.min(baseX - (width - baseWidth) / 2, navWidth - 3 - width));
    const y = baseY + (baseHeight - height) / 2;
    Object.assign(lens.style, {
      left: x + "px", top: y + "px", width: Math.max(1, width) + "px",
      height: Math.max(1, height) + "px", transform: "none"
    });
    lens.classList.add("is-visible");
    nav.dataset.selectionReady = "";
    nav.toggleAttribute("data-selection-moving", moving);
  }

  function paint(now, moving) {
    // The DOM selection is independent of the GPU and survives context loss.
    paintSelection(moving);
    // Limit idle rendering and texture uploads to 15 Hz while the spring
    // follows display frames during a transition.
    if (renderer && (moving || !lastPaint || now - lastPaint >= 67 || reduced.matches)) {
      try {
        const rendered = renderer.render(null, now, pointer);
        if (rendered === true) {
          nav.dataset.glassReady = "";
          nav.classList.remove("is-glass-fallback");
        } else {
          delete nav.dataset.glassReady;
          nav.classList.add("is-glass-fallback");
        }
        lastPaint = now;
      } catch {
        renderer.destroy();
        renderer = null;
        mode();
      }
    }
  }

  function schedule() {
    clearTimeout(idleTimer);
    idleTimer = 0;
    if (!disposed && !document.hidden && !frame) frame = requestAnimationFrame(tick);
  }

  function tick(now) {
    frame = 0;
    if (disposed || document.hidden || !nav.isConnected || !active) return;
    const dt = lastTime ? Math.min((now - lastTime) / 1000, 0.032) : 1 / 60;
    lastTime = now;
    let moving = false;
    for (let i = 0; i < 4; i++) {
      const force = stiffness * (target[i] - state[i]) - damping * velocity[i];
      velocity[i] += force * dt;
      state[i] += velocity[i] * dt;
      if (Math.abs(target[i] - state[i]) > 0.1 || Math.abs(velocity[i]) > 0.1) moving = true;
    }
    if (!moving) {
      state.splice(0, 4, ...target);
      velocity.fill(0);
    }
    paint(now, moving);
    if (moving) schedule();
    else {
      lastTime = 0;
      if (renderer?.live && !reduced.matches) {
        idleTimer = setTimeout(schedule, 67);
      }
    }
  }

  function update(link, immediate = false) {
    if (disposed || !link || !nav.isConnected) return;
    const rect = measure(link);
    const first = !active;
    active = link;
    if (!rect.every(Number.isFinite) || rect[2] <= 0 || rect[3] <= 0) {
      delete nav.dataset.selectionReady;
      delete nav.dataset.selectionMoving;
      lens.classList.remove("is-visible");
      return;
    }
    const changed = target.some((value, index) => Math.abs(value - rect[index]) > 0.1);
    target.splice(0, 4, ...rect);
    if (first || immediate || reduced.matches || !nav.hasAttribute("data-selection-ready")) {
      state.splice(0, 4, ...target);
      velocity.fill(0);
      paintSelection(false);
    } else if (changed) {
      nav.dataset.selectionMoving = "";
    }
    lastPaint = 0;
    schedule();
  }

  function refresh() {
    if (disposed || !nav.isConnected) return;
    const selected = nav.querySelector('.miniapp-nav-item[aria-current="page"]');
    if (selected) update(selected, true);
  }
  function lost(event) {
    event.preventDefault();
    renderer?.destroy();
    renderer = null;
    mode();
    lastPaint = 0;
    schedule();
  }
  function restored() {
    if (disposed) return;
    renderer?.destroy();
    renderer = createGlassRenderer(nav);
    mode();
    lastPaint = 0;
    schedule();
  }
  function clearPointer() {
    clearTimeout(pointerTimer);
    pointerTimer = 0;
    pointer = null;
    lastPaint = 0;
    schedule();
  }
  nav.addEventListener("pointermove", event => {
    if (event.pointerType === "touch") return;
    pointer = { x: event.clientX, y: event.clientY };
    lastPaint = 0;
    schedule();
  }, options);
  nav.addEventListener("pointerdown", event => {
    if (event.pointerType !== "touch") return;
    pointer = { x: event.clientX, y: event.clientY };
    clearTimeout(pointerTimer);
    pointerTimer = setTimeout(clearPointer, 380);
    lastPaint = 0;
    schedule();
  }, options);
  nav.addEventListener("pointerleave", clearPointer, options);
  canvas.addEventListener("webglcontextlost", lost, options);
  canvas.addEventListener("webglcontextrestored", restored, options);
  document.addEventListener("visibilitychange", () => {
    cancelAnimationFrame(frame);
    clearTimeout(idleTimer);
    idleTimer = 0;
    frame = lastTime = lastPaint = 0;
    if (!document.hidden) refresh();
  }, options);
  window.addEventListener("resize", refresh, options);
  window.addEventListener("orientationchange", refresh, options);
  window.addEventListener("pageshow", refresh, options);
  window.addEventListener("focus", refresh, options);
  window.visualViewport?.addEventListener("resize", refresh, options);
  window.visualViewport?.addEventListener("scroll", refresh, options);
  document.fonts?.addEventListener("loadingdone", refresh, options);
  document.fonts?.ready.then(refresh).catch(() => {});
  try { telegram?.onEvent?.("activated", refresh); } catch { /* Optional Telegram event. */ }
  reduced.addEventListener("change", () => {
    cancelAnimationFrame(frame);
    clearTimeout(idleTimer);
    idleTimer = 0;
    frame = lastTime = lastPaint = 0;
    refresh();
  }, options);
  const observer = typeof ResizeObserver === "function" ? new ResizeObserver(refresh) : null;
  observer?.observe(nav);
  for (const link of nav.querySelectorAll(".miniapp-nav-item")) observer?.observe(link);

  return {
    update,
    refresh,
    destroy() {
      if (disposed) return;
      disposed = true;
      cancelAnimationFrame(frame);
      clearTimeout(idleTimer);
      clearTimeout(pointerTimer);
      events.abort();
      observer?.disconnect();
      try { telegram?.offEvent?.("activated", refresh); } catch { /* Optional Telegram event. */ }
      renderer?.destroy();
      renderer = null;
    }
  };
}
