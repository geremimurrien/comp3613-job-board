from datetime import date, datetime, timedelta, timezone

_TRINIDAD_TIMEZONE = timezone(timedelta(hours=-4))


def trinidad_today() -> date:
    return datetime.now(_TRINIDAD_TIMEZONE).date()


def format_local_datetime(value: datetime | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    local = value.astimezone(_TRINIDAD_TIMEZONE)
    hour = local.hour % 12 or 12
    meridiem = "AM" if local.hour < 12 else "PM"
    return f"{local:%d %b %Y}, {hour}:{local.minute:02d} {meridiem}"
