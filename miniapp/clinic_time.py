from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

CLINIC_TIMEZONE = "Europe/Moscow"


def clinic_tz() -> ZoneInfo:
    return ZoneInfo(CLINIC_TIMEZONE)


def calendar_bounds(start: date, end: date) -> tuple[datetime, datetime]:
    """Inclusive clinic dates as a half-open UTC interval."""
    zone = clinic_tz()
    return (datetime.combine(start, time.min, tzinfo=zone).astimezone(timezone.utc),
            datetime.combine(end + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc))
