// Add the Telegram 8.x display events used by our shell to the MIT-licensed
// TelegramMessenger/TGMiniAppsJsSDK release. Authentication remains in the SDK.
(() => {
  const app = window.Telegram?.WebApp;
  const bridge = window.Telegram?.WebView;
  if (!app || !bridge || typeof app.isVersionAtLeast !== "function") return;

  const insets = () => ({ top: 0, bottom: 0, left: 0, right: 0 });
  const device = insets();
  const content = insets();
  let fullscreen = Boolean(bridge.initParams?.tgWebAppFullscreen);
  const emit = (name, payload) => bridge.callEventCallbacks("webview:" + name, callback => {
    callback.call(app, payload);
  });
  const updateInsets = (target, data, event) => {
    if (!data) return;
    for (const side of Object.keys(target)) {
      if (Number.isFinite(data[side]) && data[side] >= 0) target[side] = data[side];
    }
    emit(event);
  };

  Object.defineProperties(app, {
    safeAreaInset: { get: () => ({ ...device }), enumerable: true },
    contentSafeAreaInset: { get: () => ({ ...content }), enumerable: true },
    isFullscreen: { get: () => fullscreen, enumerable: true },
  });
  bridge.onEvent("safe_area_changed", (_, data) => updateInsets(device, data, "safeAreaChanged"));
  bridge.onEvent("content_safe_area_changed", (_, data) => updateInsets(content, data, "contentSafeAreaChanged"));
  bridge.onEvent("fullscreen_changed", (_, data) => {
    if (!data || typeof data.is_fullscreen !== "boolean") return;
    fullscreen = data.is_fullscreen;
    emit("fullscreenChanged");
  });
  bridge.onEvent("fullscreen_failed", (_, data) => {
    if (data?.error === "ALREADY_FULLSCREEN") {
      fullscreen = true;
      emit("fullscreenChanged");
      return;
    }
    emit("fullscreenFailed", { error: data?.error });
  });
  app.requestFullscreen = () => {
    if (!app.isVersionAtLeast("8.0")) throw new Error("WebAppMethodUnsupported");
    bridge.postEvent("web_app_request_fullscreen");
  };
  app.setBottomBarColor = color => {
    if (!app.isVersionAtLeast("7.10")) return;
    if (!/^(#[\da-f]{6}|bg_color|secondary_bg_color|bottom_bar_bg_color)$/i.test(color)) return;
    bridge.postEvent("web_app_set_bottom_bar_color", false, { color });
  };
  if (app.isVersionAtLeast("8.0")) {
    bridge.postEvent("web_app_request_safe_area");
    bridge.postEvent("web_app_request_content_safe_area");
  }
})();
