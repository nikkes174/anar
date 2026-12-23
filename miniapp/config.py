from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _dotenv_values(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key.strip():
            values[key.strip()] = value
    return values


def _integer(values: Mapping[str, str], key: str, default: int, minimum: int, maximum: int) -> int:
    raw = values.get(key, str(default)).strip()
    try:
        result = int(raw)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{key} должен быть целым числом") from error
    if not minimum <= result <= maximum:
        raise ValueError(f"{key} должен быть в диапазоне {minimum}..{maximum}")
    return result


@dataclass(frozen=True)
class CoreSettings:
    app_env: str
    secret_key: str
    database_url: str
    telegram_bot_token: str
    telegram_bot_username: str
    miniapp_url: str
    init_data_ttl_seconds: int
    session_ttl_seconds: int
    session_cookie_name: str
    session_cookie_secure: bool
    reservation_ttl_seconds: int
    yookassa_shop_id: str
    yookassa_secret_key: str
    yookassa_api_url: str
    admin_session_ttl_seconds: int
    private_materials_dir: Path
    privacy_policy_url: str
    privacy_policy_version: str
    clinic_timezone: str
    admin_telegram_ids: tuple[int, ...]

    @classmethod
    def load(
        cls,
        overrides: Mapping[str, object] | None = None,
        *,
        project_root: Path = PROJECT_ROOT,
    ) -> "CoreSettings":
        values = _dotenv_values(project_root / ".env")
        values.update(os.environ)
        if overrides:
            values.update({key: str(value) for key, value in overrides.items() if value is not None})
        app_env = values.get("APP_ENV", "development").strip().lower()
        if app_env not in {"development", "testing", "production"}:
            raise ValueError("APP_ENV должен быть development, testing или production")
        database_url = values.get("MINIAPP_DATABASE_URL", "").strip()
        if database_url.startswith("postgresql://"):
            database_url = database_url.replace("postgresql://", "postgresql+asyncpg://", 1)
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql+asyncpg://", 1)
        secret_key = values.get("SECRET_KEY", "").strip()
        if not secret_key and app_env != "production":
            secret_key = secrets.token_urlsafe(48)
        return cls(
            app_env=app_env,
            secret_key=secret_key,
            database_url=database_url,
            telegram_bot_token=values.get("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_bot_username=values.get("TELEGRAM_BOT_USERNAME", "").strip().lstrip("@"),
            miniapp_url=values.get("MINIAPP_URL", "").strip(),
            init_data_ttl_seconds=_integer(values, "TELEGRAM_INIT_DATA_TTL_SECONDS", 300, 30, 900),
            session_ttl_seconds=_integer(values, "MINIAPP_SESSION_TTL_SECONDS", 86400, 300, 604800),
            session_cookie_name=values.get("MINIAPP_SESSION_COOKIE", "anar_miniapp_session").strip(),
            session_cookie_secure=values.get("MINIAPP_SESSION_COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes"},
            reservation_ttl_seconds=_integer(values, "BOOKING_RESERVATION_TTL_SECONDS", 900, 60, 3600),
            yookassa_shop_id=values.get("YOOKASSA_SHOP_ID", "").strip(),
            yookassa_secret_key=values.get("YOOKASSA_SECRET_KEY", "").strip(),
            yookassa_api_url=values.get("YOOKASSA_API_URL", "https://api.yookassa.ru/v3").strip().rstrip("/"),
            admin_session_ttl_seconds=_integer(values, "MINIAPP_ADMIN_SESSION_TTL_SECONDS", 28800, 300, 604800),
            private_materials_dir=Path(values.get("MINIAPP_PRIVATE_MATERIALS_DIR", str(project_root / "var" / "private-materials"))).resolve(),
            privacy_policy_url=values.get("PRIVACY_POLICY_URL", "").strip(),
            privacy_policy_version=values.get("PRIVACY_POLICY_VERSION", "").strip(),
            clinic_timezone=values.get("CLINIC_TIMEZONE", "Europe/Moscow").strip(),
            admin_telegram_ids=tuple(int(value.strip()) for value in values.get("ADMIN_TELEGRAM_IDS", "").split(",") if value.strip().isdigit()),
        )

    def validate_for_runtime(self) -> None:
        if self.database_url and not self.database_url.startswith("postgresql+asyncpg://"):
            raise ValueError("MINIAPP_DATABASE_URL должен указывать на PostgreSQL через asyncpg")
        if self.app_env == "production":
            if not self.database_url:
                raise ValueError("MINIAPP_DATABASE_URL обязателен в production")
            if len(self.secret_key.encode("utf-8")) < 32:
                raise ValueError("SECRET_KEY должен содержать не менее 32 байт")
            if not self.telegram_bot_token:
                raise ValueError("TELEGRAM_BOT_TOKEN обязателен в production")
            if not self.admin_telegram_ids:
                raise ValueError("ADMIN_TELEGRAM_IDS обязателен в production")
            if not self.miniapp_url.startswith("https://"):
                raise ValueError("MINIAPP_URL должен использовать HTTPS в production")
            if not self.session_cookie_secure:
                raise ValueError("MINIAPP_SESSION_COOKIE_SECURE должен быть включён в production")
