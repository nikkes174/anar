from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def generate_slot_candidates(payload: dict, zone: ZoneInfo) -> list[dict]:
    mode = payload.get("mode")
    if mode not in {"single", "series"}:
        raise ValueError("Выберите режим создания интервалов")
    dates = payload.get("dates") or ([payload["date"]] if payload.get("date") else [])
    if not isinstance(dates, list) or not 1 <= len(dates) <= 90 or not all(isinstance(day, str) for day in dates) or len(set(dates)) != len(dates):
        raise ValueError("Укажите от одной до 90 разных дат")
    try:
        start = time.fromisoformat(payload["start"])
        end = time.fromisoformat(payload["end"])
        if start.tzinfo or end.tzinfo or start.second or end.second or start.microsecond or end.microsecond or end <= start:
            raise ValueError
        duration = int(60 if payload.get("duration_minutes") is None else payload["duration_minutes"]) if mode == "series" else None
        if duration is not None and not 1 <= duration <= 1440:
            raise ValueError
        days = [date.fromisoformat(day) for day in dates]
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Проверьте даты, время и продолжительность") from error

    def localize(value: datetime) -> datetime:
        aware = value.replace(tzinfo=zone)
        if aware.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) != value or aware.utcoffset() != value.replace(tzinfo=zone, fold=1).utcoffset():
            raise ValueError("Время неоднозначно в выбранном часовом поясе")
        return aware

    result = []
    for day in sorted(days):
        current, limit = datetime.combine(day, start), datetime.combine(day, end)
        step = timedelta(minutes=duration) if duration else limit - current
        while current + step <= limit:
            finish = current + step
            a, b = localize(current), localize(finish)
            result.append({"starts_at": a.timestamp(), "ends_at": b.timestamp(), "date": day.isoformat(),
                           "start": current.strftime("%H:%M"), "end": finish.strftime("%H:%M"),
                           "duration_minutes": duration or int(step.total_seconds() / 60)})
            if len(result) > 1000:
                raise ValueError("За одну операцию можно создать не более 1000 интервалов")
            current = finish
    if not result:
        raise ValueError("Интервалы не помещаются в рабочий период")
    return result
