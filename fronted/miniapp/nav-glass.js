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
  let disposed = false;

  function mode() {
    nav.classList.toggle("is-glass-fallback", !renderer);
    nav.dataset.glassMode = renderer ? "webgl" : "fallback";
    delete nav.dataset.glassReady;
  }
  mode();

  function measure(link) {
    const parent = nav.getBoundingClientRect(), rect = link.getBoundingClientRect();
    return [rect.left - parent.left - nav.clientLeft, rect.top - parent.top - nav.clientTop, rect.width, rect.height];
  }

  function paint(now, moving) {
    const [baseX, baseY, baseWidth, baseHeight] = state;
    // Stretch along the direction of travel, then settle back into the tab.
    const stretch = Math.min(0.12, Math.abs(velocity[0]) / 9000);
    const width = baseWidth * (1 + stretch), height = baseHeight * (1 - stretch * 0.25);
    const x = baseX - (width - baseWidth) / 2, y = baseY + (baseHeight - height) / 2;
    lens.style.transform = "translate3d(" + x + "px, " + y + "px, 0)";
    lens.style.width = Math.max(1, width) + "px";
    lens.style.height = Math.max(1, height) + "px";
    // Limit idle rendering and texture uploads to 15 Hz while the spring
    // follows display frames during a transition.
    if (renderer && (moving || !lastPaint || now - lastPaint >= 67 || reduced.matches)) {
      try {
        renderer.render({ x, y, width, height }, now, pointer);
        nav.dataset.glassReady = "";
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
    if (!rect[2] || !rect[3]) return;
    const first = !active;
    active = link;
    target.splice(0, 4, ...rect);
    if (first || immediate || reduced.matches) {
      state.splice(0, 4, ...target);
      velocity.fill(0);
    }
    lens.classList.add("is-visible");
    lastPaint = 0;
    schedule();
  }

  function refresh() {
    if (active) update(active, true);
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
    if (!document.hidden) schedule();
  }, options);
  reduced.addEventListener("change", () => {
    cancelAnimationFrame(frame);
    clearTimeout(idleTimer);
    idleTimer = 0;
    frame = lastTime = lastPaint = 0;
    if (active) update(active, true);
  }, options);
  const observer = new ResizeObserver(refresh);
  observer.observe(nav);
  for (const link of nav.querySelectorAll(".miniapp-nav-item")) observer.observe(link);

  return {
    update,
    refresh: () => { lastPaint = 0; schedule(); },
    destroy() {
      if (disposed) return;
      disposed = true;
      cancelAnimationFrame(frame);
      clearTimeout(idleTimer);
      clearTimeout(pointerTimer);
      events.abort();
      observer.disconnect();
      renderer?.destroy();
      renderer = null;
    }
  };
}
