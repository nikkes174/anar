from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


UTC = timezone.utc


def utc_now() -> int:
    return int(datetime.now(UTC).timestamp())


def parse_date(value: object) -> date:
    if not isinstance(value, str):
        raise ValueError("Укажите дату в формате ГГГГ-ММ-ДД")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError("Укажите дату в формате ГГГГ-ММ-ДД") from error
    if parsed.isoformat() != value:
        raise ValueError("Укажите дату в формате ГГГГ-ММ-ДД")
    if not 1970 <= parsed.year <= 2100:
        raise ValueError("Дата находится вне поддерживаемого диапазона 1970–2100")
    return parsed


def parse_clock(value: object) -> time:
    if not isinstance(value, str) or len(value) != 5 or value[2] != ":":
        raise ValueError("Укажите время в формате ЧЧ:ММ")
    try:
        parsed = time.fromisoformat(value)
    except ValueError as error:
        raise ValueError("Укажите время в формате ЧЧ:ММ") from error
    if parsed.strftime("%H:%M") != value:
        raise ValueError("Укажите время в формате ЧЧ:ММ")
    return parsed


def local_datetime_to_timestamp(local_value: datetime, zone: ZoneInfo) -> int:
    if local_value.tzinfo is not None:
        raise ValueError("Ожидалось локальное время без часового пояса")
    possibilities: dict[int, datetime] = {}
    for fold in (0, 1):
        aware = local_value.replace(tzinfo=zone, fold=fold)
        roundtrip = aware.astimezone(UTC).astimezone(zone).replace(tzinfo=None)
        if roundtrip == local_value:
            possibilities[int(aware.timestamp())] = aware
    if not possibilities:
        raise ValueError("Это локальное время не существует из-за перехода часового пояса")
    if len(possibilities) > 1:
        raise ValueError("Это локальное время неоднозначно из-за перехода часового пояса")
    return next(iter(possibilities))


def local_slot_timestamps(day: date, start: time, end: time, zone: ZoneInfo) -> tuple[int, int]:
    start_ts = local_datetime_to_timestamp(datetime.combine(day, start), zone)
    end_ts = local_datetime_to_timestamp(datetime.combine(day, end), zone)
    if end_ts <= start_ts:
        raise ValueError("Окончание интервала должно быть позже начала")
    return start_ts, end_ts


def local_day_bounds(day: date, zone: ZoneInfo) -> tuple[int, int]:
    start = local_datetime_to_timestamp(datetime.combine(day, time.min), zone)
    end = local_datetime_to_timestamp(datetime.combine(day + timedelta(days=1), time.min), zone)
    return start, end


def local_date(timestamp: int, zone: ZoneInfo) -> str:
    return datetime.fromtimestamp(timestamp, UTC).astimezone(zone).date().isoformat()


def local_clock(timestamp: int, zone: ZoneInfo) -> str:
    return datetime.fromtimestamp(timestamp, UTC).astimezone(zone).strftime("%H:%M")


def local_datetime_text(timestamp: int, zone: ZoneInfo) -> str:
    return datetime.fromtimestamp(timestamp, UTC).astimezone(zone).strftime("%Y-%m-%d %H:%M")
