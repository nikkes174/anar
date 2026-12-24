(() => {
  const tg = window.Telegram && window.Telegram.WebApp;
  const root = document.documentElement;
  const inTelegram = Boolean(tg && (tg.initData || (tg.platform && tg.platform !== "unknown")));
  const mobile = inTelegram && ["ios", "android", "android_x"].includes(tg.platform);
  let fullscreenRequested = false;
  let fullscreenFailed = false;

  function setPixels(name, value) {
    root.style.setProperty(name, `${value}px`);
  }

  function positive(value) {
    return Number.isFinite(value) && value > 0;
  }

  function updateViewport() {
    const viewport = window.visualViewport;
    const visualHeight = viewport && viewport.height;
    const reported = inTelegram && tg.viewportHeight;
    const stable = inTelegram && tg.viewportStableHeight;
    const liveHeights = [visualHeight, reported].filter(positive);
    const height = liveHeights.length ? Math.min(...liveHeights)
      : positive(stable) ? stable : window.innerHeight;
    if (positive(height)) setPixels("--app-visible-height", height);
    if (positive(stable)) setPixels("--app-stable-height", stable);
    setPixels("--app-visible-top", Math.max(0, Number(viewport && viewport.offsetTop) || 0));
  }

  updateViewport();
  window.addEventListener("resize", updateViewport, { passive: true });
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", updateViewport, { passive: true });
    window.visualViewport.addEventListener("scroll", updateViewport, { passive: true });
  }
  if (!inTelegram) return;
  root.classList.add("telegram-webapp");

  function updateInsets() {
    for (const side of ["top", "right", "bottom", "left"]) {
      for (const [name, values] of [["safe", tg.safeAreaInset], ["content", tg.contentSafeAreaInset]]) {
        const value = values && values[side];
        setPixels(`--app-${name}-${side}`, Number.isFinite(value) && value >= 0 ? value : 0);
      }
    }
    // Telegram may publish an all-zero snapshot before its fullscreen controls
    // are laid out. Retain conservative mobile fallbacks until positive values
    // arrive; a later SDK event replaces them without storing session context.
    const fullscreen = !fullscreenFailed && (fullscreenRequested || tg.isFullscreen === true);
    const provisional = mobile && fullscreen;
    setPixels("--app-device-fallback-top", provisional && !positive(tg.safeAreaInset?.top)
      ? (tg.platform === "ios" ? 47 : 24) : 0);
    setPixels("--app-content-fallback-top", provisional && !positive(tg.contentSafeAreaInset?.top) ? 48 : 0);
    updateViewport();
  }

  function expand() {
    fullscreenRequested = false;
    fullscreenFailed = true;
    if (typeof tg.expand === "function") tg.expand();
    updateInsets();
  }

  if (typeof tg.onEvent === "function") {
    for (const event of ["safeAreaChanged", "contentSafeAreaChanged", "viewportChanged"]) {
      tg.onEvent(event, updateInsets);
    }
    tg.onEvent("fullscreenChanged", () => {
      fullscreenRequested = false;
      fullscreenFailed = false;
      updateInsets();
    });
    tg.onEvent("fullscreenFailed", expand);
  }
  window.addEventListener("resize", updateInsets, { passive: true });
  for (const method of ["setHeaderColor", "setBackgroundColor", "setBottomBarColor"]) {
    if (typeof tg[method] === "function") {
      try { tg[method]("#28133D"); } catch (_) { /* Older clients may reject custom colors. */ }
    }
  }
  if (typeof tg.ready === "function") tg.ready();
  if (typeof tg.requestFullscreen === "function" && (!tg.isVersionAtLeast || tg.isVersionAtLeast("8.0"))) {
    if (!tg.isFullscreen) {
      fullscreenRequested = true;
      try { Promise.resolve(tg.requestFullscreen()).catch(expand); }
      catch (_) { expand(); }
    }
  } else if (typeof tg.expand === "function") tg.expand();
  updateInsets();
})();
