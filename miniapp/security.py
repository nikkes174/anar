from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl


@dataclass(frozen=True)
class TelegramIdentity:
    user_id: int
    username: str | None
    first_name: str
    last_name: str
    start_param: str | None
    auth_date: int


def verify_telegram_init_data(
    init_data: str,
    bot_token: str,
    *,
    now: int | None = None,
    max_age_seconds: int = 300,
    future_skew_seconds: int = 30,
) -> TelegramIdentity:
    if not isinstance(init_data, str) or not init_data or len(init_data) > 8192:
        raise ValueError("Некорректные данные запуска Telegram")
    if not bot_token:
        raise ValueError("Telegram авторизация не настроена")
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError as error:
        raise ValueError("Некорректные данные запуска Telegram") from error
    values: dict[str, str] = {}
    for key, value in pairs:
        if key in values:
            raise ValueError("Некорректные данные запуска Telegram")
        values[key] = value
    supplied_hash = values.pop("hash", "")
    if len(supplied_hash) != 64:
        raise ValueError("Подпись Telegram недействительна")
    check_string = "\n".join(f"{key}={values[key]}" for key in sorted(values))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, supplied_hash.lower()):
        raise ValueError("Подпись Telegram недействительна")
    try:
        auth_date = int(values["auth_date"])
        user = json.loads(values["user"])
        user_id = int(user["id"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise ValueError("В данных Telegram отсутствует идентификатор пользователя") from error
    current = int(time.time()) if now is None else now
    age = current - auth_date
    if age < -future_skew_seconds or age > max_age_seconds:
        raise ValueError("Срок входа через Telegram истёк")
    if user_id <= 0 or not isinstance(user, dict):
        raise ValueError("Некорректный пользователь Telegram")
    username = user.get("username")
    start_param = values.get("start_param")
    return TelegramIdentity(
        user_id=user_id,
        username=username[:64] if isinstance(username, str) else None,
        first_name=user.get("first_name", "")[:100] if isinstance(user.get("first_name", ""), str) else "",
        last_name=user.get("last_name", "")[:100] if isinstance(user.get("last_name", ""), str) else "",
        start_param=start_param[:128] if isinstance(start_param, str) else None,
        auth_date=auth_date,
    )


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
