from __future__ import annotations

import secrets
import uuid
import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.accompaniment_access import paid_programs
from miniapp.config import CoreSettings
from miniapp.db import get_session
from miniapp.models import AccessGrant, AdminSession, AdminUser, AppSetting, InitDataExchange, RateLimit, User, UserSession
from miniapp.security import TelegramIdentity, token_hash, verify_telegram_init_data


router = APIRouter(prefix="/api/miniapp", tags=["miniapp-auth"])
admin_router = APIRouter(prefix="/api/admin/auth", tags=["admin-auth"])


class TelegramAuthPayload(BaseModel):
    init_data: str = Field(min_length=1, max_length=8192)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _profile(user: User) -> dict[str, object]:
    return {
        "id": user.id,
        "telegram_user_id": user.telegram_user_id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "timezone": user.timezone,
    }


async def _access_state(session: AsyncSession, user_id: int) -> dict[str, object]:
    now = _utcnow()
    grants = (await session.scalars(
        select(AccessGrant.grant_type).where(
            AccessGrant.client_id == user_id,
            AccessGrant.status == "active",
            AccessGrant.starts_at <= now,
            (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > now),
        )
    )).all()
    types = set(grants)
    accompaniment = bool(await paid_programs(session, user_id))
    return {
        "cabinet": "cabinet" in types,
        "consultation": "consultation" in types,
        "accompaniment": accompaniment,
        "accompaniment_history": False,
    }


async def current_client(request: Request, session: AsyncSession = Depends(get_session)) -> User:
    settings: CoreSettings = request.app.state.settings
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="Требуется вход через Telegram")
    now = _utcnow()
    query = (
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == token_hash(token),
            UserSession.expires_at > now,
            UserSession.revoked_at.is_(None),
        )
    )
    user = await session.scalar(query)
    if user is None:
        raise HTTPException(status_code=401, detail="Сессия истекла")
    return user


async def current_admin(request: Request, session: AsyncSession = Depends(get_session)) -> AdminUser:
    settings: CoreSettings = request.app.state.settings
    token = request.cookies.get("anar_core_admin_session")
    if not token or not token.startswith("tg."):
        raise HTTPException(status_code=401, detail="Требуется административный вход")
    client = await current_client(request, session)
    now = _utcnow()
    admin = await session.scalar(
        select(AdminUser)
        .join(AdminSession, AdminSession.admin_id == AdminUser.id)
        .where(
            AdminSession.token_hash == token_hash(token),
            AdminSession.expires_at > now,
            AdminSession.revoked_at.is_(None),
            AdminUser.is_active.is_(True),
        )
    )
    if admin is None:
        raise HTTPException(status_code=401, detail="Сессия администратора истекла")
    if admin.telegram_user_id != client.telegram_user_id or admin.telegram_user_id not in settings.admin_telegram_ids:
        raise HTTPException(status_code=403, detail="Административный доступ отозван")
    return admin


async def require_cabinet(user: User, session: AsyncSession) -> None:
    now = _utcnow()
    grant = await session.scalar(select(AccessGrant.id).where(
        AccessGrant.client_id == user.id, AccessGrant.grant_type == "cabinet", AccessGrant.status == "active",
        AccessGrant.starts_at <= now, (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > now),
    ).limit(1))
    if grant is None:
        raise HTTPException(status_code=403, detail="Нет доступа к личному кабинету")


async def require_accompaniment(user: User, session: AsyncSession, *, lock: bool = False) -> list:
    programs = await paid_programs(session, user.id, lock=lock)
    if not programs:
        raise HTTPException(status_code=403, detail="Нет доступа к сопровождению")
    return programs


@router.post("/auth/telegram")
async def authenticate_telegram(
    payload: TelegramAuthPayload,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    settings: CoreSettings = request.app.state.settings
    if not settings.telegram_bot_token:
        raise HTTPException(status_code=503, detail="Вход через Telegram не настроен")
    address = (request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
               or (request.client.host if request.client else "unknown"))
    subject = hmac.new(settings.secret_key.encode("utf-8"), address.encode("utf-8"), hashlib.sha256).hexdigest()
    now = _utcnow()
    rate_statement = insert(RateLimit).values(scope="miniapp-auth", subject_hash=subject, window_start=now, attempts=1)
    rate_statement = rate_statement.on_conflict_do_update(
        index_elements=[RateLimit.scope, RateLimit.subject_hash],
        set_={"attempts": case((RateLimit.window_start <= now - timedelta(minutes=1), 1), else_=RateLimit.attempts + 1),
              "window_start": case((RateLimit.window_start <= now - timedelta(minutes=1), now), else_=RateLimit.window_start)},
    ).returning(RateLimit.attempts)
    attempts = (await session.execute(rate_statement)).scalar_one()
    await session.commit()
    if attempts > 20:
        raise HTTPException(status_code=429, detail="Слишком много попыток входа. Попробуйте позже")
    try:
        identity = verify_telegram_init_data(
            payload.init_data,
            settings.telegram_bot_token,
            max_age_seconds=settings.init_data_ttl_seconds,
        )
    except ValueError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error

    exchange_hash = token_hash(payload.init_data)
    now = _utcnow()
    user = await session.scalar(select(User).where(User.telegram_user_id == identity.user_id).with_for_update())
    if user is None:
        user = User(
            telegram_user_id=identity.user_id,
            username=identity.username,
            first_name=identity.first_name,
            last_name=identity.last_name,
            first_source=identity.start_param,
        )
        session.add(user)
        try:
            await session.flush()
        except IntegrityError as error:
            await session.rollback()
            raise HTTPException(status_code=409, detail="Повторите вход через Telegram") from error
    else:
        user.username = identity.username
        user.first_name = identity.first_name
        user.last_name = identity.last_name
        user.updated_at = now

    await session.execute(delete(InitDataExchange).where(InitDataExchange.expires_at <= now))
    prior_exchange = await session.get(InitDataExchange, exchange_hash)
    if prior_exchange is not None:
        raise HTTPException(status_code=409, detail="Эти данные запуска Telegram уже использованы")

    token = secrets.token_urlsafe(48)
    expires_at = now + timedelta(seconds=settings.session_ttl_seconds)
    session.add(InitDataExchange(data_hash=exchange_hash, user_id=user.id, expires_at=now + timedelta(seconds=settings.init_data_ttl_seconds)))
    session.add(UserSession(id=uuid.uuid4(), user_id=user.id, token_hash=token_hash(token), expires_at=expires_at))
    await session.commit()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )
    return {"client": _profile(user), "access": await _access_state(session, user.id)}


@router.get("/bootstrap")
async def miniapp_bootstrap(request: Request, response: Response, user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    settings: CoreSettings = request.app.state.settings
    is_admin = user.telegram_user_id is not None and user.telegram_user_id in settings.admin_telegram_ids
    if is_admin:
        # Only a client session obtained through verified Telegram initData reaches here.
        await session.execute(insert(AdminUser).values(
            username=f"telegram:{user.telegram_user_id}", password_hash="!", role="owner",
            telegram_user_id=user.telegram_user_id, is_active=True,
        ).on_conflict_do_nothing(index_elements=[AdminUser.telegram_user_id]))
        admin = await session.scalar(select(AdminUser).where(AdminUser.telegram_user_id == user.telegram_user_id))
        if admin is None or not admin.is_active:
            raise HTTPException(status_code=403, detail="Административный доступ отключён")
        token = request.cookies.get("anar_core_admin_session", "")
        existing = await session.scalar(select(AdminSession).where(
            AdminSession.admin_id == admin.id, AdminSession.token_hash == token_hash(token),
            AdminSession.expires_at > _utcnow(), AdminSession.revoked_at.is_(None),
        )) if token.startswith("tg.") else None
        if existing is None:
            token = "tg." + secrets.token_urlsafe(48)
            csrf = hmac.new(settings.secret_key.encode("utf-8"), f"admin-session:{token}".encode("utf-8"), hashlib.sha256).hexdigest()
            session.add(AdminSession(id=uuid.uuid4(), admin_id=admin.id, token_hash=token_hash(token),
                                     csrf_token_hash=_admin_csrf_hash(csrf),
                                     expires_at=_utcnow() + timedelta(seconds=settings.admin_session_ttl_seconds)))
            await session.commit()
            response.set_cookie("anar_core_admin_session", token, max_age=settings.admin_session_ttl_seconds,
                                httponly=True, secure=settings.session_cookie_secure, samesite="strict", path="/")
        else:
            await session.commit()
    contacts_setting = await session.get(AppSetting, "clinic.contacts")
    return {
        "client": _profile(user),
        "is_admin": is_admin,
        "access": await _access_state(session, user.id),
        "contacts": contacts_setting.setting_value if contacts_setting else {},
    }


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> Response:
    settings: CoreSettings = request.app.state.settings
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        await session.execute(
            UserSession.__table__.update()
            .where(UserSession.token_hash == token_hash(token), UserSession.user_id == user.id)
            .values(revoked_at=_utcnow())
        )
        await session.commit()
    response.delete_cookie(settings.session_cookie_name, path="/", httponly=True, samesite="lax")
    return response


class AdminLoginPayload(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=256)


def _admin_csrf_hash(token: str) -> str:
    return token_hash(f"admin-csrf:{token}")


@admin_router.post("/login")
async def login_admin(
    payload: AdminLoginPayload,
    response: Response,
    request: Request,
    session: AsyncSession = Depends(get_session),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> dict[str, object]:
    raise HTTPException(status_code=403, detail="Войдите через Telegram Mini App")


@admin_router.get("/csrf")
async def admin_csrf(response: Response, request: Request) -> dict[str, str]:
    nonce = secrets.token_urlsafe(32)
    settings: CoreSettings = request.app.state.settings
    csrf = hmac.new(settings.secret_key.encode("utf-8"), f"admin-login:{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()
    response.set_cookie("anar_admin_login_nonce", nonce, max_age=600, httponly=True,
                        secure=settings.session_cookie_secure, samesite="strict", path="/")
    return {"csrf_token": csrf}


@admin_router.get("/me")
async def admin_me(request: Request, admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    token = request.cookies.get("anar_core_admin_session", "")
    csrf = hmac.new(request.app.state.settings.secret_key.encode("utf-8"), f"admin-session:{token}".encode("utf-8"), hashlib.sha256).hexdigest()
    timezone_setting = await session.get(AppSetting, "clinic.timezone")
    clinic_timezone = str(timezone_setting.setting_value.get("name")) if timezone_setting else request.app.state.settings.clinic_timezone
    return {"admin": {"id": admin.id, "username": admin.username, "role": admin.role}, "username": admin.username,
            "csrf_token": csrf, "timezone": clinic_timezone}


async def require_admin_csrf(
    request: Request,
    session: AsyncSession = Depends(get_session),
    admin: AdminUser = Depends(current_admin),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> AdminUser:
    token = request.cookies.get("anar_core_admin_session")
    if not token or not csrf_header:
        raise HTTPException(status_code=403, detail="Проверка запроса не пройдена")
    admin_session = await session.scalar(
        select(AdminSession).where(
            AdminSession.admin_id == admin.id,
            AdminSession.token_hash == token_hash(token),
            AdminSession.expires_at > _utcnow(),
            AdminSession.revoked_at.is_(None),
        )
    )
    if admin_session is None or not hmac.compare_digest(admin_session.csrf_token_hash, _admin_csrf_hash(csrf_header)):
        raise HTTPException(status_code=403, detail="Проверка запроса не пройдена")
    return admin


@admin_router.post("/logout", status_code=204)
async def logout_admin(request: Request, response: Response, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> Response:
    token = request.cookies.get("anar_core_admin_session")
    if token:
        await session.execute(
            AdminSession.__table__.update()
            .where(AdminSession.token_hash == token_hash(token), AdminSession.admin_id == admin.id)
            .values(revoked_at=_utcnow())
        )
        await session.commit()
    response.delete_cookie("anar_core_admin_session", path="/", httponly=True, samesite="strict")
    return response
