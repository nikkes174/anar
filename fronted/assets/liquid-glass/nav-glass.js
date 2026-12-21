import { createGlassRenderer } from "./glass-renderer.js";

export function initLiquidNav(nav, renderer = null) {
  if (!nav) return () => {};

  const lens = nav.querySelector(".liquid-nav__lens");
  const links = [...nav.querySelectorAll(":scope > a")];
  if (!lens || !links.length) return () => {};

  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const state = [0, 0, 0, 0];
  const target = [0, 0, 0, 0];
  const velocity = [0, 0, 0, 0];
  const stiffness = 320;
  const damping = 24;

  let currentLink = null;
  let visible = false;
  let frame = 0;
  let lastTime = 0;

  const events = new AbortController();
  const options = { signal: events.signal };
  nav.classList.toggle("is-glass-fallback", !renderer);

  function measure(link) {
    const parent = nav.getBoundingClientRect();
    const rect = link.getBoundingClientRect();
    return [
      rect.left - parent.left - nav.clientLeft,
      rect.top - parent.top - nav.clientTop,
      rect.width,
      rect.height
    ];
  }

  function paint() {
    const [x, y, width, height] = state;
    lens.style.transform = "translate3d(" + x + "px, " + y + "px, 0)";
    lens.style.width = Math.max(1, width) + "px";
    lens.style.height = Math.max(1, height) + "px";
    renderer?.render?.({ x, y, width, height });
  }

  function tick(time) {
    frame = 0;
    if (!visible) return;

    const dt = lastTime ? Math.min((time - lastTime) / 1000, 0.032) : 1 / 60;
    lastTime = time;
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

    paint();
    if (moving || renderer?.live) frame = requestAnimationFrame(tick);
  }

  function start() {
    if (!frame) {
      lastTime = 0;
      frame = requestAnimationFrame(tick);
    }
  }

  function show(link) {
    currentLink = link;
    target.splice(0, 4, ...measure(link));
    if (reduced.matches) {
      state.splice(0, 4, ...target);
      velocity.fill(0);
      paint();
    } else if (!visible) {
      const [x, y, width, height] = target;
      const initialWidth = width * 0.82;
      const initialHeight = height * 0.82;
      state.splice(
        0,
        4,
        x + (width - initialWidth) / 2,
        y + (height - initialHeight) / 2,
        initialWidth,
        initialHeight
      );
      velocity.fill(0);
      paint();
    }
    visible = true;
    lens.classList.add("is-visible");
    if (!reduced.matches) start();
  }

  function hide() {
    visible = false;
    currentLink = null;
    lens.classList.remove("is-visible");
    cancelAnimationFrame(frame);
    frame = 0;
    lastTime = 0;
    velocity.fill(0);
  }

  links.forEach(link => {
    link.addEventListener("pointerenter", event => {
      if (event.pointerType !== "touch") show(link);
    }, options);
    link.addEventListener("focus", () => show(link), options);
  });

  nav.addEventListener("pointerleave", () => {
    const focused = links.find(link => link.matches(":focus-visible"));
    focused ? show(focused) : hide();
  }, options);

  nav.addEventListener("focusout", event => {
    if (!nav.contains(event.relatedTarget)) {
      const hovered = links.find(link => link.matches(":hover"));
      hovered ? show(hovered) : hide();
    }
  }, options);

  nav.addEventListener("pointermove", event => {
    if (visible) renderer?.setPointer?.(event.clientX, event.clientY);
  }, options);

  const observer = new ResizeObserver(() => {
    if (currentLink && nav.getClientRects().length) show(currentLink);
    else if (visible) hide();
  });
  observer.observe(nav);
  links.forEach(link => observer.observe(link));

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) hide();
  }, options);

  reduced.addEventListener("change", () => {
    cancelAnimationFrame(frame);
    frame = 0;
    if (currentLink) show(currentLink);
  }, options);

  return () => {
    hide();
    events.abort();
    observer.disconnect();
    renderer?.destroy?.();
  };
}

export function createLiquidNav(nav) {
  if (!nav) return () => {};
  let renderer = null;
  try {
    renderer = createGlassRenderer(nav);
  } catch (error) {
    nav.classList.add("is-glass-fallback");
    console.warn("Liquid Glass WebGL unavailable; using CSS fallback.", error);
  }
  return initLiquidNav(nav, renderer);
}
