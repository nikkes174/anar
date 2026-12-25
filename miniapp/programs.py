"""Accompaniment lifecycle, period accounting and durable scheduling."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from miniapp.access import grant_order_access
from miniapp.jobs import enqueue_job
from miniapp.models import (AccessGrant, AppSetting, BackgroundJob, NotificationDelivery, Order, PauseInterval, Program,
                            ProgramPeriod, TaskInstance, TaskTemplate, User)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


async def clinic_zone(session: AsyncSession, fallback: str) -> ZoneInfo:
    setting = await session.get(AppSetting, "clinic.timezone")
    name = setting.setting_value.get("name") if setting and isinstance(setting.setting_value, dict) else None
    try:
        return ZoneInfo(name or fallback)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return ZoneInfo(fallback)


async def latest_period(session: AsyncSession, program_id: uuid.UUID) -> ProgramPeriod | None:
    return await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program_id)
                                .order_by(ProgramPeriod.created_at.desc(), ProgramPeriod.starts_on.desc()).limit(1))


async def current_period(session: AsyncSession, program_id: uuid.UUID, today: date) -> ProgramPeriod | None:
    return await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program_id)
        .order_by(case(( (ProgramPeriod.starts_on <= today) & (ProgramPeriod.ends_on >= today), 0), else_=1),
                  ProgramPeriod.created_at.desc(), ProgramPeriod.starts_on.desc()).limit(1))


async def cycle_period(session: AsyncSession, program: Program) -> ProgramPeriod | None:
    return await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program.id,
        ProgramPeriod.starts_on == program.starts_on).order_by(ProgramPeriod.created_at.desc()).limit(1))


def paid_coverage(today: date):
    """Last day of the uninterrupted, manually paid run reached from today."""
    started = aliased(ProgramPeriod)
    latest_started_paid = (select(started.id).where(started.program_id == Program.id,
        started.starts_on >= Program.starts_on, started.starts_on <= today,
        started.payment_status == "paid", started.payment_source == "manual",
        started.payment_marked_by.is_not(None))
        .order_by(started.starts_on.desc(), started.created_at.desc()).limit(1).correlate(Program).scalar_subquery())
    coverage = (select(ProgramPeriod.program_id.label("program_id"), ProgramPeriod.ends_on.label("ends_on"))
        .join(Program, Program.id == ProgramPeriod.program_id)
        .where(ProgramPeriod.id == latest_started_paid).cte("paid_coverage", recursive=True))
    following = aliased(ProgramPeriod)
    coverage = coverage.union(select(following.program_id, following.ends_on).join(coverage, and_(
        following.program_id == coverage.c.program_id, following.starts_on == coverage.c.ends_on + 1,
    )).where(following.payment_status == "paid", following.payment_source == "manual",
             following.payment_marked_by.is_not(None)))
    return (select(coverage.c.program_id, func.max(coverage.c.ends_on).label("paid_ends_on"))
        .group_by(coverage.c.program_id).subquery())


async def renewal_period(session: AsyncSession, program: Program, today: date | None = None) -> ProgramPeriod | None:
    """Find the paid boundary, including a later period once it has actually started."""
    period = await cycle_period(session, program)
    if not period:
        return await latest_period(session, program.id)
    later = (await session.scalars(select(ProgramPeriod).where(ProgramPeriod.program_id == program.id,
        ProgramPeriod.starts_on > period.starts_on).order_by(ProgramPeriod.starts_on, ProgramPeriod.created_at.desc()))).all()
    if today:
        started_paid = [p for p in (period, *later) if p.starts_on <= today and confirmed_period(p)]
        if started_paid:
            period = started_paid[-1]
    for candidate in later:
        if candidate.starts_on <= period.ends_on:
            continue
        if (candidate.starts_on != period.ends_on + timedelta(days=1) or candidate.payment_status != "paid"
                or candidate.payment_source != "manual" or candidate.payment_marked_by is None):
            break
        period = candidate
    return period


async def cancel_scheduled_jobs(session: AsyncSession, program_id: uuid.UUID) -> None:
    await session.execute(update(BackgroundJob).where(
        BackgroundJob.status.in_(("pending", "retry")),
        BackgroundJob.payload["program_id"].astext == str(program_id),
        ((BackgroundJob.job_type.in_(("program_weekly_reminder", "program_ending_reminder"))) |
         ((BackgroundJob.job_type.in_(("program_event_client", "program_event_admin"))) &
          ((BackgroundJob.payload["event"].astext == "ending") |
           (BackgroundJob.payload["scheduled_completion"].astext == "true")))),
    ).values(status="canceled", updated_at=now_utc()))
    task_ids = (await session.scalars(select(TaskInstance.id).where(TaskInstance.program_id == program_id))).all()
    if task_ids:
        await session.execute(update(BackgroundJob).where(BackgroundJob.status.in_(("pending", "retry")),
            BackgroundJob.job_type == "task_reminder", BackgroundJob.payload["task_id"].astext.in_([str(i) for i in task_ids])
        ).values(status="canceled", updated_at=now_utc()))


async def queue_event(session: AsyncSession, program: Program, event: str, run_at: datetime,
                      *, days_before: int | None = None, period_id: uuid.UUID | None = None,
                      audiences: tuple[str, ...] = ("client", "admin"), actual_ends_on: date | None = None,
                      scheduled_completion: bool = False) -> None:
    payload = {"program_id": str(program.id), "event": event, "revision": program.schedule_revision}
    if period_id:
        payload["period_id"] = str(period_id)
    if days_before is not None:
        payload["days_before"] = days_before
    if actual_ends_on:
        payload["actual_ends_on"] = actual_ends_on.isoformat()
    if scheduled_completion:
        payload["scheduled_completion"] = True
    identity = f"{period_id or program.id}:{event}:{days_before or 0}:{program.schedule_revision}"
    for audience in audiences:
        await enqueue_job(session, job_type=f"program_event_{audience}", payload=payload, run_at=run_at,
                          idempotency_key=f"program-event:{audience}:{identity}")


def confirmed_period(period: ProgramPeriod) -> bool:
    return period.payment_status == "paid" and period.payment_source == "manual" and period.payment_marked_by is not None


async def queue_confirmed_extension(session: AsyncSession, program: Program, period: ProgramPeriod) -> None:
    """One confirmation per period, including when a previously unpaid period is marked paid later."""
    if not confirmed_period(period):
        return
    for audience in ("client", "admin"):
        key = f"program-extension-confirmed:{audience}:{period.id}"
        job_id = await enqueue_job(session, job_type=f"program_event_{audience}",
            payload={"program_id": str(program.id), "period_id": str(period.id), "event": "extended",
                     "payment_confirmed": True}, run_at=now_utc(), idempotency_key=key)
        if job_id is None:
            job = await session.scalar(select(BackgroundJob).where(BackgroundJob.idempotency_key == key).with_for_update())
            if job and job.status in {"done", "failed", "canceled"}:
                delivered = await session.scalar(select(NotificationDelivery.id).where(
                    NotificationDelivery.job_id == job.id, NotificationDelivery.status.in_(("pending", "sent", "unknown"))).limit(1))
                if not delivered:
                    job.status, job.attempts, job.next_attempt_at = "pending", 0, None
                    job.run_at, job.completed_at, job.last_error = now_utc(), None, None


async def schedule_tasks(session: AsyncSession, program: Program, start: date, end: date, zone: ZoneInfo) -> None:
    cycle = await cycle_period(session, program)
    cycle_id = cycle.id if cycle else None
    existing = set((await session.execute(select(TaskInstance.template_id, TaskInstance.due_at).where(
        TaskInstance.program_id == program.id, TaskInstance.period_id == cycle_id,
        TaskInstance.status != "canceled"))).all())
    templates = (await session.scalars(select(TaskTemplate).where(TaskTemplate.active.is_(True))
                                       .order_by(TaskTemplate.due_offset_days))).all()
    pauses = (await session.scalars(select(PauseInterval).where(PauseInterval.program_id == program.id,
        PauseInterval.starts_on >= start, PauseInterval.ends_on.is_not(None),
        PauseInterval.counts_as_pause.is_(True)).order_by(PauseInterval.starts_on))).all()
    for template in templates:
        offset = template.due_offset_days
        while True:
            day = start + timedelta(days=offset)
            for pause in pauses:
                if pause.starts_on <= day and pause.ends_on:
                    day += timedelta(days=(pause.ends_on - pause.starts_on).days + 1)
            if day > end:
                break
            due = datetime.combine(day, time(hour=12), tzinfo=zone).astimezone(timezone.utc)
            if (template.id, due) not in existing:
                session.add(TaskInstance(id=uuid.uuid4(), program_id=program.id, period_id=cycle_id, template_id=template.id,
                    title=template.title, description=template.description, due_at=due, status="pending"))
                existing.add((template.id, due))
            if not template.recurrence_days:
                break
            offset += template.recurrence_days
    await session.flush()


async def reschedule(session: AsyncSession, program: Program, zone: ZoneInfo) -> None:
    await cancel_scheduled_jobs(session, program.id)
    if program.status != "active" or not program.starts_on or not program.ends_on:
        return
    now = now_utc()
    for task in (await session.scalars(select(TaskInstance).where(TaskInstance.program_id == program.id,
                                                                   TaskInstance.status == "pending"))).all():
        run_at = task.due_at - timedelta(days=1)
        if run_at > now:
            await enqueue_job(session, job_type="task_reminder", payload={"task_id": str(task.id), "revision": program.schedule_revision}, run_at=run_at,
                              idempotency_key=f"task-reminder:{task.id}:revision:{program.schedule_revision}")
    pauses = (await session.scalars(select(PauseInterval).where(PauseInterval.program_id == program.id,
        PauseInterval.starts_on >= program.starts_on, PauseInterval.counts_as_pause.is_(True),
        PauseInterval.ends_on.is_not(None)).order_by(PauseInterval.starts_on))).all()
    for week in range(1, program.duration_days // 7 + 1):
        day = program.starts_on + timedelta(days=week * 7 - 1)
        for pause in pauses:
            if pause.starts_on <= day and pause.ends_on:
                day += timedelta(days=(pause.ends_on - pause.starts_on).days + 1)
        run_at = datetime.combine(day, time(hour=10), tzinfo=zone).astimezone(timezone.utc)
        if run_at > now and day <= program.ends_on:
            await enqueue_job(session, job_type="program_weekly_reminder",
                payload={"program_id": str(program.id), "week": week, "revision": program.schedule_revision}, run_at=run_at,
                idempotency_key=f"program-weekly:{program.id}:{program.schedule_revision}:{week}")
    await schedule_ending_reminders(session, program, zone)


async def schedule_ending_reminders(session: AsyncSession, program: Program, zone: ZoneInfo,
                                    *, legacy: bool = False) -> None:
    if not program.ends_on or not program.starts_on:
        return
    now = now_utc()
    period = await renewal_period(session, program, now.astimezone(zone).date())
    if not period:
        return
    end = period.ends_on
    legacy_jobs = []
    legacy_zone = zone
    if legacy:
        user = await session.get(User, program.client_id)
        try:
            legacy_zone = ZoneInfo(user.timezone) if user else zone
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            legacy_zone = zone
        legacy_jobs = (await session.execute(select(BackgroundJob).outerjoin(NotificationDelivery,
            (NotificationDelivery.job_id == BackgroundJob.id) & (NotificationDelivery.channel == "telegram") &
            NotificationDelivery.admin_telegram_id.is_(None)).where(
            BackgroundJob.job_type == "program_ending_reminder",
            BackgroundJob.payload["program_id"].astext == str(program.id),
            or_(BackgroundJob.status == "running", NotificationDelivery.status.in_(("pending", "sent", "unknown")))
        ))).scalars().all()
    for days in (2, 1):
        day = end - timedelta(days=days)
        run_at = datetime.combine(day, time(hour=10), tzinfo=zone).astimezone(timezone.utc)
        if run_at > now and day >= program.starts_on:
            already_sent = any(str((job.payload or {}).get("days_before")) == str(days)
                and job.run_at.astimezone(legacy_zone).date() == day for job in legacy_jobs)
            await queue_event(session, program, "ending", run_at, days_before=days, period_id=period.id,
                              audiences=("admin",) if already_sent else ("client", "admin"))
    if program.ends_on > end:
        boundary = datetime.combine(end + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc)
        await queue_event(session, program, "completed", max(now, boundary), period_id=period.id,
                          actual_ends_on=end, scheduled_completion=True)


async def activate(session: AsyncSession, program: Program, zone: ZoneInfo, *, notify_started: bool = True) -> None:
    order = await session.get(Order, program.order_id)
    if not order or order.request_status in {"rejected", "canceled"}:
        raise ValueError("Заявка закрыта")
    await session.scalar(select(User.id).where(User.id == program.client_id).with_for_update())
    other = await session.scalar(select(Program.id).where(Program.client_id == program.client_id,
        Program.id != program.id, Program.status.in_(("active", "paused"))).limit(1))
    if other:
        raise ValueError("У клиента уже есть активное сопровождение")
    program.status = "active"
    program.updated_at = now_utc()
    if program.starts_on:
        program.next_review_at = datetime.combine(program.starts_on + timedelta(days=6), time(hour=10), tzinfo=zone).astimezone(timezone.utc)
    if order:
        await grant_order_access(session, order, "cabinet")
        await grant_order_access(session, order, "accompaniment")
        order.service_state, order.request_status, order.updated_at = "active", "accepted", now_utc()
    if program.starts_on and program.ends_on:
        await schedule_tasks(session, program, program.starts_on, program.ends_on, zone)
    await reschedule(session, program, zone)
    if notify_started:
        await queue_event(session, program, "started", now_utc(), period_id=(await latest_period(session, program.id)).id)


async def complete(session: AsyncSession, program: Program, *, automatic: bool, actual_ends_on: date | None = None) -> None:
    renewal = await renewal_period(session, program, actual_ends_on or program.ends_on)
    program.schedule_revision += 1
    program.status, program.updated_at = "completed", now_utc()
    await cancel_scheduled_jobs(session, program.id)
    await session.execute(update(AccessGrant).where(AccessGrant.order_id == program.order_id,
        AccessGrant.client_id == program.client_id, AccessGrant.grant_type == "accompaniment",
        AccessGrant.status == "active").values(ends_at=now_utc()))
    await session.execute(update(TaskInstance).where(TaskInstance.program_id == program.id,
        TaskInstance.status == "pending").values(status="canceled", updated_at=now_utc()))
    order = await session.get(Order, program.order_id)
    if order:
        order.service_state, order.updated_at = "completed", now_utc()
    period = renewal or await latest_period(session, program.id)
    if period:
        await queue_event(session, program, "completed", now_utc(), period_id=period.id,
                          actual_ends_on=actual_ends_on or period.ends_on)
