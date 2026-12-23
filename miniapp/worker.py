from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from aiogram import Bot
from sqlalchemy import and_, or_, select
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
        delivery = await session.scalar(select(NotificationDelivery).where(NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram").with_for_update())
        if delivery and delivery.status in {"sent", "unknown", "failed"}:
            return
        if delivery is None:
            delivery = NotificationDelivery(id=uuid.uuid4(), job_id=job["id"], client_id=user.id, channel="telegram", status="pending")
            session.add(delivery)
        else:
            # A previous process may have sent the message and died before persisting the response.
            # Mark the outcome unknown instead of risking a duplicate delivery.
            delivery.status = "unknown"
            delivery.safe_error = "Доставка прервана после начала отправки; повтор не выполнен"
            await session.commit()
            return
        telegram_id = user.telegram_user_id
        await session.commit()
    try:
        message = await bot.send_message(telegram_id, text, disable_web_page_preview=True)
    except Exception as error:
        async with factory() as session:
            delivery = await session.scalar(select(NotificationDelivery).where(NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram"))
            if delivery:
                delivery.status = "failed"
                delivery.safe_error = type(error).__name__[:100]
                await session.commit()
        raise RuntimeError("Ошибка отправки Telegram уведомления") from error
    async with factory() as session:
        delivery = await session.scalar(select(NotificationDelivery).where(NotificationDelivery.job_id == job["id"], NotificationDelivery.channel == "telegram"))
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
        attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.order_id == reservation.order_id).order_by(PaymentAttempt.created_at.desc()).limit(1))
        if attempt is None or attempt.status == "canceled":
            reservation.status = "released"
            reservation.expires_at = None
            await session.commit()
            return
        if attempt.status == "succeeded":
            return
        if not attempt.provider_payment_id:
            reservation.status = "released"
            reservation.expires_at = None
            await session.commit()
            return
        attempt_id = attempt.id
        await session.commit()
        try:
            await verify_and_apply_payment(CoreSettings.load(), session, attempt_id, "worker.reservation_expiry")
        except Exception:
            logger.info("Сверка платежа перенесена на повтор", extra={"payment_attempt_id": str(attempt_id)})
        await session.refresh(reservation)
        if reservation.status == "reserved" and reservation.expires_at and reservation.expires_at <= _utcnow():
            # Unknown provider states remain reserved until a later reconciliation resolves them.
            reservation.expires_at = _utcnow() + timedelta(minutes=2)
            await session.commit()
            async with factory() as enqueue_session:
                from miniapp.jobs import enqueue_job

                async with enqueue_session.begin():
                    await enqueue_job(enqueue_session, job_type="reservation_expire", payload={"reservation_id": str(reservation.id)},
                                      run_at=reservation.expires_at, idempotency_key=f"reservation-expire-retry:{reservation.id}:{int(reservation.expires_at.timestamp() // 120)}")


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
        await _reservation_expire(factory, job)
        return
    if job_type in {"consultation_reminder", "payment_confirmation", "admin_late_payment", "website_new_booking", "program_weekly_reminder", "program_ending_reminder", "task_reminder", "notification"}:
        if job_type == "consultation_reminder":
            async with factory() as session:
                consultation_id = uuid.UUID(job["payload"]["consultation_id"])
                consultation = await session.scalar(select(Consultation).where(Consultation.id == consultation_id))
                reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == consultation.reservation_id)) if consultation and consultation.reservation_id else None
                order = await session.scalar(select(Order).where(Order.id == consultation.order_id)) if consultation and consultation.order_id else None
                if not consultation or consultation.status != "scheduled" or not reservation or reservation.starts_at <= _utcnow() or not order or not order.client_id:
                    return
                user = await session.scalar(select(User).where(User.id == order.client_id))
                if not user or not user.notifications_enabled or not user.telegram_user_id:
                    return
                local_start = reservation.starts_at.astimezone(__import__("zoneinfo").ZoneInfo(user.timezone))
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
        elif job_type in {"admin_late_payment", "website_new_booking"}:
            if not settings.admin_telegram_ids:
                return
            text = ("Поступила оплата после освобождения времени. Требуется согласовать консультацию или оформить возврат."
                    if job_type == "admin_late_payment" else "Поступила новая запись с сайта. Откройте административную панель для деталей.")
            for admin_id in settings.admin_telegram_ids:
                await bot.send_message(admin_id, text)
            return
        elif job_type == "task_reminder":
            async with factory() as session:
                task = await session.scalar(select(TaskInstance).where(TaskInstance.id == uuid.UUID(job["payload"]["task_id"])))
                program = await session.scalar(select(Program).where(Program.id == task.program_id)) if task else None
                user = await session.scalar(select(User).where(User.id == program.client_id)) if program and program.client_id else None
                if not task or task.status != "pending" or not program or program.status != "active" or not user or not user.notifications_enabled or not user.telegram_user_id:
                    return
                text = await _notification_text(session, "task_reminder",
                    "Напоминание: в Mini App есть организационная задача с наступающим сроком. Не отправляйте медицинские сведения в свободном тексте.")
                job["payload"] = {"user_id": user.id, "text": text}
            await _send_notification(factory, bot, job)
            return
        elif job_type in {"program_weekly_reminder", "program_ending_reminder"}:
            async with factory() as session:
                program = await session.scalar(select(Program).where(Program.id == uuid.UUID(job["payload"]["program_id"])))
                if not program or program.status != "active" or not program.client_id:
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
    try:
        while True:
            job = await claim_job(factory)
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
    finally:
        await bot.session.close()
        await engine.dispose()


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
