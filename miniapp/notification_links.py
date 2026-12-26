"""Telegram Web App links derived only from the configured HTTPS origin."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo


def webapp_link(base: str, *, admin: bool = False, **params: str) -> str | None:
    parts = urlsplit(base)
    if parts.scheme != "https" or not parts.netloc or parts.username or parts.password:
        return None
    path = "/admin/" if admin else (parts.path if parts.path not in ("", "/") else "/miniapp/")
    query = [(key, value) for key, value in parse_qsl(parts.query) if key not in {"screen", "renew", "client", "service_id"}]
    return urlunsplit((parts.scheme, parts.netloc, path, urlencode([*query, *params.items()]), ""))


def client_webapp_markup(base: str, label: str, **params: str) -> InlineKeyboardMarkup | None:
    url = webapp_link(base, **params)
    if not url:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label, web_app=WebAppInfo(url=url))]])


def admin_card_button(base: str, user_id: int) -> InlineKeyboardButton | None:
    url = webapp_link(base, admin=True, client=str(user_id))
    return InlineKeyboardButton(text="Открыть карточку клиента", web_app=WebAppInfo(url=url)) if url else None
