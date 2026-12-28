from __future__ import annotations

import uuid
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.jobs import enqueue_job
from miniapp.models import (BackgroundJob, NotificationDelivery, Order, Program, ProgramPeriod,
                            Service, ServiceAttachment, ServiceVersion, User)


async def _version(session: AsyncSession, order: Order) -> ServiceVersion | None:
    return await session.scalar(select(ServiceVersion).where(
        ServiceVersion.service_id == order.service_id, ServiceVersion.version == order.service_version))


async def eligible_attachment(session: AsyncSession, order_id: uuid.UUID, now: datetime, zone: ZoneInfo):
    order = await session.get(Order, order_id)
    if not order or not order.client_id or order.request_status in {"canceled", "rejected"}:
        return None
    version = await _version(session, order)
    if not version or not version.attachment_id:
        return None
    service = await session.get(Service, order.service_id)
    if not service:
        return None
    if service.service_type == "consultation":
        if version.price_cents is None or version.price_cents == 0:
            if order.request_status != "accepted":
                return None
        elif order.payment_state != "paid":
            return None
    elif service.service_type == "accompaniment":
        today = now.astimezone(zone).date()
        program = await session.scalar(select(Program).where(Program.order_id == order.id, Program.status == "active"))
        if not program or not program.starts_on or not program.ends_on or not program.starts_on <= today <= program.ends_on:
            return None
        paid = await session.scalar(select(ProgramPeriod.id).where(ProgramPeriod.program_id == program.id,
            ProgramPeriod.starts_on <= today, ProgramPeriod.ends_on >= today, ProgramPeriod.payment_status == "paid",
            ProgramPeriod.payment_source == "manual", ProgramPeriod.payment_marked_by.is_not(None)).limit(1))
        if not paid:
            return None
    else:
        return None
    attachment = await session.get(ServiceAttachment, version.attachment_id)
    user = await session.get(User, order.client_id)
    if not attachment or not user or not user.telegram_user_id:
        return None
    return attachment, version.title, user


async def queue_attachment(session: AsyncSession, order_id: uuid.UUID, run_at: datetime) -> None:
    order = await session.get(Order, order_id)
    version = await _version(session, order) if order else None
    if not version or not version.attachment_id:
        return
    key = f"service-attachment:{order_id}"
    job_id = await enqueue_job(session, job_type="service_attachment", payload={"order_id": str(order_id)},
                               run_at=run_at, idempotency_key=key)
    if job_id:
        return
    job = await session.scalar(select(BackgroundJob).where(BackgroundJob.idempotency_key == key).with_for_update())
    if not job:
        return
    delivery = await session.scalar(select(NotificationDelivery.id).where(NotificationDelivery.job_id == job.id).limit(1))
    if delivery:
        return
    if job.status in {"done", "failed", "canceled"}:
        job.status, job.attempts, job.next_attempt_at = "pending", 0, None
        job.completed_at, job.last_error, job.run_at = None, None, run_at
    elif job.status in {"pending", "retry"}:
        job.run_at = run_at


async def queue_consultation_attachment(session: AsyncSession, order_id: uuid.UUID, now: datetime, zone: ZoneInfo) -> None:
    if await eligible_attachment(session, order_id, now, zone):
        await queue_attachment(session, order_id, now)


async def queue_program_attachment(session: AsyncSession, program: Program, now: datetime, zone: ZoneInfo) -> None:
    if program.status != "active" or not program.starts_on or not program.ends_on:
        return
    today = now.astimezone(zone).date()
    period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program.id,
        ProgramPeriod.ends_on >= today, ProgramPeriod.starts_on <= program.ends_on,
        ProgramPeriod.payment_status == "paid", ProgramPeriod.payment_source == "manual",
        ProgramPeriod.payment_marked_by.is_not(None)).order_by(ProgramPeriod.starts_on).limit(1))
    if period:
        start = max(period.starts_on, program.starts_on)
        run_at = max(now, datetime.combine(start, time.min, tzinfo=zone).astimezone(timezone.utc))
        await queue_attachment(session, program.order_id, run_at)
