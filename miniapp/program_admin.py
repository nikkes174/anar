"""Administrative endpoints for the existing accompaniment programs."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from miniapp.accompaniment_access import paid_program_condition
from miniapp.auth import current_admin, require_admin_csrf
from miniapp.db import get_session
from miniapp.models import (AdminUser, Order, PauseInterval, Program, ProgramHistory, ProgramPeriod,
                            Service, ServiceVersion, User, TaskInstance)
from miniapp.programs import (activate, cancel_scheduled_jobs, clinic_zone, complete, current_period,
                             cycle_period, latest_period, now_utc, paid_coverage, queue_confirmed_extension,
                             reschedule, schedule_tasks)
from miniapp.service_delivery import queue_program_attachment
from sqlalchemy import update

router = APIRouter(prefix="/programs", tags=["admin-programs"])
PaymentStatus = Literal["paid", "unpaid"]


class StartProgramPayload(BaseModel):
    starts_on: date
    duration_days: int | None = Field(default=None, ge=1, le=3650)
    ends_on: date | None = None
    amount_cents: int | None = Field(default=None, ge=0, le=100_000_000)
    payment_status: PaymentStatus = "unpaid"


class ExtendProgramPayload(BaseModel):
    duration_days: int | None = Field(default=None, ge=1, le=3650)
    ends_on: date | None = None
    amount_cents: int | None = Field(default=None, ge=0, le=100_000_000)
    payment_status: PaymentStatus = "unpaid"


class PeriodPaymentPayload(BaseModel):
    payment_status: PaymentStatus


def owner(admin: AdminUser) -> None:
    if admin.role != "owner":
        raise HTTPException(403, "Недостаточно прав")




async def zone_for(session: AsyncSession, request: Request | None):
    fallback = request.app.state.settings.clinic_timezone if request else "Europe/Moscow"
    return await clinic_zone(session, fallback)


async def locked_program(session: AsyncSession, program_id: uuid.UUID) -> Program:
    program = await session.scalar(select(Program).where(Program.id == program_id).with_for_update())
    if not program:
        raise HTTPException(404, "Сопровождение не найдено")
    return program


def period_end(start: date, duration: int | None, end: date | None, default: int) -> date:
    if duration is not None and end is not None:
        raise HTTPException(400, "Укажите продолжительность или дату окончания")
    result = end or start + timedelta(days=(duration or default) - 1)
    if result < start or (result - start).days >= 3650:
        raise HTTPException(400, "Проверьте даты сопровождения")
    return result


async def service_tariff(session: AsyncSession, program: Program) -> tuple[int | None, int]:
    order = await session.get(Order, program.order_id)
    if not order:
        return None, 30
    version = await session.scalar(select(ServiceVersion).join(Service, Service.id == ServiceVersion.service_id)
        .where(Service.id == order.service_id, ServiceVersion.version == Service.current_version))
    return (version.price_cents, version.duration_days or 30) if version else (order.amount_cents if order.price_set else None, 30)


def add_period(session: AsyncSession, program: Program, admin: AdminUser, start: date, end: date,
               amount: int | None, status: str, key: str | None = None, fingerprint: str | None = None) -> ProgramPeriod:
    marked_at = now_utc() if status == "paid" else None
    period = ProgramPeriod(id=uuid.uuid4(), program_id=program.id, starts_on=start, ends_on=end,
        amount_cents=amount or 0, price_set=amount is not None, payment_status=status, payment_source="manual", created_by=admin.id,
        payment_marked_at=marked_at, payment_paid_at=marked_at,
        payment_marked_by=admin.id if status == "paid" else None, request_key=key, request_fingerprint=fingerprint)
    session.add(period)
    return period


def period_data(p: ProgramPeriod) -> dict:
    return {"id": str(p.id), "starts_on": p.starts_on.isoformat(), "ends_on": p.ends_on.isoformat(),
            "amount_cents": p.amount_cents, "price_set": p.price_set, "payment_status": p.payment_status,
            "payment_confirmed_by_admin": p.payment_status == "paid" and p.payment_source == "manual" and p.payment_marked_by is not None,
            "paid_at": p.payment_paid_at.isoformat() if p.payment_status == "paid" and p.payment_paid_at else None,
            "status_changed_at": p.payment_marked_at.isoformat() if p.payment_marked_at else None,
            "payment_marked_by": p.payment_marked_by}


@router.get("")
async def admin_programs(status: str | None = Query(default=None), client_id: int | None = Query(default=None, gt=0),
                         q: str = Query(default="", max_length=160), payment_status: PaymentStatus | None = None,
                         ending_soon: bool = False, request: Request = None,
                         admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict:
    owner(admin)
    zone = await zone_for(session, request)
    instant = now_utc()
    today = instant.astimezone(zone).date()
    soon = today + timedelta(days=7)
    paid = paid_program_condition(today, instant)
    coverage = paid_coverage(today)
    cycle = aliased(ProgramPeriod)
    cycle_created = (select(cycle.created_at).where(cycle.program_id == Program.id, cycle.starts_on == Program.starts_on)
        .order_by(cycle.created_at.desc()).limit(1).correlate(Program).scalar_subquery())
    unpaid_period = select(ProgramPeriod.id).where(ProgramPeriod.program_id == Program.id,
        ProgramPeriod.payment_status == "unpaid", ProgramPeriod.ends_on >= today,
        or_(cycle_created.is_(None), ProgramPeriod.created_at >= cycle_created)).exists()
    counts = {
        "active": int(await session.scalar(select(func.count(func.distinct(Program.client_id))).where(paid)) or 0),
        "new": int(await session.scalar(select(func.count(Program.id)).where(Program.status == "awaiting_start")) or 0),
        "unpaid": int(await session.scalar(select(func.count(Program.id)).where(Program.status == "active", unpaid_period)) or 0),
        "ending_soon": int(await session.scalar(select(func.count(Program.id))
            .join(coverage, coverage.c.program_id == Program.id).where(
                paid, coverage.c.paid_ends_on >= today, coverage.c.paid_ends_on <= soon)) or 0),
    }
    latest_status = (select(ProgramPeriod.payment_status).where(ProgramPeriod.program_id == Program.id)
        .order_by(case((and_(ProgramPeriod.starts_on <= today, ProgramPeriod.ends_on >= today), 0), else_=1),
                  ProgramPeriod.created_at.desc(), ProgramPeriod.starts_on.desc()).limit(1).scalar_subquery())
    query = (select(Program, User, Order, ServiceVersion, coverage.c.paid_ends_on).join(User, User.id == Program.client_id)
        .join(Order, Order.id == Program.order_id).join(Service, Service.id == Order.service_id)
        .outerjoin(coverage, coverage.c.program_id == Program.id)
        .outerjoin(ServiceVersion, and_(ServiceVersion.service_id == Service.id, ServiceVersion.version == Service.current_version)))
    if status == "archived":
        query = query.where(or_(Program.status.in_(("completed", "terminated")),
                                (Program.status == "active") & (Program.ends_on < today)))
    elif status == "active":
        query = query.where(paid)
    elif status == "awaiting_payment":
        query = query.where(Program.status == "active", Program.ends_on >= today, ~paid)
    elif status:
        if status not in {"awaiting_start", "paused", "completed", "terminated"}:
            raise HTTPException(400, "Неизвестный статус сопровождения")
        query = query.where(Program.status == status)
    if client_id:
        query = query.where(Program.client_id == client_id)
    if q.strip():
        pattern = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(or_(func.concat_ws(" ", User.first_name, User.last_name).ilike(pattern, escape="\\"),
                                User.username.ilike(pattern, escape="\\")))
    if payment_status == "unpaid":
        query = query.where(Program.status.in_(("active", "paused", "awaiting_start")), unpaid_period)
    elif payment_status == "paid":
        query = query.where(~unpaid_period, latest_status == "paid")
    if ending_soon:
        query = query.where(paid, coverage.c.paid_ends_on >= today, coverage.c.paid_ends_on <= soon)
    rows = (await session.execute(query.order_by(Program.created_at.desc()).limit(500))).all()
    result = []
    for p, user, order, service_version, paid_ends_on in rows:
        period = await current_period(session, p.id, today)
        has_access = bool(await session.scalar(select(Program.id).where(Program.id == p.id, paid)))
        effective_status = p.status
        if p.status == "active" and not has_access:
            effective_status = "completed" if p.ends_on and p.ends_on < today else "awaiting_payment"
        first_period = await cycle_period(session, p)
        upcoming_query = select(func.count(ProgramPeriod.id)).where(
            ProgramPeriod.program_id == p.id, ProgramPeriod.payment_status == "unpaid",
            ProgramPeriod.starts_on > today)
        if first_period:
            upcoming_query = upcoming_query.where(ProgramPeriod.created_at >= first_period.created_at)
        upcoming_unpaid = int(await session.scalar(upcoming_query) or 0)
        handle = (user.username or "").lstrip("@")
        import re
        dialog = f"https://t.me/{handle}" if re.fullmatch(r"[A-Za-z0-9_]{1,32}", handle) else (
            f"tg://user?id={user.telegram_user_id}" if user.telegram_user_id else None)
        period_progress = 0
        if period and period.starts_on <= today:
            period_days = (period.ends_on - period.starts_on).days + 1
            period_elapsed = (min(today, period.ends_on) - period.starts_on).days + 1
            pauses = (await session.scalars(select(PauseInterval).where(PauseInterval.program_id == p.id,
                PauseInterval.counts_as_pause.is_(True), PauseInterval.starts_on <= period.ends_on))).all()
            for pause in pauses:
                overlap_start = max(period.starts_on, pause.starts_on)
                overlap_end = min(period.ends_on, pause.ends_on or today)
                period_days -= max(0, (overlap_end - overlap_start).days + 1)
                period_elapsed -= max(0, (min(overlap_end, today) - overlap_start).days + 1)
            period_progress = round(max(0, period_elapsed) * 100 / max(1, period_days))
        result.append({"id": str(p.id), "order_id": str(p.order_id), "client_id": p.client_id, "clinic_today": today.isoformat(),
            "client_name": " ".join(filter(None, (user.first_name, user.last_name))) or "Клиент",
            "username": user.username, "dialog_url": dialog, "status": effective_status,
            "effective_status": effective_status, "lifecycle_status": p.status,
            "paid_ends_on": paid_ends_on.isoformat() if paid_ends_on else None,
            "duration_days": p.duration_days,
            "starts_on": p.starts_on.isoformat() if p.starts_on else None, "ends_on": p.ends_on.isoformat() if p.ends_on else None,
            "remaining_days": max(0, (paid_ends_on - today).days + 1) if paid_ends_on else 0,
            "progress": min(100, period_progress),
            "amount_cents": period.amount_cents if period else order.amount_cents,
            "price_set": period.price_set if period else order.price_set,
            "service_price_cents": service_version.price_cents if service_version else (order.amount_cents if order.price_set else None),
            "service_duration_days": service_version.duration_days if service_version and service_version.duration_days else 30,
            "upcoming_unpaid_periods": upcoming_unpaid,
            "payment_status": period.payment_status if period else "unpaid", "current_period_id": str(period.id) if period else None,
            "payment_confirmed_by_admin": bool(period and period.payment_status == "paid" and period.payment_source == "manual" and period.payment_marked_by is not None),
            "next_review_at": p.next_review_at.isoformat() if p.next_review_at else None})
    return {"programs": result, "counts": counts}


@router.get("/{program_id}/periods")
async def program_periods(program_id: uuid.UUID, admin: AdminUser = Depends(current_admin),
                          session: AsyncSession = Depends(get_session)) -> dict:
    owner(admin)
    if not await session.get(Program, program_id):
        raise HTTPException(404, "Сопровождение не найдено")
    rows = (await session.scalars(select(ProgramPeriod).where(ProgramPeriod.program_id == program_id)
                                  .order_by(ProgramPeriod.starts_on.desc(), ProgramPeriod.created_at.desc()))).all()
    return {"periods": [period_data(p) for p in rows]}


@router.post("/{program_id}/start")
async def start_program(program_id: uuid.UUID, payload: StartProgramPayload,
                        admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session),
                        request: Request = None) -> dict:
    owner(admin)
    program = await locked_program(session, program_id)
    if program.status != "awaiting_start":
        raise HTTPException(409, "Сопровождение уже назначено")
    order = await session.get(Order, program.order_id)
    if not order or order.request_status in {"rejected", "canceled"}:
        raise HTTPException(409, "Заявка закрыта")
    zone = await zone_for(session, request)
    today = now_utc().astimezone(zone).date()
    end = period_end(payload.starts_on, payload.duration_days, payload.ends_on, program.duration_days)
    if payload.starts_on < today:
        raise HTTPException(400, "Дата начала не может быть в прошлом")
    program.starts_on, program.ends_on = payload.starts_on, end
    program.duration_days = (end - payload.starts_on).days + 1
    program.schedule_revision += 1
    amount = payload.amount_cents if payload.amount_cents is not None else (order.amount_cents if order.price_set else None)
    period = await latest_period(session, program.id)
    if period and program.starts_on:
        period.starts_on, period.ends_on, period.amount_cents = payload.starts_on, end, amount or 0
        period.price_set = amount is not None
        if (period.payment_status != payload.payment_status or
                payload.payment_status == "paid" and (period.payment_source != "manual" or period.payment_marked_by is None)):
            period.payment_status = payload.payment_status
            period.payment_marked_at, period.payment_marked_by = now_utc(), admin.id
            period.payment_paid_at = period.payment_marked_at if payload.payment_status == "paid" else None
            period.payment_source = "manual"
    else:
        period = add_period(session, program, admin, payload.starts_on, end, amount, payload.payment_status)
    await session.flush()
    order.request_status = "accepted"
    if payload.starts_on == today:
        try:
            await activate(session, program, zone)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
    else:
        order.service_state, order.updated_at = "awaiting_start", now_utc()
    session.add(ProgramHistory(program_id=program.id, event_type="program.start",
                               actor_admin_id=admin.id, detail=period_data(period)))
    await session.commit()
    return {"id": str(program.id), "status": program.status, "starts_on": program.starts_on.isoformat(), "ends_on": program.ends_on.isoformat()}


@router.post("/{program_id}/extend")
async def extend_program(program_id: uuid.UUID, payload: ExtendProgramPayload,
                         idempotency_key: str = Header(alias="Idempotency-Key", min_length=16, max_length=128),
                         admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session),
                         request: Request = None) -> dict:
    owner(admin)
    program = await locked_program(session, program_id)
    fingerprint = hashlib.sha256(json.dumps(payload.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()
    existing = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.program_id == program.id,
                                                               ProgramPeriod.request_key == idempotency_key))
    if existing:
        if existing.request_fingerprint != fingerprint:
            raise HTTPException(409, "Ключ запроса уже использован для другого продления")
        return {"id": str(program.id), "status": program.status, "period": period_data(existing), "reused": True}
    if program.status not in {"active", "paused", "completed"}:
        raise HTTPException(409, "Сопровождение нельзя продлить")
    zone = await zone_for(session, request)
    today = now_utc().astimezone(zone).date()
    restarting = program.status == "completed"
    if not restarting and not program.ends_on:
        raise HTTPException(409, "Дата окончания сопровождения не задана")
    start = today if restarting else program.ends_on + timedelta(days=1)
    base_price, base_days = await service_tariff(session, program)
    end = period_end(start, payload.duration_days, payload.ends_on, base_days)
    days = (end - start).days + 1
    if not restarting and program.duration_days + days > 36500:
        raise HTTPException(400, "Превышена допустимая продолжительность")
    amount = payload.amount_cents if payload.amount_cents is not None else (
        (base_price * days + base_days // 2) // base_days if base_price is not None else None)
    if amount is not None and amount > 100_000_000:
        raise HTTPException(400, "Превышена допустимая стоимость периода")
    period = add_period(session, program, admin, start, end, amount, payload.payment_status, idempotency_key, fingerprint)
    program.schedule_revision += 1
    if restarting:
        program.starts_on, program.ends_on, program.duration_days = start, end, days
        program.status = "awaiting_start"
        await session.flush()
        if start <= today:
            try:
                await activate(session, program, zone, notify_started=False)
            except ValueError as error:
                raise HTTPException(409, str(error)) from error
    else:
        program.ends_on = end
        program.duration_days += days
        if program.status == "active":
            await schedule_tasks(session, program, program.starts_on, end, zone)
            await reschedule(session, program, zone)
    program.updated_at = now_utc()
    await queue_program_attachment(session, program, now_utc(), zone)
    await queue_confirmed_extension(session, program, period)
    session.add(ProgramHistory(program_id=program.id, event_type="program.extend",
                               actor_admin_id=admin.id, detail=period_data(period)))
    await session.commit()
    return {"id": str(program.id), "status": program.status, "period": period_data(period), "reused": False}


@router.patch("/{program_id}/periods/{period_id}/payment")
async def update_period_payment(program_id: uuid.UUID, period_id: uuid.UUID, payload: PeriodPaymentPayload,
                                admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session),
                                request: Request = None) -> dict:
    owner(admin)
    program = await locked_program(session, program_id)
    period = await session.scalar(select(ProgramPeriod).where(ProgramPeriod.id == period_id,
        ProgramPeriod.program_id == program.id).with_for_update())
    if not period:
        raise HTTPException(404, "Период не найден")
    if (period.payment_status != payload.payment_status or
            payload.payment_status == "paid" and (period.payment_source != "manual" or period.payment_marked_by is None)):
        before = period.payment_status
        prior_paid_at = period.payment_paid_at
        period.payment_status, period.payment_source = payload.payment_status, "manual"
        period.payment_marked_at, period.payment_marked_by = now_utc(), admin.id
        period.payment_paid_at = period.payment_marked_at if payload.payment_status == "paid" else None
        session.add(ProgramHistory(program_id=program.id, event_type="program.period.payment", actor_admin_id=admin.id,
            detail={"period_id": str(period.id), "before": before, "after": period.payment_status,
                    "previous_paid_at": prior_paid_at.isoformat() if prior_paid_at else None,
                    "paid_at": period.payment_paid_at.isoformat() if period.payment_paid_at else None}))
        first = await cycle_period(session, program)
        if (payload.payment_status == "paid" and program.status in {"active", "paused"}
                and (period.request_key is not None or first and period.id != first.id)):
            await queue_confirmed_extension(session, program, period)
        if program.status == "active":
            program.schedule_revision += 1
            zone = await zone_for(session, request)
            await reschedule(session, program, zone)
            await queue_program_attachment(session, program, now_utc(), zone)
    await session.commit()
    return period_data(period)


@router.post("/{program_id}/pause")
async def pause_program(program_id: uuid.UUID, admin: AdminUser = Depends(require_admin_csrf),
                        session: AsyncSession = Depends(get_session), request: Request = None) -> dict:
    owner(admin)
    program = await locked_program(session, program_id)
    if program.status != "active":
        raise HTTPException(409, "Программу нельзя приостановить")
    today = now_utc().astimezone(await zone_for(session, request)).date()
    session.add(PauseInterval(id=uuid.uuid4(), program_id=program.id, starts_on=today, created_by_admin_id=admin.id))
    program.status, program.updated_at = "paused", now_utc()
    program.schedule_revision += 1
    await cancel_scheduled_jobs(session, program.id)
    order = await session.get(Order, program.order_id)
    if order:
        order.service_state, order.updated_at = "paused", now_utc()
    session.add(ProgramHistory(program_id=program.id, event_type="program.pause", actor_admin_id=admin.id,
                               detail={"starts_on": today.isoformat()}))
    await session.commit()
    return {"id": str(program.id), "status": program.status}


@router.post("/{program_id}/resume")
async def resume_program(program_id: uuid.UUID, admin: AdminUser = Depends(require_admin_csrf),
                         session: AsyncSession = Depends(get_session), request: Request = None) -> dict:
    owner(admin)
    program = await locked_program(session, program_id)
    if program.status != "paused":
        raise HTTPException(409, "Программу нельзя возобновить")
    pause = await session.scalar(select(PauseInterval).where(PauseInterval.program_id == program.id,
        PauseInterval.ends_on.is_(None)).order_by(PauseInterval.starts_on.desc()).limit(1).with_for_update())
    if not pause:
        raise HTTPException(409, "Период паузы не найден")
    zone = await zone_for(session, request)
    today = now_utc().astimezone(zone).date()
    days = max(0, (today - pause.starts_on).days)
    pause_start = pause.starts_on
    pause.ends_on = today - timedelta(days=1) if days else pause.starts_on
    pause.counts_as_pause = bool(days)
    if program.ends_on:
        program.ends_on += timedelta(days=days)
    if days:
        cycle = await cycle_period(session, program)
        query = select(ProgramPeriod).where(ProgramPeriod.program_id == program.id, ProgramPeriod.ends_on >= pause_start)
        if cycle:
            query = query.where(ProgramPeriod.created_at >= cycle.created_at)
        periods = (await session.scalars(query.with_for_update())).all()
        for p in periods:
            if p.starts_on > pause_start:
                p.starts_on += timedelta(days=days)
            p.ends_on += timedelta(days=days)
        tasks = (await session.scalars(select(TaskInstance).where(TaskInstance.program_id == program.id,
            TaskInstance.status == "pending").with_for_update())).all()
        for task in tasks:
            if task.due_at.astimezone(zone).date() >= pause_start:
                task.due_at = (task.due_at.astimezone(zone) + timedelta(days=days)).astimezone(timezone.utc)
                task.updated_at = now_utc()
        if program.next_review_at:
            program.next_review_at += timedelta(days=days)
    program.status, program.updated_at = "active", now_utc()
    program.schedule_revision += 1
    order = await session.get(Order, program.order_id)
    if order:
        order.service_state, order.updated_at = "active", now_utc()
    if program.starts_on and program.ends_on:
        await schedule_tasks(session, program, program.starts_on, program.ends_on, zone)
    await reschedule(session, program, zone)
    await queue_program_attachment(session, program, now_utc(), zone)
    session.add(ProgramHistory(program_id=program.id, event_type="program.resume", actor_admin_id=admin.id,
                               detail={"paused_days": days}))
    await session.commit()
    return {"id": str(program.id), "status": program.status, "ends_on": program.ends_on.isoformat() if program.ends_on else None}


@router.post("/{program_id}/finish")
async def finish_program(program_id: uuid.UUID, admin: AdminUser = Depends(require_admin_csrf),
                         session: AsyncSession = Depends(get_session), request: Request = None) -> dict:
    owner(admin)
    program = await locked_program(session, program_id)
    if program.status not in {"active", "paused", "awaiting_start"}:
        raise HTTPException(409, "Программу нельзя завершить")
    today = now_utc().astimezone(await zone_for(session, request)).date()
    if program.starts_on and program.starts_on <= today and program.ends_on:
        program.ends_on = min(today, program.ends_on)
    if program.status == "paused":
        pause = await session.scalar(select(PauseInterval).where(PauseInterval.program_id == program.id,
            PauseInterval.ends_on.is_(None)).with_for_update())
        if pause:
            pause.counts_as_pause = today > pause.starts_on
            pause.ends_on = today - timedelta(days=1) if pause.counts_as_pause else pause.starts_on
    await complete(session, program, automatic=False, actual_ends_on=today)
    session.add(ProgramHistory(program_id=program.id, event_type="program.finish", actor_admin_id=admin.id,
                               detail={"ends_on": today.isoformat()}))
    await session.commit()
    return {"id": str(program.id), "status": program.status}
