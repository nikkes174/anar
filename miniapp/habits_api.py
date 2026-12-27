from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.auth import current_admin, current_client, require_admin_csrf
from miniapp.habit_access import habit_access_conditions, require_habit_access
from miniapp.db import get_session
from miniapp.clinic_time import CLINIC_TIMEZONE
from miniapp.habit_service import (
    ICONS, MAX_DATE, MIN_DATE, Frequency, archive_habit, create_habit, habit_view, load_data,
    is_active, local_today, locked_habit, set_mark, statistics, update_habit, week_view,
)
from miniapp.models import AdminUser, User

client_router = APIRouter(prefix="/api/miniapp/habits", tags=["client-habits"])
admin_router = APIRouter(prefix="/api/admin", tags=["admin-habits"])


class HabitFields(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    icon: str = "check"
    frequency: Frequency
    daily_goal: int | None = Field(default=None, ge=1, le=99)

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
    daily_goal: int = Field(default=1, ge=1, le=99)


class MarkPayload(BaseModel):
    completed: bool | None = None
    delta: int | None = Field(default=None, ge=-1, le=1)


def checked_date(value: date | None, today: date) -> date:
    day = value or today
    if not MIN_DATE <= day <= MAX_DATE:
        raise HTTPException(400, "Некорректная дата")
    return day


def owner(admin: AdminUser) -> None:
    if admin.role != "owner":
        raise HTTPException(403, "Недостаточно прав")




async def admin_client(session: AsyncSession, user_id: int, *, require_access: bool = False) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Клиент не найден")
    if require_access:
        await require_habit_access(session, user.id, lock=True)
    return user


async def tracker(session: AsyncSession, user: User, day: date | None, viewer: str) -> dict:
    today = local_today(CLINIC_TIMEZONE)
    selected = checked_date(day, today)
    first = selected - timedelta(days=selected.weekday())
    habits, rules, marks = await load_data(session, [user.id], first, first + timedelta(days=6))
    return {"today": today.isoformat(), "timezone": CLINIC_TIMEZONE, "date": selected.isoformat(),
            "habits": [habit_view(habit, rules[habit.id], marks[habit.id], selected, viewer, today) for habit in habits],
            "week": week_view(habits, rules, marks, selected)}


async def stats(session: AsyncSession, user: User, period: str, habit_id: UUID | None) -> dict:
    today = local_today(CLINIC_TIMEZONE)
    mark_from = today - timedelta(days=int(period) - 1) if period in {"7", "30"} else None
    habits, rules, marks = await load_data(session, [user.id], mark_from, today)
    return statistics(habits, rules, marks, today, period, habit_id)


@client_router.get("")
async def client_tracker(day: date | None = Query(default=None, alias="date"),
                         user: User = Depends(current_client), session: AsyncSession = Depends(get_session)):
    await require_habit_access(session, user.id)
    return await tracker(session, user, day, "self")


@client_router.get("/stats")
async def client_stats(period: str = "7", habit_id: UUID | None = None,
                       user: User = Depends(current_client), session: AsyncSession = Depends(get_session)):
    await require_habit_access(session, user.id)
    return await stats(session, user, period, habit_id)


@client_router.post("", status_code=201)
async def client_create(payload: HabitCreate, user: User = Depends(current_client),
                        session: AsyncSession = Depends(get_session)):
    await require_habit_access(session, user.id, lock=True)
    habit, _ = await create_habit(session, user, "self", user.id, payload, local_today(CLINIC_TIMEZONE))
    await session.commit()
    return {"id": str(habit.id)}


@client_router.patch("/{habit_id}")
async def client_update(habit_id: UUID, payload: HabitFields, user: User = Depends(current_client),
                        session: AsyncSession = Depends(get_session)):
    await require_habit_access(session, user.id, lock=True)
    habit = await locked_habit(session, user.id, habit_id, "self")
    await update_habit(session, habit, payload, local_today(CLINIC_TIMEZONE))
    await session.commit()
    return {"id": str(habit.id)}


@client_router.post("/{habit_id}/archive")
async def client_archive(habit_id: UUID, user: User = Depends(current_client),
                         session: AsyncSession = Depends(get_session)):
    await require_habit_access(session, user.id, lock=True)
    habit = await locked_habit(session, user.id, habit_id, "self")
    await archive_habit(session, habit, local_today(CLINIC_TIMEZONE))
    await session.commit()
    return {"id": str(habit.id)}


@client_router.put("/{habit_id}/marks/{day}")
async def client_mark(habit_id: UUID, day: date, payload: MarkPayload, user: User = Depends(current_client),
                      session: AsyncSession = Depends(get_session)):
    await require_habit_access(session, user.id, lock=True)
    habit = await locked_habit(session, user.id, habit_id)
    result = await set_mark(session, habit, checked_date(day, local_today(CLINIC_TIMEZONE)), payload.completed,
                            local_today(CLINIC_TIMEZONE), delta=payload.delta)
    await session.commit()
    return result


@admin_router.get("/habits/clients")
async def admin_habit_clients(q: str = Query(default="", max_length=100), limit: int = Query(default=50, ge=1, le=100),
                              offset: int = Query(default=0, ge=0), admin: AdminUser = Depends(current_admin),
                              session: AsyncSession = Depends(get_session)):
    owner(admin)
    instant = datetime.now(timezone.utc)
    clinic_day = local_today(CLINIC_TIMEZONE, now=instant)
    accompaniment, consultation = habit_access_conditions(User.id, instant)
    query = select(User, accompaniment.label("accompaniment"), consultation.label("consultation")).where(
        accompaniment | consultation)
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.where(or_(User.first_name.ilike(term), User.last_name.ilike(term), User.username.ilike(term)))
    rows = (await session.execute(query.order_by(User.last_name, User.first_name, User.id).offset(offset).limit(limit))).all()
    users = [row[0] for row in rows]
    habits, rules, marks = await load_data(session, [user.id for user in users],
                                           clinic_day - timedelta(days=31), clinic_day + timedelta(days=1))
    by_user = {user.id: [] for user in users}
    for habit in habits:
        by_user[habit.user_id].append(habit)
    result = []
    for user, has_accompaniment, has_consultation in rows:
        today = clinic_day
        owned = by_user[user.id]
        active = [habit for habit in owned if is_active(habit, rules[habit.id], today)]
        result.append({"id": user.id, "name": " ".join(filter(None, [user.first_name, user.last_name])) or "Без имени",
                       "access_sources": [source for source, allowed in (("accompaniment", has_accompaniment),
                                          ("consultation", has_consultation)) if allowed],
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
    user = await admin_client(session, client_id, require_access=True)
    habit, _ = await create_habit(session, user, "doctor", admin.id, payload, local_today(CLINIC_TIMEZONE))
    await session.commit()
    return {"id": str(habit.id)}


@admin_router.patch("/clients/{client_id}/habits/{habit_id}")
async def admin_update(client_id: int, habit_id: UUID, payload: HabitFields,
                       admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)):
    owner(admin)
    await admin_client(session, client_id, require_access=True)
    habit = await locked_habit(session, client_id, habit_id, "doctor")
    await update_habit(session, habit, payload, local_today(CLINIC_TIMEZONE))
    await session.commit()
    return {"id": str(habit.id)}


@admin_router.post("/clients/{client_id}/habits/{habit_id}/archive")
async def admin_archive(client_id: int, habit_id: UUID, admin: AdminUser = Depends(require_admin_csrf),
                        session: AsyncSession = Depends(get_session)):
    owner(admin)
    await admin_client(session, client_id, require_access=True)
    habit = await locked_habit(session, client_id, habit_id, "doctor")
    await archive_habit(session, habit, local_today(CLINIC_TIMEZONE))
    await session.commit()
    return {"id": str(habit.id)}
