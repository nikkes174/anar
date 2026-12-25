from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import and_, exists, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.auth import current_client, require_cabinet
from miniapp.config import CoreSettings
from miniapp.db import get_session
from miniapp.jobs import enqueue_job
from miniapp.models import (
    AccessGrant,
    BookingReservation,
    CheckIn,
    Consultation,
    ConsultationChangeRequest,
    ConsultationHistory,
    Order,
    PauseInterval,
    Program,
    ProgramPeriod,
    ProgramRenewalRequest,
    Resource,
    ResourceAssignment,
    Service,
    ServiceVersion,
    TaskEvent,
    TaskInstance,
    User,
)
from miniapp.programs import clinic_zone, cycle_period, latest_period


router = APIRouter(prefix="/api/miniapp/cabinet", tags=["client-cabinet"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise HTTPException(status_code=400, detail="В профиле указан некорректный часовой пояс") from error


def _local_time(value: datetime | None, zone: ZoneInfo) -> dict[str, str] | None:
    if value is None:
        return None
    local = value.astimezone(zone)
    return {"at": local.isoformat(), "date": local.date().isoformat(), "time": local.strftime("%H:%M"), "timezone": zone.key}


async def _appointments(session: AsyncSession, user_id: int, zone: ZoneInfo) -> list[dict[str, object]]:
    rows = (await session.execute(
        select(Consultation, BookingReservation, Order, ServiceVersion)
        .outerjoin(BookingReservation, BookingReservation.id == Consultation.reservation_id)
        .outerjoin(Order, Order.id == Consultation.order_id)
        .outerjoin(ServiceVersion, and_(ServiceVersion.service_id == Order.service_id, ServiceVersion.version == Order.service_version))
        .where(Consultation.client_id == user_id)
        .order_by(BookingReservation.starts_at.nullslast(), Consultation.created_at.desc())
    )).all()
    result = []
    for consultation, reservation, order, version in rows:
        history = (await session.scalars(select(ConsultationHistory).where(ConsultationHistory.consultation_id == consultation.id).order_by(ConsultationHistory.created_at))).all()
        result.append({
            "id": str(consultation.id),
            "status": consultation.status,
            "service": version.title if version else "Разовая консультация",
            "starts_at": _local_time(reservation.starts_at, zone) if reservation else None,
            "ends_at": _local_time(reservation.ends_at, zone) if reservation else None,
            "instructions": consultation.meeting_instructions,
            "order_id": str(order.id) if order else None,
            "history": [{"action": item.action, "at": item.created_at.isoformat(), "old_reservation_id": str(item.old_reservation_id) if item.old_reservation_id else None,
                         "new_reservation_id": str(item.new_reservation_id) if item.new_reservation_id else None} for item in history],
        })
    return result


async def _owned_programs(session: AsyncSession, user_id: int) -> list[Program]:
    now = _utcnow()
    return (await session.scalars(
        select(Program).join(AccessGrant, and_(
            AccessGrant.order_id == Program.order_id,
            AccessGrant.client_id == user_id,
            AccessGrant.grant_type == "accompaniment",
            AccessGrant.status == "active",
            AccessGrant.starts_at <= now,
            (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > now) | (Program.status.in_(("completed", "terminated"))),
        )).where(Program.client_id == user_id).order_by(Program.created_at.desc())
    )).all()


def _program_expired(program: Program, today: date) -> bool:
    return program.ends_on is not None and today > program.ends_on


async def _clinic_today(session: AsyncSession) -> date:
    zone = await clinic_zone(session, CoreSettings.load().clinic_timezone)
    return _utcnow().astimezone(zone).date()


async def _program_day(session: AsyncSession, program: Program, today: date) -> int | None:
    if program.starts_on is None:
        return None
    end = min(today, program.ends_on) if program.ends_on else today
    if end < program.starts_on:
        return 0
    elapsed = (end - program.starts_on).days + 1
    pauses = (await session.scalars(select(PauseInterval).where(PauseInterval.program_id == program.id,
        PauseInterval.starts_on >= program.starts_on, PauseInterval.counts_as_pause.is_(True)))).all()
    paused_days = 0
    for pause in pauses:
        if pause.starts_on > end:
            continue
        pause_end = min(end, pause.ends_on or end)
        if pause_end >= pause.starts_on:
            paused_days += (pause_end - pause.starts_on).days + 1
    return max(0, min(program.duration_days, elapsed - paused_days))


@router.get("/summary")
async def cabinet_summary(user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    zone = _zone(user.timezone)
    appointments = await _appointments(session, user.id, zone)
    now = _utcnow()
    upcoming = next((item for item in appointments if item["starts_at"] and datetime.fromisoformat(item["starts_at"]["at"]) >= now and item["status"] == "scheduled"), None)
    programs = await _owned_programs(session, user.id)
    active = next((item for item in programs if item.status in {"active", "paused"}), None)
    if active is None:
        active = next((item for item in programs if item.status == "awaiting_start"), None)
    if active is None:
        active = next((item for item in programs if item.status in {"completed", "terminated"}), None)
    due_tasks: list[dict[str, object]] = []
    clinic_today = await _clinic_today(session)
    if active and active.status == "active" and not _program_expired(active, clinic_today):
        cycle = await cycle_period(session, active)
        due_tasks = (await session.execute(
            select(TaskInstance.id, TaskInstance.title, TaskInstance.due_at, TaskInstance.status)
            .where(TaskInstance.program_id == active.id, TaskInstance.due_at <= now, TaskInstance.status != "canceled")
            .where(or_(TaskInstance.period_id == cycle.id, TaskInstance.period_id.is_(None)) if cycle else True)
            .order_by(TaskInstance.due_at)
            .limit(20)
        )).all()
    return {
        "next_appointment": upcoming,
        "program": {
            "id": str(active.id),
            "status": "completed" if active.status == "active" and _program_expired(active, clinic_today) else active.status,
            "starts_on": active.starts_on.isoformat() if active.starts_on else None,
            "ends_on": active.ends_on.isoformat() if active.ends_on else None,
            "day": await _program_day(session, active, clinic_today),
            "duration_days": active.duration_days,
            "next_review_at": _local_time(active.next_review_at, zone),
        } if active else None,
        "tasks_today": [{"id": str(row.id), "title": row.title, "due_at": _local_time(row.due_at, zone), "status": row.status} for row in due_tasks],
    }


@router.get("/appointments")
async def cabinet_appointments(user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    return {"appointments": await _appointments(session, user.id, _zone(user.timezone))}


@router.get("/orders")
async def cabinet_orders(user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    rows = (await session.execute(
        select(Order, Service, ServiceVersion)
        .join(Service, Service.id == Order.service_id)
        .join(ServiceVersion, and_(ServiceVersion.service_id == Order.service_id, ServiceVersion.version == Order.service_version))
        .where(Order.client_id == user.id)
        .order_by(Order.created_at.desc())
    )).all()
    return {"orders": [
        {"id": str(order.id), "service_id": service.id, "service_type": service.service_type,
         "title": version.title, "amount_cents": order.amount_cents, "currency": order.currency,
         "request_status": order.request_status, "service_status": order.service_state,
         "created_at": order.created_at.isoformat() if order.created_at else None}
        for order, service, version in rows
    ]}


class ConsultationChangePayload(BaseModel):
    request_type: str = Field(pattern="^(reschedule|cancel)$")


@router.post("/appointments/{consultation_id}/requests", status_code=201)
async def request_consultation_change(
    consultation_id: uuid.UUID,
    payload: ConsultationChangePayload,
    user: User = Depends(current_client),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    await require_cabinet(user, session)
    consultation = await session.scalar(select(Consultation).where(
        Consultation.id == consultation_id, Consultation.client_id == user.id,
    ).with_for_update())
    if consultation is None or consultation.order_id is None:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    reservation = await session.get(BookingReservation, consultation.reservation_id) if consultation.reservation_id else None
    grant = await session.scalar(select(AccessGrant.id).where(
        AccessGrant.order_id == consultation.order_id, AccessGrant.client_id == user.id,
        AccessGrant.grant_type == "consultation", AccessGrant.status == "active",
        AccessGrant.starts_at <= _utcnow(), (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > _utcnow()),
    ))
    if grant is None:
        raise HTTPException(status_code=403, detail="Нет доступа к этой записи")
    if consultation.status not in {"scheduled", "moved"} or reservation is None or reservation.starts_at <= _utcnow():
        raise HTTPException(status_code=409, detail="Для этой записи запросить перенос или отмену нельзя")
    existing = await session.scalar(select(ConsultationChangeRequest).where(
        ConsultationChangeRequest.consultation_id == consultation.id,
        ConsultationChangeRequest.status == "pending",
    ))
    if existing:
        return {"id": str(existing.id), "request_type": existing.request_type, "status": existing.status, "reused": True}
    change_request = ConsultationChangeRequest(
        id=uuid.uuid4(), consultation_id=consultation.id, order_id=consultation.order_id,
        client_id=user.id, request_type=payload.request_type, status="pending",
    )
    session.add(change_request)
    try:
        await session.flush()
        await enqueue_job(
            session, job_type="admin_consultation_change_request",
            payload={"change_request_id": str(change_request.id)}, run_at=_utcnow(),
            idempotency_key=f"consultation-change-request:{change_request.id}",
        )
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        existing = await session.scalar(select(ConsultationChangeRequest).where(
            ConsultationChangeRequest.consultation_id == consultation_id,
            ConsultationChangeRequest.status == "pending",
        ))
        if existing is None:
            raise HTTPException(status_code=409, detail="Запрос уже изменён. Обновите состояние записи") from error
        return {"id": str(existing.id), "request_type": existing.request_type, "status": existing.status, "reused": True}
    return {"id": str(change_request.id), "request_type": change_request.request_type, "status": change_request.status, "reused": False}


@router.get("/tasks")
async def cabinet_tasks(user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    programs = await _owned_programs(session, user.id)
    program_ids = [program.id for program in programs]
    if not program_ids:
        return {"tasks": [], "empty": True}
    zone = _zone(user.timezone)
    today = await _clinic_today(session)
    program_by_id = {program.id: program for program in programs}
    cycles = {program.id: await cycle_period(session, program) for program in programs}
    rows = (await session.scalars(
        select(TaskInstance).where(TaskInstance.program_id.in_(program_ids)).order_by(TaskInstance.due_at)
    )).all()
    return {"tasks": [
        {"id": str(task.id), "program_id": str(task.program_id), "title": task.title, "description": task.description,
         "due_at": _local_time(task.due_at, zone), "status": task.status,
         "locked": program_by_id[task.program_id].status != "active" or _program_expired(program_by_id[task.program_id], today)
                   or (task.period_id is not None and (cycles[task.program_id] is None or task.period_id != cycles[task.program_id].id))}
        for task in rows
    ], "empty": not rows}


class TaskResultPayload(BaseModel):
    status: str = Field(pattern="^(done|not_done|skipped)$")


@router.patch("/tasks/{task_id}")
async def update_task_result(task_id: uuid.UUID, payload: TaskResultPayload, user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    await session.commit()
    task = await session.scalar(
        select(TaskInstance)
        .join(Program, Program.id == TaskInstance.program_id)
        .join(AccessGrant, and_(
            AccessGrant.order_id == Program.order_id,
            AccessGrant.client_id == user.id,
            AccessGrant.grant_type == "accompaniment",
            AccessGrant.status == "active",
            AccessGrant.starts_at <= _utcnow(),
            (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > _utcnow()),
        ))
        .where(TaskInstance.id == task_id, Program.client_id == user.id)
        .with_for_update()
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    program = await session.scalar(select(Program).where(Program.id == task.program_id))
    today = await _clinic_today(session)
    cycle = await cycle_period(session, program) if program else None
    if (task.due_at > _utcnow() or task.status == "canceled" or program is None or program.status != "active"
            or _program_expired(program, today) or (task.period_id is not None and (not cycle or task.period_id != cycle.id))):
        raise HTTPException(status_code=409, detail="Эта задача пока недоступна")
    task.status = payload.status
    task.updated_at = _utcnow()
    session.add(TaskEvent(id=uuid.uuid4(), task_instance_id=task.id, actor_user_id=user.id, status=payload.status))
    await session.commit()
    return {"id": str(task.id), "status": task.status}


@router.get("/materials")
async def cabinet_materials(user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    unassigned = ~exists(select(ResourceAssignment.id).where(ResourceAssignment.resource_id == Resource.id))
    general = (await session.scalars(select(Resource).where(Resource.published.is_(True), unassigned))).all()
    assigned = (await session.scalars(
        select(Resource).join(ResourceAssignment, ResourceAssignment.resource_id == Resource.id)
        .outerjoin(Order, Order.id == ResourceAssignment.order_id)
        .outerjoin(Service, Service.id == Order.service_id)
        .where(
            Resource.published.is_(True), ResourceAssignment.client_id == user.id,
            or_(
                ResourceAssignment.order_id.is_(None),
                exists(select(AccessGrant.id).where(
                    AccessGrant.order_id == ResourceAssignment.order_id,
                    AccessGrant.client_id == user.id,
                    AccessGrant.grant_type == Service.service_type,
                    AccessGrant.status == "active",
                    AccessGrant.starts_at <= _utcnow(),
                    (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > _utcnow()),
                )),
            ),
        )
    )).all()
    unique = {item.id: item for item in [*general, *assigned]}
    return {"materials": [
        {"id": str(item.id), "title": item.title, "type": item.resource_type, "content": item.content if item.resource_type != "pdf" else None,
         "download_url": f"/api/miniapp/cabinet/materials/{item.id}/file" if item.resource_type == "pdf" else None,
         "version": item.version}
        for item in unique.values()
    ]}


@router.get("/materials/{resource_id}/file")
async def download_material(resource_id: uuid.UUID, request: Request, user: User = Depends(current_client), session: AsyncSession = Depends(get_session)):
    await require_cabinet(user, session)
    resource = await session.scalar(select(Resource).where(Resource.id == resource_id, Resource.resource_type == "pdf", Resource.published.is_(True)))
    if resource is None or not resource.private_storage_key:
        raise HTTPException(status_code=404, detail="Материал не найден")
    any_assignment = await session.scalar(select(ResourceAssignment.id).where(ResourceAssignment.resource_id == resource.id).limit(1))
    assigned = await session.scalar(
        select(ResourceAssignment.id)
        .outerjoin(Order, Order.id == ResourceAssignment.order_id)
        .outerjoin(Service, Service.id == Order.service_id)
        .where(ResourceAssignment.resource_id == resource.id, ResourceAssignment.client_id == user.id)
        .where(or_(
            ResourceAssignment.order_id.is_(None),
            exists(select(AccessGrant.id).where(
                AccessGrant.order_id == ResourceAssignment.order_id,
                AccessGrant.client_id == user.id,
                AccessGrant.grant_type == Service.service_type,
                AccessGrant.status == "active",
                AccessGrant.starts_at <= _utcnow(),
                (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > _utcnow()),
            )),
        ))
    )
    if any_assignment is not None and assigned is None:
        raise HTTPException(status_code=403, detail="Нет доступа к материалу")
    settings = request.app.state.settings
    root = settings.private_materials_dir.resolve()
    target = (root / resource.private_storage_key).resolve()
    if root not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="Материал не найден")
    return FileResponse(target, media_type="application/pdf", filename=f"material-{resource.id}.pdf", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/progress")
async def cabinet_progress(user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    today = await _clinic_today(session)
    programs = await _owned_programs(session, user.id)
    result = []
    for program in programs:
        cycle = await cycle_period(session, program)
        due_tasks = (await session.scalars(
            select(TaskInstance).where(TaskInstance.program_id == program.id, TaskInstance.due_at <= _utcnow(), TaskInstance.status != "canceled")
            .where(or_(TaskInstance.period_id == cycle.id, TaskInstance.period_id.is_(None)) if cycle else True)
        )).all()
        done = sum(1 for task in due_tasks if task.status == "done")
        result.append({
            "id": str(program.id),
            "status": "completed" if program.status == "active" and _program_expired(program, today) else program.status,
            "day": await _program_day(session, program, today),
            "duration_days": program.duration_days,
            "starts_on": program.starts_on.isoformat() if program.starts_on else None,
            "ends_on": program.ends_on.isoformat() if program.ends_on else None,
            "due_tasks": len(due_tasks),
            "completed_tasks": done,
            "percent": round(done * 100 / len(due_tasks)) if due_tasks else None,
        })
    return {"programs": result, "empty": not result}


class CheckInPayload(BaseModel):
    week_number: int = Field(gt=0, le=5215)
    completion_status: str = Field(pattern="^(complete|partial|not_completed)$")
    obstacle_type: str = Field(pattern="^(none|time|clarity|access|other)$")
    needs_discussion: bool = False
    needs_materials: bool = False


@router.post("/programs/{program_id}/renewal-request")
async def request_program_renewal(program_id: uuid.UUID, user: User = Depends(current_client),
                                  session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    program = await session.scalar(select(Program).where(Program.id == program_id,
        Program.client_id == user.id).with_for_update())
    if not program:
        raise HTTPException(404, "Сопровождение не найдено")
    if program.status not in {"active", "paused", "completed"}:
        raise HTTPException(409, "Запросить продление пока нельзя")
    period = await latest_period(session, program.id)
    if not period:
        raise HTTPException(409, "Период сопровождения не найден")
    existing = await session.scalar(select(ProgramRenewalRequest).where(ProgramRenewalRequest.period_id == period.id))
    if existing:
        return {"requested": True, "reused": True}
    renewal = ProgramRenewalRequest(id=uuid.uuid4(), program_id=program.id, period_id=period.id, client_id=user.id)
    session.add(renewal)
    await enqueue_job(session, job_type="admin_program_renewal_request",
        payload={"request_id": str(renewal.id), "program_id": str(program.id)}, run_at=_utcnow(),
        idempotency_key=f"program-renewal-request:{period.id}")
    await session.commit()
    return {"requested": True, "reused": False}


@router.post("/check-ins", status_code=201)
async def create_check_in(payload: CheckInPayload, user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    today = await _clinic_today(session)
    programs = await _owned_programs(session, user.id)
    program = next((item for item in programs if item.status == "active" and not _program_expired(item, today)), None)
    if program is None:
        raise HTTPException(status_code=403, detail="Нет активного сопровождения")
    if payload.week_number > (program.duration_days + 6) // 7:
        raise HTTPException(status_code=400, detail="Номер недели выходит за срок сопровождения")
    period = await cycle_period(session, program)
    period_id = period.id if period else None
    existing = await session.scalar(select(CheckIn).where(CheckIn.program_id == program.id,
        CheckIn.period_id == period_id, CheckIn.week_number == payload.week_number))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Чек-ин за эту неделю уже отправлен")
    checkin = CheckIn(
        id=uuid.uuid4(), program_id=program.id, period_id=period_id, client_id=user.id, week_number=payload.week_number,
        completion_status=payload.completion_status, obstacle_type=payload.obstacle_type,
        needs_discussion=payload.needs_discussion, needs_materials=payload.needs_materials,
    )
    session.add(checkin)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Чек-ин за эту неделю уже отправлен") from error
    return {"id": str(checkin.id), "week_number": checkin.week_number, "completion_status": checkin.completion_status,
            "obstacle_type": checkin.obstacle_type, "created_at": checkin.created_at.isoformat()}


class ProfileUpdatePayload(BaseModel):
    timezone: str | None = Field(default=None, min_length=1, max_length=100)
    notifications_enabled: bool | None = None


@router.get("/profile")
async def get_profile(user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    return {"id": user.id, "first_name": user.first_name, "last_name": user.last_name, "username": user.username,
            "timezone": user.timezone, "notifications_enabled": user.notifications_enabled}


@router.patch("/profile")
async def update_profile(payload: ProfileUpdatePayload, user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await require_cabinet(user, session)
    if payload.timezone is not None:
        _zone(payload.timezone)
        user.timezone = payload.timezone
    if payload.notifications_enabled is not None:
        user.notifications_enabled = payload.notifications_enabled
    user.updated_at = _utcnow()
    await session.commit()
    return {"id": user.id, "timezone": user.timezone, "notifications_enabled": user.notifications_enabled}
