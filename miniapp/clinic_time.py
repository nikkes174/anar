from zoneinfo import ZoneInfo

CLINIC_TIMEZONE = "Europe/Moscow"


def clinic_tz() -> ZoneInfo:
    return ZoneInfo(CLINIC_TIMEZONE)
