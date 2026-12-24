from __future__ import annotations

import asyncio
import logging
import os
import uuid
import asyncpg
from decimal import Decimal
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError, TelegramRetryAfter, TelegramServerError
from sqlalchemy import and_, or_, select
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
    PaymentAttempt,
    Program,
    ServiceVersion,
    TaskInstance,
    User,
)
from miniapp.payments import reconcile_payment_attempt, verify_and_apply_payment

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


async def _reservation_expire(factory: async_sessionmaker[AsyncSession], settings: CoreSettings, job: dict[str, Any]) -> None:
    raw_id = job["payload"].get("reservation_id")
    reservation_id = uuid.UUID(raw_id)
    async with factory() as session:
        reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == reservation_id).with_for_update())
        if reservation is None or reservation.status != "reserved" or reservation.expires_at is None or reservation.expires_at > _utcnow():
            return
        attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.order_id == reservation.order_id).order_by(PaymentAttempt.created_at.desc()).limit(1))
        if attempt is None or attempt.status == "canceled":
            reservation.status = "released"
            reservation.expires_at = None
            await session.commit()
            return
        if attempt.status == "succeeded":
            return
        attempt_id = attempt.id
        await session.commit()
        try:
            status = await reconcile_payment_attempt(settings, session, attempt_id, "worker.reservation_expiry")
        except Exception as error:
            logger.info("Сверка платежа перенесена на повтор", extra={"payment_attempt_id": str(attempt_id)})
            raise RuntimeError("Сверка истёкшего резерва не завершена") from error
    if status in {"pending", "waiting_for_capture", "canceled", "manual_review"}:
        async with factory() as session:
            reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == reservation_id).with_for_update())
            if reservation and reservation.status == "reserved" and reservation.expires_at and reservation.expires_at <= _utcnow():
                reservation.status = "released"
                reservation.expires_at = None
                await session.commit()


async def expire_due_programs(factory: async_sessionmaker[AsyncSession], clinic_timezone: str) -> int:
    today = _utcnow().astimezone(ZoneInfo(clinic_timezone)).date()
    async with factory() as session:
        async with session.begin():
            programs = (await session.scalars(
                select(Program).where(Program.status == "active", Program.ends_on < today)
                .with_for_update(skip_locked=True)
            )).all()
            for program in programs:
                program.status = "completed"
                program.updated_at = _utcnow()
                order = await session.get(Order, program.order_id)
                if order is not None:
                    order.service_state = "completed"
                    order.updated_at = _utcnow()
                await session.execute(
                    BackgroundJob.__table__.update().where(
                        BackgroundJob.status.in_(("pending", "retry")),
                        BackgroundJob.payload["program_id"].astext == str(program.id),
                    ).values(status="canceled", updated_at=_utcnow(), last_error="Сопровождение завершено")
                )
                task_ids = (await session.scalars(select(TaskInstance.id).where(TaskInstance.program_id == program.id))).all()
                if task_ids:
                    await session.execute(
                        BackgroundJob.__table__.update().where(
                            BackgroundJob.status.in_(("pending", "retry")),
                            BackgroundJob.job_type == "task_reminder",
                            BackgroundJob.payload["task_id"].astext.in_([str(task_id) for task_id in task_ids]),
                        ).values(status="canceled", updated_at=_utcnow(), last_error="Сопровождение завершено")
                    )
            return len(programs)


async def _send_admin_alert(factory: async_sessionmaker[AsyncSession], bot: Bot, job: dict[str, Any], admin_telegram_id: int, text: str) -> None:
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
        message = await bot.send_message(admin_telegram_id, text, disable_web_page_preview=True)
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


async def execute_job(factory: async_sessionmaker[AsyncSession], bot: Bot, settings: CoreSettings, job: dict[str, Any]) -> None:
    job_type = job["job_type"]
    if job_type == "payment_reconcile":
        attempt_id = uuid.UUID(job["payload"]["payment_attempt_id"])
        async with factory() as session:
            await reconcile_payment_attempt(settings, session, attempt_id, "worker.reconciliation")
        return
    if job_type == "refund_reconcile":
        from miniapp.payments import verify_and_apply_refund

        refund_id = uuid.UUID(job["payload"]["refund_id"])
        async with factory() as session:
            await verify_and_apply_refund(settings, session, refund_id, "worker.refund_reconciliation")
        return
    if job_type == "reservation_expire":
        await _reservation_expire(factory, settings, job)
        return
    if job_type == "admin_consultation_booked":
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
            if (not order or order.payment_state != "paid" or not consultation
                    or consultation.status != "scheduled" or not reservation
                    or reservation.status != "booked" or not user):
                return
            local_start = reservation.starts_at.astimezone(ZoneInfo(settings.clinic_timezone))
            client_name = " ".join(part for part in (user.first_name.strip(), user.last_name.strip()) if part) or "не указано"
            username = f"@{user.username.lstrip('@')}" if user.username and user.username.strip("@") else "не указан"
            amount = Decimal(order.amount_cents) / Decimal(100)
            formatted_amount = f"{amount:,.2f}".replace(",", " ").replace(".", ",")
            text = (
                "📅 Новая запись на консультацию\n\n"
                f"Клиент: {client_name}\n"
                f"Telegram: {username}\n"
                f"Услуга: {service_version.title if service_version else 'Консультация'}\n"
                f"Дата: {local_start:%d.%m.%Y}\n"
                f"Время: {local_start:%H:%M}\n"
                f"Стоимость: {formatted_amount} ₽\n"
                "Оплата: ✅ Подтверждена"
            )
        retry_required = False
        for admin_id in settings.admin_telegram_ids:
            try:
                await _send_admin_alert(factory, bot, job, admin_id, text)
            except RuntimeError:
                retry_required = True
        if retry_required:
            raise RuntimeError("Временная ошибка Telegram при уведомлении администраторов")
        return
    if job_type in {"admin_payment_review", "admin_refund_review", "admin_late_payment", "admin_consultation_change_request", "website_new_booking"}:
        if not settings.admin_telegram_ids:
            logger.warning("Нет Telegram ID администратора для срочного уведомления", extra={"job_type": job_type})
            return
        if job_type == "admin_payment_review":
            text = "Платёж не удалось безопасно сверить автоматически. Проверьте его в панели администратора."
        elif job_type == "admin_refund_review":
            text = "Возврат требует ручной сверки с ЮKassa. Проверьте его в панели администратора."
        elif job_type == "admin_late_payment":
            text = "Поступила оплата после освобождения времени. Требуется согласовать консультацию или оформить возврат."
        elif job_type == "admin_consultation_change_request":
            text = "Клиент отправил запрос на перенос или отмену консультации. Проверьте запросы в административной панели."
        else:
            text = "Поступила заявка на запись. Откройте административную панель для деталей."
        for admin_id in settings.admin_telegram_ids:
            await _send_admin_alert(factory, bot, job, admin_id, text)
        return
    if job_type in {"consultation_reminder", "payment_confirmation", "program_weekly_reminder", "program_ending_reminder", "task_reminder", "notification"}:
        if job_type == "consultation_reminder":
            async with factory() as session:
                consultation_id = uuid.UUID(job["payload"]["consultation_id"])
                consultation = await session.scalar(select(Consultation).where(Consultation.id == consultation_id))
                reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == consultation.reservation_id)) if consultation and consultation.reservation_id else None
                order = await session.scalar(select(Order).where(Order.id == consultation.order_id)) if consultation and consultation.order_id else None
                if not consultation or consultation.status != "scheduled" or not reservation or reservation.starts_at <= _utcnow() or not order or order.payment_state != "paid" or not order.client_id:
                    return
                user = await session.scalar(select(User).where(User.id == order.client_id))
                if not user or not user.notifications_enabled or not user.telegram_user_id:
                    return
                local_start = reservation.starts_at.astimezone(ZoneInfo(user.timezone))
                text = await _notification_text(session, "consultation_reminder",
                    "Напоминание: консультация состоится {date} в {time} ({timezone}). Это сообщение не является каналом экстренной медицинской помощи.",
                    {"date": local_start.strftime("%d.%m.%Y"), "time": local_start.strftime("%H:%M"), "timezone": user.timezone})
                job["payload"] = {"user_id": user.id, "text": text}
        elif job_type == "payment_confirmation":
            async with factory() as session:
                order = await session.scalar(select(Order).where(Order.id == uuid.UUID(job["payload"]["order_id"])))
                user = await session.scalar(select(User).where(User.id == order.client_id)) if order and order.client_id else None
                if not order or order.payment_state != "paid" or not user or not user.telegram_user_id:
                    return
                job["payload"] = {"user_id": user.id, "text": "Оплата подтверждена. Личный кабинет доступен в Telegram Mini App. Это приложение не является каналом экстренной медицинской помощи."}
        elif job_type == "task_reminder":
            async with factory() as session:
                task = await session.scalar(select(TaskInstance).where(TaskInstance.id == uuid.UUID(job["payload"]["task_id"])))
                program = await session.scalar(select(Program).where(Program.id == task.program_id)) if task else None
                user = await session.scalar(select(User).where(User.id == program.client_id)) if program and program.client_id else None
                today = _utcnow().astimezone(ZoneInfo(settings.clinic_timezone)).date()
                grant = await session.scalar(select(AccessGrant.id).where(
                    AccessGrant.order_id == program.order_id, AccessGrant.client_id == program.client_id,
                    AccessGrant.grant_type == "accompaniment", AccessGrant.status == "active",
                    AccessGrant.starts_at <= _utcnow(),
                    (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > _utcnow()),
                )) if program else None
                if (not task or task.status != "pending" or not program or program.status != "active"
                        or program.ends_on is not None and program.ends_on < today or grant is None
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
                today = _utcnow().astimezone(ZoneInfo(settings.clinic_timezone)).date()
                if (not program or program.status != "active" or not program.client_id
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
