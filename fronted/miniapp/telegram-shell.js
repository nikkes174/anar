(() => {
  const root = document.documentElement;
  function updateViewport() {
    const viewport = window.visualViewport;
    const height = viewport ? viewport.height : window.innerHeight;
    if (height) root.style.setProperty("--app-visible-height", `${height}px`);
    root.style.setProperty("--app-visible-top", `${viewport ? viewport.offsetTop || 0 : 0}px`);
  }
  updateViewport();
  window.addEventListener("resize", updateViewport, { passive: true });
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", updateViewport, { passive: true });
    window.visualViewport.addEventListener("scroll", updateViewport, { passive: true });
  }
  const tg = window.Telegram && window.Telegram.WebApp;
  if (!tg || !(tg.initData || (tg.platform && tg.platform !== "unknown"))) return;
  root.classList.add("telegram-webapp");
  function updateInsets() {
    for (const side of ["top", "right", "bottom", "left"]) {
      for (const [name, values] of [["safe", tg.safeAreaInset], ["content", tg.contentSafeAreaInset]]) {
        const value = values && values[side];
        if (Number.isFinite(value) && value >= 0) root.style.setProperty(`--app-${name}-${side}`, `${value}px`);
      }
    }
    if (["ios", "android", "android_x"].includes(tg.platform) && !(tg.contentSafeAreaInset && tg.contentSafeAreaInset.top)) {
      root.style.setProperty("--app-content-top", "56px");
    }
    updateViewport();
  }
  const expand = () => { if (typeof tg.expand === "function") tg.expand(); updateInsets(); };
  for (const event of ["safeAreaChanged", "contentSafeAreaChanged", "fullscreenChanged", "viewportChanged"]) {
    if (typeof tg.onEvent === "function") tg.onEvent(event, updateInsets);
  }
  if (typeof tg.onEvent === "function") tg.onEvent("fullscreenFailed", expand);
  window.addEventListener("resize", updateInsets, { passive: true });
  updateInsets();
  for (const method of ["setHeaderColor", "setBackgroundColor", "setBottomBarColor"]) {
    if (typeof tg[method] === "function") { try { tg[method]("#28133D"); } catch (_) { /* Older clients may reject custom colors. */ } }
  }
  if (typeof tg.ready === "function") tg.ready();
  if (typeof tg.requestFullscreen === "function" && (!tg.isVersionAtLeast || tg.isVersionAtLeast("8.0"))) {
    try { if (!tg.isFullscreen) tg.requestFullscreen(); } catch (_) { expand(); }
  } else expand();
  updateInsets();
})();
