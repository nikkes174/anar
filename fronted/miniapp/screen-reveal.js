// A short, non-blocking entrance for a newly opened screen. Re-renders reuse
// the timeline so form edits and habit marks never replay the entrance.
let motion;
const seenNav = new WeakSet();
let screen = "", started = 0, frame = 0, layers = [], observer = null, observedHost = null, loaded = false, navAnimation = null, currentMain = null;

function clearParticles() {
  cancelAnimationFrame(frame);
  frame = 0;
  for (const layer of layers) {
    layer.canvas.remove();
    layer.heading.classList.remove("screen-reveal-heading");
  }
  layers = [];
}

function particles(heading) {
  const box = heading.getBoundingClientRect();
  if (!box.width || !box.height) return;
  const ratio = Math.min(devicePixelRatio || 1, 1.5);
  const canvas = document.createElement("canvas");
  canvas.className = "screen-reveal-particles";
  canvas.setAttribute("aria-hidden", "true");
  canvas.width = Math.ceil(box.width * ratio);
  canvas.height = Math.ceil(box.height * ratio);
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const style = getComputedStyle(heading);
  ctx.scale(ratio, ratio);
  ctx.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const text = heading.textContent;
  const metrics = ctx.measureText(text);
  const baseline = (box.height + (metrics.actualBoundingBoxAscent || parseFloat(style.fontSize) * 0.8) -
    (metrics.actualBoundingBoxDescent || 0)) / 2;
  ctx.fillText(text, 0, baseline);
  const image = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
  ctx.clearRect(0, 0, box.width, box.height);
  const points = [];
  for (let y = 2; y < canvas.height; y += Math.ceil(6 * ratio)) {
    for (let x = 2; x < canvas.width; x += Math.ceil(6 * ratio)) {
      if (image[(y * canvas.width + x) * 4 + 3] < 110) continue;
      const seed = points.length * 2.39996;
      points.push({ x: x / ratio, y: y / ratio, dx: Math.cos(seed) * 15, dy: Math.sin(seed) * 13 });
    }
  }
  heading.classList.add("screen-reveal-heading");
  heading.append(canvas);
  layers.push({ canvas, heading, ctx, points: points.filter((_, index) => index % Math.max(1, Math.ceil(points.length / 65)) === 0),
    width: box.width, height: box.height });
}

function draw(now) {
  const progress = Math.min(1, (now - started) / 420);
  if (motion.matches || progress >= 1) { clearParticles(); return; }
  const remaining = Math.pow(1 - progress, 3);
  for (const { ctx, points, width, height } of layers) {
    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = `rgba(229, 211, 255, ${Math.sin(Math.PI * progress) * 0.85})`;
    for (const point of points) {
      ctx.beginPath();
      ctx.arc(point.x + point.dx * remaining, point.y + point.dy * remaining, 0.8 + remaining * 0.5, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  frame = requestAnimationFrame(draw);
}

function enter(elements, elapsed = 0) {
  if (motion.matches) return;
  elements.forEach((element, index) => {
    const delay = Math.min(index * 28, 160);
    if (elapsed >= delay + 340) return;
    element.classList.add("screen-reveal-item");
    element.style.setProperty("--reveal-delay", `${delay - elapsed}ms`);
    element.addEventListener("animationend", () => {
      element.classList.remove("screen-reveal-item");
      element.style.removeProperty("--reveal-delay");
    }, { once: true });
  });
}

function revealItems(main, elapsed = 0) {
  const items = [...main.children].filter(el => !el.matches("footer, dna-loader"));
  enter(items, elapsed);
  if (elapsed >= 420) return;
  for (const heading of main.querySelectorAll("h1, h2")) {
    if (heading.getBoundingClientRect().top < innerHeight && layers.length < 2) particles(heading);
  }
  if (layers.length) frame = requestAnimationFrame(draw);
}

function revealContent(main, nav) {
  loaded = true;
  currentMain = main;
  if (motion.matches) return;
  started = performance.now();
  revealItems(main);
  if (nav && !seenNav.has(nav)) {
    seenNav.add(nav);
    const animation = nav.animate?.([{ opacity: 0 }, { opacity: 1 }], { duration: 280, delay: 320, fill: "both", easing: "ease-out" });
    navAnimation = animation || null;
    if (animation) animation.onfinish = () => {
      animation.cancel();
      if (navAnimation === animation) navAnimation = null;
    };
  }
}

export function revealScreen(main, nav, key, ready = true) {
  if (!motion) {
    motion = matchMedia("(prefers-reduced-motion: reduce)");
    motion.addEventListener("change", () => {
      if (!motion.matches) return;
      clearParticles();
      navAnimation?.cancel();
      navAnimation = null;
      for (const item of document.querySelectorAll(".screen-reveal-item")) {
        item.classList.remove("screen-reveal-item");
        item.style.removeProperty("--reveal-delay");
      }
    });
  }
  const changed = key !== screen;
  if (changed) {
    screen = key; loaded = false; currentMain = null;
    observer?.disconnect(); observer = observedHost = null;
    clearParticles();
    navAnimation?.cancel(); navAnimation = null;
  }
  // The navigation is already visible while the screen waits for data.
  // Do not fade it out when the content becomes ready.
  if (nav && !ready) seenNav.add(nav);
  // Start the timeline only once the destination's actual content exists.
  // Subsequent renders (form edits, marks and refreshes) do not replay it.
  if (ready && !loaded) revealContent(main, nav);
  else if (ready && loaded && currentMain !== main) {
    // Rendering replaces the screen DOM. Continue an in-flight entrance at
    // its original time rather than cutting it off or starting it again.
    const elapsed = performance.now() - started;
    currentMain = main;
    if (!motion.matches && elapsed < 500) {
      clearParticles();
      revealItems(main, elapsed);
    }
  }
  const habitHost = main.querySelector(".habit-client");
  if (habitHost && !loaded && observedHost !== habitHost) {
    observer?.disconnect();
    observedHost = habitHost;
    const showHabits = () => {
      if (loaded || habitHost.querySelector("dna-loader") || !habitHost.querySelector(".habit-heading")) return;
      observer?.disconnect(); observer = null;
      revealContent(main, nav);
    };
    observer = new MutationObserver(showHabits);
    observer.observe(habitHost, { childList: true, subtree: true });
    showHabits();
    // Disconnect when leaving the screen even if loading fails.
  }
}
