from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.auth import current_admin, current_client, require_admin_csrf, require_accompaniment
from miniapp.db import get_session
from miniapp.habit_service import (
    ICONS, MAX_DATE, MIN_DATE, Frequency, archive_habit, create_habit, habit_view, load_data,
    is_active, local_today, locked_habit, set_mark, statistics, update_habit, week_view,
)
from miniapp.models import AdminUser, AuditLog, User

client_router = APIRouter(prefix="/api/miniapp/habits", tags=["client-habits"])
admin_router = APIRouter(prefix="/api/admin", tags=["admin-habits"])


class HabitFields(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    icon: str = "check"
    frequency: Frequency

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Введите название привычки")
        return value.strip()

    @field_validator("icon")
    @classmethod
    def valid_icon(cls, value: str) -> str:
        if value not in ICONS:
            raise ValueError("Выберите значок")
        return value


class HabitCreate(HabitFields):
    request_id: UUID


class MarkPayload(BaseModel):
    completed: bool


def checked_date(value: date | None, today: date) -> date:
    day = value or today
    if not MIN_DATE <= day <= MAX_DATE:
        raise HTTPException(400, "Некорректная дата")
    return day


def owner(admin: AdminUser) -> None:
    if admin.role != "owner":
        raise HTTPException(403, "Недостаточно прав")


def audit(session: AsyncSession, admin: AdminUser, action: str, habit_id) -> None:
    session.add(AuditLog(admin_id=admin.id, action="habit." + action, object_type="habit",
                         object_id=str(habit_id), before_after={}))


async def admin_client(session: AsyncSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Клиент не найден")
    return user


async def tracker(session: AsyncSession, user: User, day: date | None, viewer: str) -> dict:
    today = local_today(user.timezone)
    selected = checked_date(day, today)
    first = selected - timedelta(days=selected.weekday())
    habits, rules, marks = await load_data(session, [user.id], first, first + timedelta(days=6))
    return {"today": today.isoformat(), "timezone": user.timezone, "date": selected.isoformat(),
            "habits": [habit_view(habit, rules[habit.id], marks[habit.id], selected, viewer, today) for habit in habits],
            "week": week_view(habits, rules, marks, selected)}


async def stats(session: AsyncSession, user: User, period: str, habit_id: UUID | None) -> dict:
    today = local_today(user.timezone)
    mark_from = today - timedelta(days=int(period) - 1) if period in {"7", "30"} else None
    habits, rules, marks = await load_data(session, [user.id], mark_from, today)
    return statistics(habits, rules, marks, today, period, habit_id)


@client_router.get("")
async def client_tracker(day: date | None = Query(default=None, alias="date"),
                         user: User = Depends(current_client), session: AsyncSession = Depends(get_session)):
    await require_accompaniment(user, session)
    return await tracker(session, user, day, "self")


@client_router.get("/stats")
async def client_stats(period: str = "7", habit_id: UUID | None = None,
                       user: User = Depends(current_client), session: AsyncSession = Depends(get_session)):
    await require_accompaniment(user, session)
    return await stats(session, user, period, habit_id)


@client_router.post("", status_code=201)
async def client_create(payload: HabitCreate, user: User = Depends(current_client),
                        session: AsyncSession = Depends(get_session)):
    await require_accompaniment(user, session, lock=True)
    habit, _ = await create_habit(session, user, "self", user.id, payload, local_today(user.timezone))
    await session.commit()
    return {"id": str(habit.id)}


@client_router.patch("/{habit_id}")
async def client_update(habit_id: UUID, payload: HabitFields, user: User = Depends(current_client),
                        session: AsyncSession = Depends(get_session)):
    await require_accompaniment(user, session, lock=True)
    habit = await locked_habit(session, user.id, habit_id, "self")
    await update_habit(session, habit, payload, local_today(user.timezone))
    await session.commit()
    return {"id": str(habit.id)}


@client_router.post("/{habit_id}/archive")
async def client_archive(habit_id: UUID, user: User = Depends(current_client),
                         session: AsyncSession = Depends(get_session)):
    await require_accompaniment(user, session, lock=True)
    habit = await locked_habit(session, user.id, habit_id, "self")
    await archive_habit(session, habit, local_today(user.timezone))
    await session.commit()
    return {"id": str(habit.id)}


@client_router.put("/{habit_id}/marks/{day}")
async def client_mark(habit_id: UUID, day: date, payload: MarkPayload, user: User = Depends(current_client),
                      session: AsyncSession = Depends(get_session)):
    await require_accompaniment(user, session, lock=True)
    habit = await locked_habit(session, user.id, habit_id)
    await set_mark(session, habit, checked_date(day, local_today(user.timezone)), payload.completed, local_today(user.timezone))
    await session.commit()
    return {"completed": payload.completed}


@admin_router.get("/habits/clients")
async def admin_habit_clients(q: str = Query(default="", max_length=100), limit: int = Query(default=50, ge=1, le=100),
                              offset: int = Query(default=0, ge=0), admin: AdminUser = Depends(current_admin),
                              session: AsyncSession = Depends(get_session)):
    owner(admin)
    query = select(User)
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.where(or_(User.first_name.ilike(term), User.last_name.ilike(term), User.username.ilike(term)))
    users = list((await session.scalars(query.order_by(User.last_name, User.first_name, User.id).offset(offset).limit(limit))).all())
    utc_day = datetime.now(timezone.utc).date()
    habits, rules, marks = await load_data(session, [user.id for user in users],
                                           utc_day - timedelta(days=31), utc_day + timedelta(days=1))
    by_user = {user.id: [] for user in users}
    for habit in habits:
        by_user[habit.user_id].append(habit)
    result = []
    for user in users:
        today = local_today(user.timezone)
        owned = by_user[user.id]
        active = [habit for habit in owned if is_active(habit, rules[habit.id], today)]
        result.append({"id": user.id, "name": " ".join(filter(None, [user.first_name, user.last_name])) or "Без имени",
                       "active_count": len(active), "doctor_count": sum(habit.source == "doctor" for habit in active),
                       "progress_7": statistics(owned, rules, marks, today, "7")["summary"]["percent"],
                       "progress_30": statistics(owned, rules, marks, today, "30")["summary"]["percent"]})
    return {"clients": result}


@admin_router.get("/clients/{client_id}/habits")
async def admin_tracker(client_id: int, day: date | None = Query(default=None, alias="date"),
                        admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)):
    owner(admin)
    return await tracker(session, await admin_client(session, client_id), day, "doctor")


@admin_router.get("/clients/{client_id}/habits/stats")
async def admin_stats(client_id: int, period: str = "7", habit_id: UUID | None = None,
                      admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)):
    owner(admin)
    return await stats(session, await admin_client(session, client_id), period, habit_id)


@admin_router.post("/clients/{client_id}/habits", status_code=201)
async def admin_create(client_id: int, payload: HabitCreate, admin: AdminUser = Depends(require_admin_csrf),
                       session: AsyncSession = Depends(get_session)):
    owner(admin)
    user = await admin_client(session, client_id)
    habit, created = await create_habit(session, user, "doctor", admin.id, payload, local_today(user.timezone))
    if created:
        audit(session, admin, "assign", habit.id)
    await session.commit()
    return {"id": str(habit.id)}


@admin_router.patch("/clients/{client_id}/habits/{habit_id}")
async def admin_update(client_id: int, habit_id: UUID, payload: HabitFields,
                       admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)):
    owner(admin)
    user = await admin_client(session, client_id)
    habit = await locked_habit(session, client_id, habit_id, "doctor")
    await update_habit(session, habit, payload, local_today(user.timezone))
    audit(session, admin, "update", habit.id)
    await session.commit()
    return {"id": str(habit.id)}


@admin_router.post("/clients/{client_id}/habits/{habit_id}/archive")
async def admin_archive(client_id: int, habit_id: UUID, admin: AdminUser = Depends(require_admin_csrf),
                        session: AsyncSession = Depends(get_session)):
    owner(admin)
    user = await admin_client(session, client_id)
    habit = await locked_habit(session, client_id, habit_id, "doctor")
    await archive_habit(session, habit, local_today(user.timezone))
    audit(session, admin, "archive", habit.id)
    await session.commit()
    return {"id": str(habit.id)}
