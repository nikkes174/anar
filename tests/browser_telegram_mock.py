"""Keep a test's synthetic WebApp in place instead of loading the real SDK.

The separate browser_local_resources test exercises the actual SDK and bridge.
"""
from pathlib import Path

SDK = (Path(__file__).resolve().parents[1] / "fronted/miniapp/telegram-web-app.js").read_text(encoding="utf-8")


def use_mock_telegram_sdk(context):
    context.route("**/telegram-web-app.js",
                  lambda route: route.fulfill(content_type="text/javascript",
                      body="if (!window.Telegram?.WebApp) {\n" + SDK + "\n}"))
