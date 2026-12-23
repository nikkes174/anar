from __future__ import annotations

import ipaddress
import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


PROJECT_ROOT = Path(__file__).resolve().parent


def _dotenv_values(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value[:1] == value[-1:] and value[:1] in {"'", '"'}:
            value = value[1:-1]
        if key:
            values[key] = value
    return values


@dataclass(frozen=True)
class Settings:
    app_env: str
    secret_key: str
    database_path: Path
    clinic_timezone: str
    privacy_policy_url: str
    privacy_policy_version: str
    public_domain: str
    admin_domain: str
    public_host: str
    public_port: int
    admin_host: str
    admin_port: int
    admin_session_ttl_seconds: int
    trusted_proxy_hops: int
    trusted_proxy_cidrs: tuple[str, ...]
    miniapp_core_api_url: str
    containerized: bool

    @classmethod
    def load(
        cls,
        overrides: Mapping[str, object] | None = None,
        *,
        project_root: Path = PROJECT_ROOT,
    ) -> "Settings":
        values = _dotenv_values(project_root / ".env")
        values.update(os.environ)
        if overrides:
            values.update({key: str(value) for key, value in overrides.items() if value is not None})

        env_name = values.get("APP_ENV", "development").strip().lower()
        if env_name not in {"development", "production"}:
            raise ValueError("APP_ENV должен быть development или production")
        secret = values.get("SECRET_KEY", "").strip()
        if not secret and env_name != "production":
            secret = secrets.token_urlsafe(48)

        raw_db = values.get("DATABASE_PATH", "instance/anar.sqlite3").strip()
        database_path = Path(raw_db)
        if not database_path.is_absolute():
            database_path = project_root / database_path

        return cls(
            app_env=env_name,
            secret_key=secret,
            database_path=database_path.resolve(),
            clinic_timezone=values.get("CLINIC_TIMEZONE", "").strip(),
            privacy_policy_url=values.get("PRIVACY_POLICY_URL", "").strip(),
            privacy_policy_version=values.get("PRIVACY_POLICY_VERSION", "").strip(),
            public_domain=values.get("PUBLIC_DOMAIN", "").strip().lower().rstrip("."),
            admin_domain=values.get("ADMIN_DOMAIN", "").strip().lower().rstrip("."),
            public_host=values.get("PUBLIC_HOST", "127.0.0.1").strip().lower(),
            public_port=_port(values.get("PUBLIC_PORT", "5000"), "PUBLIC_PORT"),
            admin_host=values.get("ADMIN_HOST", "127.0.0.1").strip().lower(),
            admin_port=_port(values.get("ADMIN_PORT", "5001"), "ADMIN_PORT"),
            admin_session_ttl_seconds=_integer(
                values.get("ADMIN_SESSION_TTL_SECONDS", "28800"),
                "ADMIN_SESSION_TTL_SECONDS",
                minimum=300,
                maximum=604800,
            ),
            trusted_proxy_hops=_integer(
                values.get("TRUSTED_PROXY_HOPS", "0"),
                "TRUSTED_PROXY_HOPS",
                minimum=0,
                maximum=5,
            ),
            trusted_proxy_cidrs=_proxy_cidrs(
                values.get("TRUSTED_PROXY_CIDRS", "127.0.0.1/32,::1/128")
            ),
            miniapp_core_api_url=values.get("MINIAPP_CORE_API_URL", "").strip().rstrip("/"),
            containerized=values.get("CONTAINERIZED", "false").strip().lower() in {"1", "true", "yes"},
        )

    def timezone(self) -> ZoneInfo | None:
        if not self.clinic_timezone:
            return None
        try:
            return ZoneInfo(self.clinic_timezone)
        except ZoneInfoNotFoundError:
            return None

    def privacy_policy_is_configured(self) -> bool:
        if not self.privacy_policy_version:
            return False
        try:
            parsed = urlsplit(self.privacy_policy_url)
        except ValueError:
            return False
        if parsed.scheme not in ({"https"} if self.app_env == "production" else {"http", "https"}):
            return False
        return bool(parsed.netloc and parsed.hostname and not parsed.username and not parsed.password)

    def booking_is_configured(self) -> bool:
        return self.timezone() is not None and self.privacy_policy_is_configured()

    def validate_production(self) -> None:
        if self.app_env != "production":
            return
        errors = []
        if len(self.secret_key.encode("utf-8")) < 32:
            errors.append("SECRET_KEY должен содержать не менее 32 байт")
        if self.timezone() is None:
            errors.append("CLINIC_TIMEZONE должен быть корректным IANA-идентификатором")
        if not _valid_domain(self.public_domain):
            errors.append("PUBLIC_DOMAIN должен содержать домен без схемы и пути")
        if not _valid_domain(self.admin_domain):
            errors.append("ADMIN_DOMAIN должен содержать домен без схемы и пути")
        if self.public_domain == self.admin_domain:
            errors.append("PUBLIC_DOMAIN и ADMIN_DOMAIN должны различаться")
        allowed_hosts = {"127.0.0.1", "::1", "0.0.0.0"} if self.containerized else {"127.0.0.1", "::1"}
        if self.public_host not in allowed_hosts or self.admin_host not in allowed_hosts:
            errors.append("PUBLIC_HOST и ADMIN_HOST должны быть loopback-адресами за Caddy")
        if self.trusted_proxy_hops and not self.trusted_proxy_cidrs:
            errors.append("TRUSTED_PROXY_CIDRS обязателен при доверии к forwarded-заголовкам")
        if not self.privacy_policy_is_configured():
            errors.append("PRIVACY_POLICY_URL и PRIVACY_POLICY_VERSION обязательны")
        if errors:
            raise ValueError("Некорректная production-конфигурация: " + "; ".join(errors))

    def flask_config(self) -> dict[str, object]:
        return {
            "SECRET_KEY": self.secret_key,
            "APP_ENV": self.app_env,
            "DATABASE_PATH": str(self.database_path),
            "CLINIC_TIMEZONE": self.clinic_timezone,
            "PRIVACY_POLICY_URL": self.privacy_policy_url,
            "PRIVACY_POLICY_VERSION": self.privacy_policy_version,
            "PUBLIC_DOMAIN": self.public_domain,
            "ADMIN_DOMAIN": self.admin_domain,
            "PUBLIC_HOST": self.public_host,
            "PUBLIC_PORT": self.public_port,
            "ADMIN_HOST": self.admin_host,
            "ADMIN_PORT": self.admin_port,
            "ADMIN_SESSION_TTL_SECONDS": self.admin_session_ttl_seconds,
            "TRUSTED_PROXY_HOPS": self.trusted_proxy_hops,
            "TRUSTED_PROXY_CIDRS": ",".join(self.trusted_proxy_cidrs),
            "MINIAPP_CORE_API_URL": self.miniapp_core_api_url,
            "CONTAINERIZED": self.containerized,
            "SESSION_COOKIE_SECURE": self.app_env == "production",
            "MAX_CONTENT_LENGTH": 64 * 1024,
        }


def _integer(value: object, name: str, *, minimum: int, maximum: int) -> int:
    try:
        parsed = int(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} должен быть целым числом") from error
    if parsed < minimum or parsed > maximum:
        raise ValueError(f"{name} вне допустимого диапазона")
    return parsed


def _port(value: object, name: str) -> int:
    return _integer(value, name, minimum=1, maximum=65535)


def _proxy_cidrs(value: object) -> tuple[str, ...]:
    raw_values = [part.strip() for part in str(value).split(",") if part.strip()]
    try:
        return tuple(str(ipaddress.ip_network(part, strict=False)) for part in raw_values)
    except ValueError as error:
        raise ValueError("TRUSTED_PROXY_CIDRS содержит некорректную сеть") from error


def _valid_domain(value: str) -> bool:
    if not value or any(char in value for char in "/:@?#"):
        return False
    try:
        parsed = urlsplit(f"https://{value}")
        return bool(parsed.hostname == value and parsed.path == "")
    except ValueError:
        return False
