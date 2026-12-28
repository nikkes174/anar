from __future__ import annotations

import asyncio
import logging
import os
import re
import uuid
import asyncpg
from decimal import Decimal
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError, TelegramRetryAfter, TelegramServerError
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from miniapp.accompaniment_access import paid_programs
from miniapp.booking_followup import available_consultation, prepare_booking_followup
from miniapp.config import CoreSettings
from miniapp.clinic_time import CLINIC_TIMEZONE, clinic_tz
from miniapp.db import create_engine, create_session_factory
from miniapp.models import (
    AppSetting,
    BackgroundJob,
    BookingFollowup,
    BookingReservation,
    Consultation,
    NotificationDelivery,
    Order,
    Program,
    ProgramPeriod,
    ProgramRenewalRequest,
    Service,
    ServiceVersion,
    TaskInstance,
    User,
)
from miniapp.notification_links import admin_card_button, client_webapp_markup
from miniapp.programs import (activate, cancel_scheduled_jobs, clinic_zone, complete, confirmed_period, latest_period,
                              renewal_period, reschedule, schedule_ending_reminders)
from miniapp.service_attachments import attachment_path
from miniapp.service_delivery import eligible_attachment

logger = logging.getLogger("anar.worker")
LEASE_SECONDS = 120


async def _notification_text(session: AsyncSession, key: str, default: str, values: dict[str, str] | None = None) -> str:
    setting = await session.get(AppSetting, "notification.templates")
    templates = setting.setting_value if setting and isinstance(setting.setting_value, dict) else {}
    configured = templates.get(key) if isinstance(templates, dict) else None
    message = configured.strip() if isinstance(configured, str) and configured.strip() else default
    for name, value in (values or {}).items():
        message = message.replace("{" + name + "}", value)
    return message[:3500]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def claim_job(factory: async_sessionmaker[AsyncSession], *, lease_seconds: int = LEASE_SECONDS) -> dict[str, Any] | None:
    """Claim one due job and persist a lease before any network operation."""
    now = _utcnow()
    token = uuid.uuid4()
    async with factory() as session:
        async with session.begin():
            job = await session.scalar(
                select(BackgroundJob)
                .where(
                    or_(
                        and_(BackgroundJob.status.in_(("pending", "retry")), or_(BackgroundJob.next_attempt_at.is_(None), BackgroundJob.next_attempt_at <= now), BackgroundJob.run_at <= now),
                        and_(BackgroundJob.status == "running", BackgroundJob.locked_until <= now),
                    )
                )
                .order_by(BackgroundJob.run_at, BackgroundJob.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if job is None:
                return None
            if job.attempts >= job.max_attempts:
                job.status = "failed"
                job.lock_token = None
                job.locked_until = None
                job.last_error = "Лимит повторных попыток исчерпан"
                return None
            job.status = "running"
            job.attempts += 1
            job.lock_token = token
            job.locked_until = now + timedelta(seconds=lease_seconds)
            job.updated_at = now
            return {"id": job.id, "lock_token": token, "job_type": job.job_type, "payload": dict(job.payload or {}), "attempts": job.attempts}


async def finish_job(factory: async_sessionmaker[AsyncSession], job_id: uuid.UUID, token: uuid.UUID, *, error: str | None = None) -> bool:
    now = _utcnow()
    async with factory() as session:
        async with session.begin():
            job = await session.scalar(
                select(BackgroundJob).where(BackgroundJob.id == job_id, BackgroundJob.status == "running", BackgroundJob.lock_token == token).with_for_update()
            )
            if job is None:
                return False
            job.lock_token = None
            job.locked_until = None
            job.updated_at = now
            if error is None:
                job.status = "done"
                job.completed_at = now
                job.last_error = None
            else:
                job.last_error = error[:400]
                if job.attempts >= job.max_attempts:
                    job.status = "failed"
                else:
                    delay = min(3600, 2 ** min(job.attempts, 10) * 5)
                    job.status = "retry"
                    job.next_attempt_at = now + timedelta(seconds=delay)
            return True


async def _send_notification(factory: async_sessionmaker[AsyncSession], bot: Bot, job: dict[str, Any],
                             markup: InlineKeyboardMarkup | None = None) -> None:
    payload = job["payload"]
    user_id = payload.get("user_id")
    text = payload.get("text")
    if not isinstance(user_id, int) or not isinstance(text, str) or not text or len(text) > 3500:
        raise ValueError("Некорректное задание уведомления")
    async with factory() as session:
        user = await session.scalar(select(User).where(User.id == user_id))
        if user is None or user.telegram_user_id is None or not user.notifications_enabled:
            return
        delivery = await session.scalar(select(NotificationDelivery).where(
            NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram",
            NotificationDelivery.admin_telegram_id.is_(None),
        ).with_for_update())
        if delivery and delivery.status in {"sent", "unknown"}:
            return
        if delivery is None:
            delivery = NotificationDelivery(id=uuid.uuid4(), job_id=job["id"], client_id=user.id, channel="telegram", status="pending")
            session.add(delivery)
        elif delivery.status == "pending":
            # A previous process may have sent the message and died before persisting the response.
            # Mark the outcome unknown instead of risking a duplicate delivery.
            delivery.status = "unknown"
            delivery.safe_error = "Доставка прервана после начала отправки; повтор не выполнен"
            await session.commit()

            return
        elif delivery.status == "failed" and delivery.safe_error and delivery.safe_error.startswith("retryable:"):
            delivery.status = "pending"
        elif delivery.status == "failed":
            return
        telegram_id = user.telegram_user_id
        await session.commit()
    try:
        options = {"reply_markup": markup} if markup else {}
        message = await bot.send_message(telegram_id, text, disable_web_page_preview=True, **options)
    except TelegramRetryAfter as error:
        async with factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(
                NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram",
                NotificationDelivery.admin_telegram_id.is_(None),
            ))
            if delivery:
                delivery.status = "failed"
                delivery.safe_error = f"retryable:{type(error).__name__}"[:100]
                await session.commit()
        raise RuntimeError("Ошибка отправки Telegram уведомления") from error
    except (TelegramForbiddenError, TelegramBadRequest) as error:
        async with factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(
                NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram",
                NotificationDelivery.admin_telegram_id.is_(None),
            ))
            if delivery:
                delivery.status = "failed"
                delivery.safe_error = f"final:{type(error).__name__}"[:100]
                await session.commit()
        logger.warning("Telegram отклонил уведомление", extra={"job_id": str(job["id"]), "error_type": type(error).__name__})
        return
    except (TelegramNetworkError, TelegramServerError) as error:
        async with factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(
                NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram",
                NotificationDelivery.admin_telegram_id.is_(None),
            ))
            if delivery:
                delivery.status = "unknown"
                delivery.safe_error = f"unknown:{type(error).__name__}"[:100]
                await session.commit()
        logger.warning("Результат Telegram доставки неизвестен; повтора не будет", extra={"job_id": str(job["id"]), "error_type": type(error).__name__})
        return
    except Exception as error:
        async with factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(
                NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram",
                NotificationDelivery.admin_telegram_id.is_(None),
            ))
            if delivery:
                delivery.status = "unknown"
                delivery.safe_error = f"unknown:{type(error).__name__}"[:100]
                await session.commit()
        logger.warning("Неопределённый результат Telegram доставки; повтора не будет", extra={"job_id": str(job["id"]), "error_type": type(error).__name__})
        return
    async with factory() as session:
        delivery = await session.scalar(select(NotificationDelivery).where(
            NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram",
            NotificationDelivery.admin_telegram_id.is_(None),
        ))
        if delivery:
            delivery.status = "sent"
            delivery.provider_message_id = str(message.message_id)
            delivery.sent_at = _utcnow()
            await session.commit()


async def _send_service_attachment(factory: async_sessionmaker[AsyncSession], bot: Bot, settings: CoreSettings,
                                   job: dict[str, Any]) -> None:
    async with factory() as session:
        eligible = await eligible_attachment(session, uuid.UUID(job["payload"]["order_id"]), _utcnow(), clinic_tz())
        if not eligible:
            return
        attachment, title, user = eligible
        path = attachment_path(settings.private_materials_dir, attachment.storage_key)
        if not path.is_file():
            raise RuntimeError("Файл услуги недоступен")
        delivery = await session.scalar(select(NotificationDelivery).where(
            NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram",
            NotificationDelivery.admin_telegram_id.is_(None)).with_for_update())
        if delivery and delivery.status == "pending":
            delivery.status, delivery.safe_error = "unknown", "Результат предыдущей отправки неизвестен"
            await session.commit()
            return
        if delivery and not (delivery.status == "failed" and (delivery.safe_error or "").startswith("retryable:")):
            return
        if delivery:
            delivery.status, delivery.safe_error = "pending", None
        else:
            delivery = NotificationDelivery(id=uuid.uuid4(), job_id=job["id"], client_id=user.id,
                                            channel="telegram", status="pending")
            session.add(delivery)
        telegram_id, filename = user.telegram_user_id, attachment.filename
        await session.commit()
    try:
        message = await bot.send_document(telegram_id, FSInputFile(path, filename=filename),
                                          caption=f"Ваши материалы по услуге „{title}“")
    except TelegramRetryAfter as error:
        status, safe_error = "failed", f"retryable:{type(error).__name__}"
    except (TelegramForbiddenError, TelegramBadRequest) as error:
        status, safe_error = "failed", f"final:{type(error).__name__}"
    except Exception as error:
        # A transport failure may occur after Telegram accepted the file.
        status, safe_error = "unknown", f"unknown:{type(error).__name__}"
    else:
        async with factory() as session:
            delivery = await session.get(NotificationDelivery, delivery.id)
            delivery.status, delivery.provider_message_id = "sent", str(message.message_id)
            delivery.sent_at = _utcnow()
            await session.commit()
        return
    async with factory() as session:
        delivery = await session.get(NotificationDelivery, delivery.id)
        delivery.status, delivery.safe_error = status, safe_error
        await session.commit()
    if safe_error.startswith("retryable:"):
        raise RuntimeError("Временная ошибка выдачи файла")


async def _reservation_expire(factory: async_sessionmaker[AsyncSession], job: dict[str, Any]) -> None:
    raw_id = job["payload"].get("reservation_id")
    reservation_id = uuid.UUID(raw_id)
    async with factory() as session:
        reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == reservation_id).with_for_update())
        if reservation is None or reservation.status != "reserved" or reservation.expires_at is None or reservation.expires_at > _utcnow():
            return
        reservation.status = "released"
        reservation.expires_at = None
        await session.commit()


async def restore_legacy_reminders(factory: async_sessionmaker[AsyncSession], program_id: uuid.UUID,
                                   clinic_timezone: str) -> bool:
    """Replace only unsent legacy ending jobs, under the same program lock as admin changes."""
    async with factory() as session:
        async with session.begin():
            program = await session.scalar(select(Program).where(Program.id == program_id).with_for_update())
            if (not program or program.status != "active" or program.schedule_revision != 0
                    or not await session.scalar(select(ProgramPeriod.id).where(
                        ProgramPeriod.program_id == program_id, ProgramPeriod.payment_source == "legacy").limit(1))):
                return False
            await session.execute(update(BackgroundJob).where(
                BackgroundJob.job_type == "program_ending_reminder",
                BackgroundJob.payload["program_id"].astext == str(program_id),
                BackgroundJob.status.in_(("pending", "retry")),
            ).values(status="canceled", updated_at=_utcnow()))
            await schedule_ending_reminders(session, program, await clinic_zone(session, clinic_timezone), legacy=True)
            return True


async def expire_due_programs(factory: async_sessionmaker[AsyncSession], clinic_timezone: str) -> int:
    """Advance scheduled programs at the clinic's day boundary, under row locks."""
    async with factory() as session:
        async with session.begin():
            zone = await clinic_zone(session, clinic_timezone)
            today = _utcnow().astimezone(zone).date()
            expired = (await session.scalars(select(Program).where(
                Program.status == "active", Program.ends_on < today
            ).with_for_update(skip_locked=True))).all()
            for program in expired:
                await complete(session, program, automatic=True)
            await session.flush()
            due = (await session.scalars(select(Program).where(
                Program.status == "awaiting_start", Program.starts_on.is_not(None), Program.starts_on <= today
            ).order_by(Program.starts_on, Program.created_at).with_for_update(skip_locked=True))).all()
            activated = 0
            for program in due:
                order = await session.get(Order, program.order_id)
                if not order or order.request_status in {"rejected", "canceled"}:
                    program.status, program.updated_at = "terminated", _utcnow()
                    program.schedule_revision += 1
                    await cancel_scheduled_jobs(session, program.id)
                    continue
                if program.ends_on and program.ends_on < today:
                    await complete(session, program, automatic=True)
                    activated += 1
                    continue
                try:
                    await activate(session, program, zone)
                except ValueError:
                    # Another program is active for this client; retry on the next pass.
                    continue
                activated += 1
                await session.flush()
            return len(expired) + activated


async def _send_admin_alert(factory: async_sessionmaker[AsyncSession], bot: Bot, job: dict[str, Any], admin_telegram_id: int, text: str, markup: InlineKeyboardMarkup | None = None) -> None:
    channel = "telegram"
    async with factory() as session:
        delivery = await session.scalar(select(NotificationDelivery).where(
            NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == channel,
            NotificationDelivery.admin_telegram_id == admin_telegram_id,
        ).with_for_update())
        if delivery and delivery.status in {"sent", "unknown"}:
            return
        if delivery and delivery.status == "pending":
            delivery.status = "unknown"
            delivery.safe_error = "Доставка прервана после начала отправки; повтор не выполнен"
            await session.commit()
            return
        if delivery and delivery.status == "failed" and not (delivery.safe_error or "").startswith("retryable:"):
            return
        if delivery is None:
            delivery = NotificationDelivery(
                id=uuid.uuid4(), job_id=job["id"], client_id=None, admin_telegram_id=admin_telegram_id,
                channel=channel, status="pending",
            )
            session.add(delivery)
        else:
            delivery.status = "pending"
        await session.commit()
    try:
        options = {"reply_markup": markup} if markup else {}
        try:
            message = await bot.send_message(admin_telegram_id, text, disable_web_page_preview=True, **options)
        except TelegramBadRequest:
            if markup is None:
                raise
            # Telegram explicitly rejected the request, so retrying without the
            # keyboard cannot duplicate a delivered message.
            fallback_text = text if "настройки приватности" in text else text + "\n\nКнопка диалога недоступна. Проверьте настройки приватности клиента."
            message = await bot.send_message(admin_telegram_id, fallback_text, disable_web_page_preview=True)
    except (TelegramRetryAfter, TelegramServerError) as error:
        async with factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(
                NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == channel,
                NotificationDelivery.admin_telegram_id == admin_telegram_id,
            ))
            if delivery:
                delivery.status = "failed"
                delivery.safe_error = f"retryable:{type(error).__name__}"[:100]
                await session.commit()
        raise RuntimeError("Временная ошибка Telegram при отправке админу") from error
    except (TelegramForbiddenError, TelegramBadRequest) as error:
        async with factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(
                NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == channel,
                NotificationDelivery.admin_telegram_id == admin_telegram_id,
            ))
            if delivery:
                delivery.status = "failed"
                delivery.safe_error = f"final:{type(error).__name__}"[:100]
                await session.commit()
        return
    except Exception as error:
        async with factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(
                NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == channel,
                NotificationDelivery.admin_telegram_id == admin_telegram_id,
            ))
            if delivery:
                delivery.status = "unknown"
                delivery.safe_error = f"unknown:{type(error).__name__}"[:100]
                await session.commit()
        return
    async with factory() as session:
        delivery = await session.scalar(select(NotificationDelivery).where(
            NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == channel,
            NotificationDelivery.admin_telegram_id == admin_telegram_id,
        ))
        if delivery:
            delivery.status = "sent"
            delivery.provider_message_id = str(message.message_id)
            delivery.sent_at = _utcnow()
            await session.commit()


def _client_chat_markup(user: User) -> InlineKeyboardMarkup | None:
    handle = (user.username or "").lstrip("@")
    url = f"https://t.me/{handle}" if re.fullmatch(r"[A-Za-z0-9_]{1,32}", handle) else (
        f"tg://user?id={user.telegram_user_id}" if user.telegram_user_id else None)
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Открыть диалог", url=url)]]) if url else None


async def _prior_ending_deliveries(session: AsyncSession, program_id: uuid.UUID, job_id: uuid.UUID,
                                   day: date, zone: ZoneInfo, *, days_before: int, ending_on: date) -> tuple[bool, set[int]]:
    """Avoid repeating delivered or uncertain messages after rescheduling."""
    start = datetime.combine(day, datetime.min.time(), tzinfo=zone).astimezone(timezone.utc)
    end = datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=zone).astimezone(timezone.utc)
    rows = (await session.execute(select(NotificationDelivery.client_id, NotificationDelivery.admin_telegram_id,
                                        BackgroundJob.payload, BackgroundJob.run_at)
        .join(BackgroundJob, BackgroundJob.id == NotificationDelivery.job_id).where(
            BackgroundJob.id != job_id, BackgroundJob.payload["program_id"].astext == str(program_id),
            or_(BackgroundJob.job_type == "program_ending_reminder",
                (BackgroundJob.job_type.in_(("program_event_client", "program_event_admin"))) &
                (BackgroundJob.payload["event"].astext == "ending")),
            NotificationDelivery.channel == "telegram", NotificationDelivery.status.in_(("pending", "sent", "unknown")),
        ))).all()
    # Legacy jobs may have been scheduled in another timezone. Match the stage and
    # allow a one-day shift only for jobs without an explicit ending date.
    matches = [(client, admin) for client, admin, payload, run_at in rows
               if str(payload.get("days_before")) == str(days_before) and
               (payload.get("ending_on") == ending_on.isoformat() if payload.get("ending_on") else
                start - timedelta(days=1) <= run_at < end + timedelta(days=1))]
    return any(client is not None for client, _ in matches), {admin for _, admin in matches if admin is not None}


async def _prior_completion_deliveries(session: AsyncSession, period_id: uuid.UUID, job_id: uuid.UUID,
                                       event: str = "completed", since: datetime | None = None) -> tuple[bool, set[int]]:
    query = (select(NotificationDelivery.client_id, NotificationDelivery.admin_telegram_id)
        .join(BackgroundJob, BackgroundJob.id == NotificationDelivery.job_id).where(
            BackgroundJob.id != job_id, BackgroundJob.payload["period_id"].astext == str(period_id),
            BackgroundJob.payload["event"].astext == event,
            NotificationDelivery.channel == "telegram", NotificationDelivery.status.in_(("pending", "sent", "unknown")),
        ))
    if since:
        query = query.where(NotificationDelivery.created_at >= since)
    rows = (await session.execute(query)).all()
    return any(client is not None for client, _ in rows), {admin for _, admin in rows if admin is not None}


async def upgrade_program_notifications(factory: async_sessionmaker[AsyncSession], job: dict[str, Any],
                                        clinic_timezone: str) -> None:
    async with factory() as session:
        async with session.begin():
            stored = await session.scalar(select(BackgroundJob).where(BackgroundJob.id == job["id"]).with_for_update())
            if not stored or (stored.payload or {}).get("applied"):
                return
            program = await session.scalar(select(Program).where(Program.id == uuid.UUID(job["payload"]["program_id"])).with_for_update())
            if program and program.status == "active":
                program.schedule_revision += 1
                await reschedule(session, program, await clinic_zone(session, clinic_timezone))
            stored.payload = {**stored.payload, "applied": True}


async def _program_event(factory: async_sessionmaker[AsyncSession], bot: Bot, settings: CoreSettings,
                         job: dict[str, Any]) -> None:
    payload = job["payload"]
    client_markup = None
    skip_client, skip_admins = False, set()
    async with factory() as session:
        program = await session.get(Program, uuid.UUID(payload["program_id"]))
        if not program:
            return
        user = await session.get(User, program.client_id)
        if not user:
            return
        if job["job_type"] == "admin_program_renewal_request":
            request = await session.get(ProgramRenewalRequest, uuid.UUID(payload["request_id"]))
            if not request or request.client_id != user.id:
                return
            text = "Клиент запросил продление персонального сопровождения."
        else:
            event = payload.get("event")
            if event not in {"started", "ending", "completed", "extended"}:
                raise ValueError("Неизвестное событие сопровождения")
            if event == "ending" and (program.status != "active" or payload.get("revision") != program.schedule_revision):
                return
            period = await session.get(ProgramPeriod, uuid.UUID(payload["period_id"])) if payload.get("period_id") else await latest_period(session, program.id)
            if not period or period.program_id != program.id:
                return
            if event == "extended":
                # Older jobs were queued on creation, including for unpaid periods.
                if not payload.get("payment_confirmed") or not confirmed_period(period) or program.status not in {"active", "paused"}:
                    return
                skip_client, skip_admins = await _prior_completion_deliveries(
                    session, period.id, job["id"], "extended", period.payment_paid_at)
            end = period.ends_on
            if event == "ending" or payload.get("scheduled_completion"):
                zone = await clinic_zone(session, settings.clinic_timezone)
                current = await renewal_period(session, program, _utcnow().astimezone(zone).date())
                if not current or current.id != period.id:
                    return
                end = current.ends_on
            if payload.get("scheduled_completion"):
                zone = await clinic_zone(session, settings.clinic_timezone)
                if (program.status != "active" or payload.get("revision") != program.schedule_revision
                        or _utcnow().astimezone(zone).date() <= end):
                    return
            if event == "completed":
                end = date.fromisoformat(payload["actual_ends_on"]) if payload.get("actual_ends_on") else (program.ends_on or end)
                skip_client, skip_admins = await _prior_completion_deliveries(session, period.id, job["id"])
            days = payload.get("days_before")
            if event == "ending" and (not end or days not in (2, 1)):
                return
            if event == "ending":
                zone = await clinic_zone(session, settings.clinic_timezone)
                if (end - _utcnow().astimezone(zone).date()).days != days:
                    return
                skip_client, skip_admins = await _prior_ending_deliveries(
                    session, program.id, job["id"], end - timedelta(days=days), zone,
                    days_before=days, ending_on=end)
            if job["job_type"] == "program_event_client":
                messages = {
                    "started": "Ваше персональное сопровождение началось.",
                    "ending": ("До окончания вашего персонального сопровождения осталось 2 дня.\n\n"
                               "Если вы хотите продолжить совместную работу, вы можете продлить сопровождение." if days == 2 else
                               "Ваше персональное сопровождение заканчивается завтра.\n\n"
                               "Чтобы продолжить работу без перерыва, вы можете заранее продлить сопровождение."),
                    "completed": ("Ваш период персонального сопровождения завершён.\n\n"
                                  "Спасибо за доверие и совместную работу!\nЕсли хотите продолжить, вы можете оформить продление."),
                    "extended": f"Персональное сопровождение продлено до {end:%d.%m.%Y}.",
                }
                text = messages[event]
                if event in {"ending", "completed"}:
                    client_markup = client_webapp_markup(settings.miniapp_url, "Продлить сопровождение", renew=str(program.id))
            else:
                text = {
                    "started": "Персональное сопровождение началось.",
                    "ending": "Сопровождение заканчивается через 2 дня." if days == 2 else "Сопровождение заканчивается завтра.",
                    "completed": "Персональное сопровождение завершено.",
                    "extended": "Персональное сопровождение продлено.",
                }[event]
            if job["job_type"] == "program_event_client":
                client_job = {**job, "payload": {"user_id": user.id, "text": text}}
            else:
                client_job = None
        name = " ".join(part.strip() for part in (user.first_name or "", user.last_name or "") if part.strip()) or "Клиент"
        if job["job_type"] != "program_event_client":
            text = f"{text}\nКлиент: {name}"
            if job["job_type"] != "admin_program_renewal_request":
                text += f"\nДата окончания: {end:%d.%m.%Y}\nСтатус оплаты: {'Оплачено' if period.payment_status == 'paid' else 'Не оплачено'}"
            markup = _client_chat_markup(user)
            if job["job_type"] == "program_event_admin" and event in {"ending", "completed"}:
                card = admin_card_button(settings.miniapp_url, user.id)
                if card:
                    markup = InlineKeyboardMarkup(inline_keyboard=[*(markup.inline_keyboard if markup else []), [card]])
    if job["job_type"] == "program_event_client":
        if not skip_client:
            await _send_notification(factory, bot, client_job, markup=client_markup)
        return
    retry = False
    for admin_id in settings.admin_telegram_ids:
        if admin_id in skip_admins:
            continue
        try:
            await _send_admin_alert(factory, bot, job, admin_id, text, markup)
        except RuntimeError:
            retry = True
    if retry:
        raise RuntimeError("Временная ошибка уведомления администратора")


async def execute_job(factory: async_sessionmaker[AsyncSession], bot: Bot, settings: CoreSettings, job: dict[str, Any]) -> None:
    job_type = job["job_type"]
    if job_type == "service_attachment":
        await _send_service_attachment(factory, bot, settings, job)
        return
    if job_type == "consultation_abandonment":
        async with factory() as session:
            async with session.begin():
                send = await prepare_booking_followup(session, job, _utcnow(), settings.admin_telegram_ids)
                followup = await session.get(BookingFollowup, job["payload"]["user_id"]) if send else None
                service_id = followup.service_id if followup else None
                link_params = {"screen": "consultation"}
                if await available_consultation(session, service_id):
                    link_params["service_id"] = str(service_id)
        if send:
            message = ("Вы хотели записаться на консультацию, но не завершили запись.\n\n"
                       "Если у вас остались вопросы или вы ещё не определились со временем, вы можете вернуться к записи и выбрать удобную дату.\n\n"
                       "Буду рад помочь вам!")
            await _send_notification(factory, bot, {**job, "payload": {"user_id": job["payload"]["user_id"], "text": message}},
                markup=client_webapp_markup(settings.miniapp_url, "Записаться на консультацию", **link_params))
        return
    if job_type == "program_notification_upgrade":
        await upgrade_program_notifications(factory, job, settings.clinic_timezone)
        return
    if job_type == "program_ending_reminder":
        # Legacy jobs are replaced by the notification upgrade.
        return
    if job_type == "program_legacy_reminders":
        await restore_legacy_reminders(factory, uuid.UUID(job["payload"]["program_id"]), settings.clinic_timezone)
        return
    if job_type in {"program_event_client", "program_event_admin", "admin_program_renewal_request"}:
        await _program_event(factory, bot, settings, job)
        return
    if job_type in {"payment_reconcile", "refund_reconcile", "payment_confirmation", "admin_payment_review", "admin_refund_review", "admin_late_payment"}:
        # Legacy jobs must never contact the retired payment provider.
        return
    if job_type == "reservation_expire":
        await _reservation_expire(factory, job)
        return
    if job_type in {"admin_service_request", "admin_consultation_booked"}:
        if not settings.admin_telegram_ids:
            logger.warning("Нет Telegram ID администратора для уведомления о записи")
            return
        order_id = uuid.UUID(job["payload"]["order_id"])
        async with factory() as session:
            order = await session.scalar(select(Order).where(Order.id == order_id))
            consultation = await session.scalar(select(Consultation).where(Consultation.order_id == order_id))
            reservation = await session.scalar(
                select(BookingReservation).where(BookingReservation.id == consultation.reservation_id)
            ) if consultation and consultation.reservation_id else None
            user = await session.scalar(select(User).where(User.id == order.client_id)) if order and order.client_id else None
            service_version = await session.scalar(select(ServiceVersion).where(
                ServiceVersion.service_id == order.service_id,
                ServiceVersion.version == order.service_version,
            )) if order else None
            if not order or not user or not user.telegram_user_id or not service_version:
                return
            service = await session.get(Service, order.service_id)
            if not service or order.request_status in {"canceled", "rejected"}:
                return
            profile_name = " ".join(part for part in (user.first_name.strip(), user.last_name.strip()) if part) or "не указано"
            client_name = (consultation.patient_name or profile_name) if consultation and service.service_type == "consultation" else profile_name
            handle = (user.username or "").lstrip("@")
            handle = handle if re.fullmatch(r"[A-Za-z0-9_]{1,32}", handle) else ""
            username = f"@{handle}" if handle else "не указан"
            chat_url = f"https://t.me/{handle}" if handle else f"tg://user?id={user.telegram_user_id}"
            markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Открыть диалог", url=chat_url)]])
            amount = Decimal(order.amount_cents) / Decimal(100)
            formatted_amount = (f"{amount:,.0f}" if amount == amount.to_integral() else f"{amount:,.2f}").replace(",", " ").replace(".", ",")
            price_line = f"Стоимость: {formatted_amount} ₽" if order.price_set else ""
            details = f"Клиент: {client_name}\nTelegram: {username}\n\nУслуга: {service_version.title}\n"
            if service.service_type == "consultation":
                if not consultation or consultation.status != "scheduled" or not reservation or reservation.status != "booked":
                    return
                zone = clinic_tz()
                start, end = reservation.starts_at.astimezone(zone), reservation.ends_at.astimezone(zone)
                text = (f"📅 Новая запись на консультацию\n\n{details}Дата: {start:%d.%m.%Y}\n"
                        f"Время: {start:%H:%M}–{end:%H:%M}\nМосковское время" + (f"\n{price_line}" if price_line else ""))
            else:
                text = (f"📋 Новая заявка на персональное сопровождение\n\n{details}" + price_line).rstrip()
            if not handle:
                text += "\n\nЕсли диалог не открывается, проверьте настройки приватности клиента."
        retry_required = False
        for admin_id in settings.admin_telegram_ids:
            try:
                await _send_admin_alert(factory, bot, job, admin_id, text, markup)
            except RuntimeError:
                retry_required = True
        if retry_required:
            raise RuntimeError("Временная ошибка Telegram при уведомлении администраторов")
        return
    if job_type in {"admin_consultation_change_request", "website_new_booking"}:
        if not settings.admin_telegram_ids:
            logger.warning("Нет Telegram ID администратора для срочного уведомления", extra={"job_type": job_type})
            return
        if job_type == "admin_consultation_change_request":
            text = "Клиент отправил запрос на перенос или отмену консультации. Проверьте запросы в административной панели."
        else:
            text = "Поступила заявка на запись. Откройте административную панель для деталей."
        for admin_id in settings.admin_telegram_ids:
            await _send_admin_alert(factory, bot, job, admin_id, text)
        return
    if job_type in {"consultation_reminder", "program_weekly_reminder", "program_ending_reminder", "task_reminder", "notification"}:
        if job_type == "consultation_reminder":
            async with factory() as session:
                consultation_id = uuid.UUID(job["payload"]["consultation_id"])
                consultation = await session.scalar(select(Consultation).where(Consultation.id == consultation_id))
                reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == consultation.reservation_id)) if consultation and consultation.reservation_id else None
                order = await session.scalar(select(Order).where(Order.id == consultation.order_id)) if consultation and consultation.order_id else None
                if not consultation or consultation.status != "scheduled" or not reservation or reservation.status != "booked" or reservation.starts_at <= _utcnow() or not order or not order.client_id:
                    return
                user = await session.scalar(select(User).where(User.id == order.client_id))
                if not user or not user.notifications_enabled or not user.telegram_user_id:
                    return
                local_start = reservation.starts_at.astimezone(clinic_tz())
                text = await _notification_text(session, "consultation_reminder",
                    "Напоминание: консультация состоится {date} в {time} ({timezone}). Это сообщение не является каналом экстренной медицинской помощи.",
                    {"date": local_start.strftime("%d.%m.%Y"), "time": local_start.strftime("%H:%M"), "timezone": "Московское время"})
                job["payload"] = {"user_id": user.id, "text": text}
        elif job_type == "task_reminder":
            async with factory() as session:
                task = await session.scalar(select(TaskInstance).where(TaskInstance.id == uuid.UUID(job["payload"]["task_id"])))
                program = await session.scalar(select(Program).where(Program.id == task.program_id)) if task else None
                user = await session.scalar(select(User).where(User.id == program.client_id)) if program and program.client_id else None
                today = _utcnow().astimezone(await clinic_zone(session, settings.clinic_timezone)).date()
                paid = await paid_programs(session, program.client_id, program_id=program.id,
                                           clinic_timezone=settings.clinic_timezone) if program else []
                if (not task or task.status != "pending" or not program or program.status != "active"
                        or program.ends_on is not None and program.ends_on < today or not paid
                        or job["payload"].get("revision", program.schedule_revision) != program.schedule_revision
                        or task.due_at > _utcnow() + timedelta(days=1)
                        or not user or not user.notifications_enabled or not user.telegram_user_id):
                    return
                text = await _notification_text(session, "task_reminder",
                    "Напоминание: в Mini App есть организационная задача с наступающим сроком. Не отправляйте медицинские сведения в свободном тексте.")
                job["payload"] = {"user_id": user.id, "text": text}
            await _send_notification(factory, bot, job)
            return
        elif job_type in {"program_weekly_reminder", "program_ending_reminder"}:
            async with factory() as session:
                program = await session.scalar(select(Program).where(Program.id == uuid.UUID(job["payload"]["program_id"])))
                today = _utcnow().astimezone(await clinic_zone(session, settings.clinic_timezone)).date()
                if (not program or program.status != "active" or not program.client_id
                        or job["payload"].get("revision", program.schedule_revision) != program.schedule_revision
                        or program.ends_on is not None and program.ends_on < today):
                    return
                if not await paid_programs(session, program.client_id, program_id=program.id,
                                           clinic_timezone=settings.clinic_timezone):
                    return
                user = await session.scalar(select(User).where(User.id == program.client_id))
                if not user or not user.notifications_enabled or not user.telegram_user_id:
                    return
                if job_type == "program_weekly_reminder":
                    text = await _notification_text(session, "weekly_checkin",
                        "Напоминание: в Mini App доступен еженедельный организационный чек-ин. Не указывайте медицинские сведения в свободном тексте.")
                else:
                    text = await _notification_text(session, "program_ending",
                        "Срок персонального сопровождения скоро завершится. Условия продления доступны в Mini App; автоматического списания нет.")
                job["payload"] = {"user_id": user.id, "text": text}
            await _send_notification(factory, bot, job)
            return
        await _send_notification(factory, bot, job)
        return
    logger.warning("Неизвестный тип фонового задания %s", job_type)
    raise ValueError("Неизвестный тип фонового задания")


async def run_worker(settings: CoreSettings | None = None) -> None:
    configured = settings or CoreSettings.load()
    configured.validate_for_runtime()
    if not configured.database_url or not configured.telegram_bot_token:
        raise RuntimeError("Для worker необходимы MINIAPP_DATABASE_URL и TELEGRAM_BOT_TOKEN")
    engine = create_engine(configured)
    factory = create_session_factory(engine)
    assert factory is not None and engine is not None
    bot = Bot(configured.telegram_bot_token)
    poll_seconds = float(os.getenv("WORKER_POLL_SECONDS", "1.0"))
    last_program_expiry_check = datetime.min.replace(tzinfo=timezone.utc)
    retry_delay = 1
    try:
        while True:
            try:
                if _utcnow() - last_program_expiry_check >= timedelta(seconds=60):
                    await expire_due_programs(factory, configured.clinic_timezone)
                    last_program_expiry_check = _utcnow()
                job = await claim_job(factory)
                retry_delay = 1
                if job is None:
                    await asyncio.sleep(poll_seconds)
                    continue
                try:
                    await execute_job(factory, bot, configured, job)
                except Exception as error:
                    logger.exception("Фоновое задание завершилось ошибкой", extra={"job_id": str(job["id"]), "job_type": job["job_type"]})
                    await finish_job(factory, job["id"], job["lock_token"], error=type(error).__name__)
                else:
                    await finish_job(factory, job["id"], job["lock_token"])
            except (DBAPIError, asyncpg.PostgresError, OSError):
                logger.warning("PostgreSQL недоступен; повторное подключение через %s с", retry_delay)
                await asyncio.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 30)
    finally:
        await bot.session.close()
        await engine.dispose()


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
