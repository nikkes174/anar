from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.models import Habit, HabitMark, HabitSchedule, User
from miniapp.clinic_time import clinic_tz

ICONS = {"water", "walk", "sleep", "activity", "meal", "breath", "book", "check"}
DAY = timedelta(days=1)
MIN_DATE = date(1900, 1, 1)
MAX_DATE = date(2100, 12, 31)


def local_today(zone: str, now: datetime | None = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(clinic_tz()).date()


class Frequency(BaseModel):
    type: str
    weekdays: list[int] = Field(default_factory=list, max_length=7)
    interval_days: int | None = Field(default=None, ge=1, le=2147483647)
    start_date: date
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_rule(self):
        if self.type not in {"daily", "weekdays", "interval", "once"}:
            raise ValueError("Выберите периодичность")
        if not MIN_DATE <= self.start_date <= MAX_DATE or (self.end_date and not self.start_date <= self.end_date <= MAX_DATE):
            raise ValueError("Проверьте даты начала и окончания")
        if self.type == "weekdays" and (not self.weekdays or any(day not in range(7) for day in self.weekdays)):
            raise ValueError("Выберите дни недели")
        if self.type == "interval" and self.interval_days is None:
            raise ValueError("Укажите интервал в днях")
        self.weekdays = sorted(set(self.weekdays)) if self.type == "weekdays" else []
        if self.type != "interval":
            self.interval_days = None
        return self


def rule_data(rule: HabitSchedule) -> dict:
    return {"type": rule.frequency, "weekdays": rule.weekdays, "interval_days": rule.interval_days,
            "start_date": rule.start_date.isoformat(), "end_date": rule.end_date.isoformat() if rule.end_date else None}


def rule_for_day(rules: list[HabitSchedule], day: date) -> HabitSchedule | None:
    return max((rule for rule in rules if rule.effective_on <= day),
               key=lambda rule: (rule.effective_on, rule.revision), default=None)


def is_scheduled(habit: Habit, rules: list[HabitSchedule], day: date) -> bool:
    if habit.archived_on and day >= habit.archived_on:
        return False
    rule = rule_for_day(rules, day)
    if not rule or day < rule.start_date or (rule.end_date and day > rule.end_date):
        return False
    if rule.frequency == "daily":
        return True
    if rule.frequency == "weekdays":
        return day.weekday() in rule.weekdays
    if rule.frequency == "interval":
        return (day - rule.start_date).days % (rule.interval_days or 1) == 0
    return day == rule.start_date


def habit_status(habit: Habit, rules: list[HabitSchedule], today: date) -> str:
    if habit.archived_on:
        return "archived"
    rule = rule_for_day(rules, today) or min(rules, key=lambda item: item.revision)
    if today < rule.start_date:
        return "scheduled"
    if (rule.end_date and today > rule.end_date) or (rule.frequency == "once" and today > rule.start_date):
        return "completed"
    return "active"


def is_active(habit: Habit, rules: list[HabitSchedule], today: date) -> bool:
    return habit_status(habit, rules, today) == "active"


async def load_data(session: AsyncSession, user_ids: list[int], mark_from: date | None = None, mark_to: date | None = None):
    if not user_ids:
        return [], {}, {}
    habits = list((await session.scalars(select(Habit).where(Habit.user_id.in_(user_ids)).order_by(Habit.created_at, Habit.id))).all())
    ids = [habit.id for habit in habits]
    rules, marks = defaultdict(list), defaultdict(dict)
    if ids:
        for rule in (await session.scalars(select(HabitSchedule).where(HabitSchedule.habit_id.in_(ids)).order_by(HabitSchedule.effective_on, HabitSchedule.revision))).all():
            rules[rule.habit_id].append(rule)
        query = select(HabitMark).where(HabitMark.habit_id.in_(ids))
        if mark_from is not None:
            query = query.where(HabitMark.day >= mark_from)
        if mark_to is not None:
            query = query.where(HabitMark.day <= mark_to)
        for mark in (await session.scalars(query)).all():
            marks[mark.habit_id][mark.day] = mark.count
    return habits, rules, marks


def habit_view(habit: Habit, rules: list[HabitSchedule], marks: dict, day: date, viewer: str, today: date) -> dict:
    latest = max(rules, key=lambda rule: rule.revision)
    displayed = rule_for_day(rules, day) or latest
    current = rule_for_day(rules, today) or latest
    goal = displayed.daily_goal or 1
    count = int(marks.get(day, 0))
    return {"id": str(habit.id), "name": habit.name, "description": habit.description, "icon": habit.icon,
            "source": habit.source, "frequency": rule_data(latest), "archived": habit.archived_on is not None,
            "display_frequency": rule_data(displayed),
            "status": habit_status(habit, rules, today),
            "scheduled": is_scheduled(habit, rules, day), "completed": count >= goal,
            "count": count, "daily_goal": goal, "latest_daily_goal": latest.daily_goal or 1,
            "goal_effective_on": (latest.effective_on.isoformat() if latest.effective_on > today
                                  and latest.daily_goal != current.daily_goal else None),
            "can_edit": habit.archived_on is None and habit.source == viewer}


def week_view(habits, rules, marks, selected: date) -> list[dict]:
    first = selected - timedelta(days=selected.weekday())
    result = []
    for offset in range(7):
        day = first + timedelta(days=offset)
        planned = [habit for habit in habits if is_scheduled(habit, rules[habit.id], day)]
        goals = [(int(marks[habit.id].get(day, 0)), rule_for_day(rules[habit.id], day).daily_goal or 1) for habit in planned]
        result.append({"date": day.isoformat(), "scheduled": len(planned),
                       "completed": sum(count >= goal for count, goal in goals),
                       "count": sum(count for count, _ in goals), "daily_goal": sum(goal for _, goal in goals)})
    return result


def _summary(history: list[dict], today: date) -> dict:
    scheduled = len(history)
    completed = sum(row["completed"] for row in history)
    missed = sum(not row["completed"] and row["date"] < today.isoformat() for row in history)
    streak = best = 0
    for row in history:
        if row["completed"]:
            streak += 1
            best = max(best, streak)
        elif row["date"] < today.isoformat():
            streak = 0
    measurable = [row for row in history if row["completed"] or row["date"] < today.isoformat()
                  or row.get("count", 0) > 0]
    performed = sum(row.get("count", int(row["completed"])) for row in measurable)
    planned = sum(row.get("daily_goal", 1) for row in measurable)
    return {"scheduled": scheduled, "completed": completed, "missed": missed, "performed": performed, "planned": planned,
            "percent": round(100 * performed / planned) if planned else 0,
            "current_streak": streak, "best_streak": best}


def statistics(habits, rules, marks, today: date, period: str, habit_id=None) -> dict:
    if period not in {"7", "30", "all"}:
        raise HTTPException(400, "Некорректный период")
    if habit_id is not None:
        habits = [habit for habit in habits if habit.id == habit_id]
        if not habits:
            raise HTTPException(404, "Привычка не найдена")
    start = today - timedelta(days=int(period) - 1) if period != "all" else min(
        (rule.start_date for habit in habits for rule in rules[habit.id]), default=today)
    start = min(start, today)
    activity = {}
    items = []
    day_count = (today - start).days + 1
    for habit in habits:
        history = []
        for offset in range(day_count):
            day = start + timedelta(days=offset)
            if not is_scheduled(habit, rules[habit.id], day):
                continue
            key = day.isoformat()
            count = int(marks[habit.id].get(day, 0))
            goal = rule_for_day(rules[habit.id], day).daily_goal or 1
            completed = count >= goal
            history.append({"date": key, "completed": completed, "count": count, "daily_goal": goal,
                            "percent": round(100 * count / goal)})
            entry = activity.setdefault(key, {"date": key, "scheduled": 0, "completed": 0, "missed": 0, "count": 0, "daily_goal": 0})
            entry["count"] += count
            entry["daily_goal"] += goal
            entry["scheduled"] += 1
            entry["completed"] += int(completed)
            entry["missed"] += int(not completed and day < today)
        items.append({"id": str(habit.id), "name": habit.name, "summary": _summary(history, today), "history": history})
    # Aggregate streaks count scheduled days on which all planned habits were completed.
    ordered = [activity[key] for key in sorted(activity)]
    aggregate = _summary([{"date": row["date"], "completed": row["completed"] == row["scheduled"]} for row in ordered], today)
    completed = sum(row["completed"] for row in ordered)
    missed = sum(row["missed"] for row in ordered)
    performed = sum(item["summary"]["performed"] for item in items)
    planned = sum(item["summary"]["planned"] for item in items)
    aggregate.update(scheduled=sum(row["scheduled"] for row in ordered), completed=completed, missed=missed,
                     performed=performed, planned=planned, percent=round(100 * performed / planned) if planned else 0)
    return {"today": today.isoformat(), "period": period, "summary": aggregate, "activity": ordered, "habits": items}


async def create_habit(session: AsyncSession, user: User, source: str, author_id: int, payload, today: date) -> tuple[Habit, bool]:
    from uuid import uuid4
    identifier = uuid4()
    fingerprint = hashlib.sha256(json.dumps(
        {"name": payload.name.strip(), "description": payload.description.strip(), "icon": payload.icon,
         "frequency": payload.frequency.model_dump(mode="json"),
         **({"daily_goal": payload.daily_goal} if payload.daily_goal != 1 else {})},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    ).encode()).hexdigest()
    statement = insert(Habit).values(id=identifier, user_id=user.id, request_id=payload.request_id, source=source,
        request_fingerprint=fingerprint,
        created_by_user_id=author_id if source == "self" else None,
        created_by_admin_id=author_id if source == "doctor" else None,
        name=payload.name.strip(), description=payload.description.strip(), icon=payload.icon)
    created = await session.scalar(statement.on_conflict_do_nothing(index_elements=["user_id", "request_id"]).returning(Habit.id))
    if created is None:
        existing = await session.scalar(select(Habit).where(Habit.user_id == user.id, Habit.request_id == payload.request_id))
        if existing is None or existing.source != source or existing.request_fingerprint != fingerprint:
            raise HTTPException(409, "Запрос уже использован. Обновите список привычек.")
        return existing, False
    frequency = payload.frequency
    session.add(HabitSchedule(habit_id=identifier, revision=1, effective_on=min(today, frequency.start_date),
        frequency=frequency.type, weekdays=frequency.weekdays, interval_days=frequency.interval_days,
        start_date=frequency.start_date, end_date=frequency.end_date, daily_goal=payload.daily_goal))
    await session.flush()
    return await session.get(Habit, identifier), True


async def locked_habit(session: AsyncSession, user_id: int, habit_id, source: str | None = None) -> Habit:
    habit = await session.scalar(select(Habit).where(Habit.id == habit_id, Habit.user_id == user_id).with_for_update())
    if habit is None:
        raise HTTPException(404, "Привычка не найдена")
    if source is not None and habit.source != source:
        raise HTTPException(403, "Нельзя изменять эту привычку")
    return habit


async def update_habit(session: AsyncSession, habit: Habit, payload, today: date) -> None:
    if habit.archived_on:
        raise HTTPException(409, "Привычка в архиве")
    latest = await session.scalar(select(HabitSchedule).where(HabitSchedule.habit_id == habit.id).order_by(HabitSchedule.revision.desc()).limit(1))
    rules = list((await session.scalars(select(HabitSchedule).where(HabitSchedule.habit_id == habit.id))).all())
    current = rule_for_day(rules, today) or latest
    goal = getattr(payload, "daily_goal", None) or latest.daily_goal or 1
    frequency = payload.frequency
    revision = latest.revision

    def add_rule(effective, rule_frequency, weekdays, interval, start, end, daily_goal):
        nonlocal revision
        revision += 1
        session.add(HabitSchedule(habit_id=habit.id, revision=revision, effective_on=effective,
            frequency=rule_frequency, weekdays=weekdays, interval_days=interval,
            start_date=start, end_date=end, daily_goal=daily_goal))

    goal_effective = today
    if goal != (current.daily_goal or 1) and goal != (latest.daily_goal or 1):
        if await session.get(HabitMark, (habit.id, today)) is not None:
            goal_effective = today + DAY
        else:
            add_rule(today, current.frequency, current.weekdays, current.interval_days,
                     current.start_date, current.end_date, goal)
    if (rule_data(latest) != frequency.model_dump(mode="json")
            or latest.effective_on > today and revision != latest.revision
            or latest.effective_on > today and goal != (latest.daily_goal or 1)
            or goal_effective > today and goal != (latest.daily_goal or 1)):
        add_rule(today + DAY, frequency.type, frequency.weekdays, frequency.interval_days,
                 frequency.start_date, frequency.end_date, goal)
    habit.name, habit.description, habit.icon = payload.name.strip(), payload.description.strip(), payload.icon
    habit.updated_at = datetime.now(timezone.utc)


async def archive_habit(session: AsyncSession, habit: Habit, today: date) -> None:
    if habit.archived_on is None:
        mark = await session.get(HabitMark, (habit.id, today))
        # Keep a completed occurrence in history without creating a new miss on the archive day.
        habit.archived_on = today + DAY if mark and mark.count else today
        habit.updated_at = datetime.now(timezone.utc)


async def set_mark(session: AsyncSession, habit: Habit, day: date, completed: bool | None,
                   today: date, *, delta: int | None = None) -> dict:
    await session.scalar(select(Habit.id).where(Habit.id == habit.id).with_for_update())
    if day > today or habit.archived_on:
        raise HTTPException(400, "Нельзя изменить отметку на эту дату")
    rules = list((await session.scalars(select(HabitSchedule).where(HabitSchedule.habit_id == habit.id))).all())
    if not is_scheduled(habit, rules, day):
        raise HTTPException(400, "На эту дату привычка не запланирована")
    goal = rule_for_day(rules, day).daily_goal or 1
    if (completed is None) == (delta is None) or delta is not None and delta not in (-1, 1):
        raise HTTPException(400, "Укажите отметку или изменение на один")
    if goal > 1 and completed is not None:
        raise HTTPException(400, "Измените количество выполнений")
    mark = await session.get(HabitMark, (habit.id, day), populate_existing=True)
    count = (mark.count if mark else 0) + delta if delta is not None else int(completed)
    if not 0 <= count <= goal:
        raise HTTPException(409, "Достигнут предел выполнений")
    done = count >= goal
    statement = insert(HabitMark).values(habit_id=habit.id, day=day, completed=done, count=count)
    await session.execute(statement.on_conflict_do_update(index_elements=["habit_id", "day"],
        set_={"completed": done, "count": count, "updated_at": datetime.now(timezone.utc)}))
    return {"completed": done, "count": count, "daily_goal": goal}
