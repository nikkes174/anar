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
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError, TelegramRetryAfter, TelegramServerError
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.models import (
    AccessGrant,
    AppSetting,
    BackgroundJob,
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
from miniapp.programs import activate, cancel_scheduled_jobs, clinic_zone, complete, latest_period, schedule_ending_reminders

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


async def _send_notification(factory: async_sessionmaker[AsyncSession], bot: Bot, job: dict[str, Any]) -> None:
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
        message = await bot.send_message(telegram_id, text, disable_web_page_preview=True)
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


async def _program_event(factory: async_sessionmaker[AsyncSession], bot: Bot, settings: CoreSettings,
                         job: dict[str, Any]) -> None:
    payload = job["payload"]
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
            end = program.ends_on if event == "ending" else period.ends_on
            if event == "completed":
                end = date.fromisoformat(payload["actual_ends_on"]) if payload.get("actual_ends_on") else (program.ends_on or end)
            days = payload.get("days_before")
            if event == "ending" and (not end or days not in (7, 3, 1)):
                return
            if event == "ending":
                zone = await clinic_zone(session, settings.clinic_timezone)
                if (end - _utcnow().astimezone(zone).date()).days != days:
                    return
            if job["job_type"] == "program_event_client":
                messages = {
                    "started": "Ваше персональное сопровождение началось.",
                    "ending": f"Ваше персональное сопровождение заканчивается {end:%d.%m.%Y}. Если хотите продолжить ведение, свяжитесь со специалистом.",
                    "completed": f"Ваше персональное сопровождение завершено {end:%d.%m.%Y}.",
                    "extended": f"Персональное сопровождение продлено до {end:%d.%m.%Y}.",
                }
                text = messages[event]
            else:
                text = {
                    "started": "Персональное сопровождение началось.",
                    "ending": f"Сопровождение заканчивается через {days} дн.",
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
                text += f"\nДата окончания: {end:%d.%m.%Y}\nОплата: {'оплачено' if period.payment_status == 'paid' else 'не оплачено'}"
            markup = _client_chat_markup(user)
    if job["job_type"] == "program_event_client":
        await _send_notification(factory, bot, client_job)
        return
    retry = False
    for admin_id in settings.admin_telegram_ids:
        try:
            await _send_admin_alert(factory, bot, job, admin_id, text, markup)
        except RuntimeError:
            retry = True
    if retry:
        raise RuntimeError("Временная ошибка уведомления администратора")


async def execute_job(factory: async_sessionmaker[AsyncSession], bot: Bot, settings: CoreSettings, job: dict[str, Any]) -> None:
    job_type = job["job_type"]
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
            details = f"Клиент: {client_name}\nTelegram: {username}\n\nУслуга: {service_version.title}\n"
            if service.service_type == "consultation":
                if not consultation or consultation.status != "scheduled" or not reservation or reservation.status != "booked":
                    return
                timezone_setting = await session.get(AppSetting, "clinic.timezone")
                name = timezone_setting.setting_value.get("name") if timezone_setting and isinstance(timezone_setting.setting_value, dict) else None
                try:
                    zone = ZoneInfo(name) if isinstance(name, str) and name else ZoneInfo(settings.clinic_timezone)
                except (ZoneInfoNotFoundError, ValueError):
                    zone = ZoneInfo(settings.clinic_timezone)
                start, end = reservation.starts_at.astimezone(zone), reservation.ends_at.astimezone(zone)
                text = (f"📅 Новая запись на консультацию\n\n{details}Дата: {start:%d.%m.%Y}\n"
                        f"Время: {start:%H:%M}–{end:%H:%M}\nЧасовой пояс: {zone.key}\nСтоимость: {formatted_amount} ₽")
            else:
                text = f"📋 Новая заявка на персональное сопровождение\n\n{details}Стоимость: {formatted_amount} ₽"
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
                local_start = reservation.starts_at.astimezone(ZoneInfo(user.timezone))
                text = await _notification_text(session, "consultation_reminder",
                    "Напоминание: консультация состоится {date} в {time} ({timezone}). Это сообщение не является каналом экстренной медицинской помощи.",
                    {"date": local_start.strftime("%d.%m.%Y"), "time": local_start.strftime("%H:%M"), "timezone": user.timezone})
                job["payload"] = {"user_id": user.id, "text": text}
        elif job_type == "task_reminder":
            async with factory() as session:
                task = await session.scalar(select(TaskInstance).where(TaskInstance.id == uuid.UUID(job["payload"]["task_id"])))
                program = await session.scalar(select(Program).where(Program.id == task.program_id)) if task else None
                user = await session.scalar(select(User).where(User.id == program.client_id)) if program and program.client_id else None
                today = _utcnow().astimezone(await clinic_zone(session, settings.clinic_timezone)).date()
                grant = await session.scalar(select(AccessGrant.id).where(
                    AccessGrant.order_id == program.order_id, AccessGrant.client_id == program.client_id,
                    AccessGrant.grant_type == "accompaniment", AccessGrant.status == "active",
                    AccessGrant.starts_at <= _utcnow(),
                    (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > _utcnow()),
                )) if program else None
                if (not task or task.status != "pending" or not program or program.status != "active"
                        or program.ends_on is not None and program.ends_on < today or grant is None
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
                grant = await session.scalar(select(AccessGrant.id).where(
                    AccessGrant.order_id == program.order_id, AccessGrant.client_id == program.client_id,
                    AccessGrant.grant_type == "accompaniment", AccessGrant.status == "active",
                    AccessGrant.starts_at <= _utcnow(),
                    (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > _utcnow()),
                ))
                if grant is None:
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
