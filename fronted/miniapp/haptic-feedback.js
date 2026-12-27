// Client-only delegated feedback. Dialogs and re-rendered controls share these listeners.
(() => {
  const installed = Symbol.for("anar.miniapp.haptic-feedback");
  if (document[installed]) return;
  document[installed] = true;

  const clickable = 'button, a[href], summary, input[type="button"], input[type="submit"], ' +
    'input[type="reset"], input[type="checkbox"], input[type="radio"], input[type="file"], [role="button"]';
  let gesture = null;

  function available(control) {
    return control && !control.matches(":disabled") &&
      !control.closest('[aria-disabled="true"], [inert]');
  }

  function softImpact() {
    try {
      const app = window.Telegram?.WebApp;
      if (typeof app?.isVersionAtLeast === "function" && !app.isVersionAtLeast("6.1")) return;
      const feedback = app?.HapticFeedback;
      if (typeof feedback?.impactOccurred === "function") feedback.impactOccurred("soft");
    } catch (_) {
      // Haptics are optional and must never interrupt the action.
    }
  }

  document.addEventListener("pointerdown", event => {
    if (event.isPrimary) gesture = { id: event.pointerId, x: event.clientX, y: event.clientY, moved: false };
  }, { capture: true, passive: true });
  for (const type of ["pointermove", "pointerup"]) {
    document.addEventListener(type, event => {
      if (gesture?.id === event.pointerId &&
          Math.hypot(event.clientX - gesture.x, event.clientY - gesture.y) > 10) gesture.moved = true;
    }, { capture: true, passive: true });
  }
  document.addEventListener("pointercancel", event => {
    if (gesture?.id === event.pointerId) gesture.moved = true;
  }, { capture: true, passive: true });

  document.addEventListener("click", event => {
    if (!event.isTrusted || (event.detail !== 0 && gesture?.moved)) return;
    const target = event.target instanceof Element ? event.target : event.target?.parentElement;
    const control = target?.closest(clickable);
    if (!available(control)) return;
    softImpact();
  }, true);

  // Opening a native select does not trigger feedback; changing its value does.
  // Form submission is deliberately omitted because the submit button already clicks.
  document.addEventListener("change", event => {
    if (event.isTrusted && event.target instanceof HTMLSelectElement && available(event.target)) softImpact();
  }, true);
})();
