from datetime import datetime, time, timedelta, timezone


def next_report_run(cadence: str, now: datetime | None = None) -> datetime:
    current = now or datetime.now(timezone.utc)
    current = current.astimezone(timezone.utc)
    today = current.date()
    if cadence == "weekly":
        days_until_monday = (7 - today.weekday()) % 7 or 7
        next_day = today + timedelta(days=days_until_monday)
    elif cadence == "monthly":
        next_day = today.replace(day=28) + timedelta(days=4)
        next_day = next_day.replace(day=1)
    else:
        raise ValueError("cadence must be weekly or monthly")
    return datetime.combine(next_day, time(hour=9), tzinfo=timezone.utc)


def schedule_dates(date_range: str, now: datetime) -> tuple[str, str]:
    end = now.date()
    if date_range == "last_7_days":
        start = end - timedelta(days=6)
    elif date_range == "last_90_days":
        start = end - timedelta(days=89)
    elif date_range == "previous_month":
        first_of_this_month = end.replace(day=1)
        end = first_of_this_month - timedelta(days=1)
        start = end.replace(day=1)
    else:
        start = end - timedelta(days=29)
    return start.isoformat(), end.isoformat()
