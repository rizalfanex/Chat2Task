"""Temporal expression normalizer – converts parsed date/time strings into datetimes."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import pytz

logger = logging.getLogger(__name__)


def parse_due_datetime(
    due_date: str | None,
    due_time: str | None,
    timezone: str = "Asia/Jakarta",
    default_hour: int = 9,
) -> datetime | None:
    """Build a timezone-aware datetime from date/time strings.

    Returns None if no date is provided.
    Falls back to default_hour if no time is given.
    """
    if not due_date:
        return None

    tz = pytz.timezone(timezone)
    now = datetime.now(tz)

    try:
        date_part = datetime.strptime(due_date, "%Y-%m-%d").date()
    except ValueError:
        logger.warning("Invalid due_date format: %s", due_date)
        return None

    if due_time:
        try:
            time_part = datetime.strptime(due_time, "%H:%M").time()
        except ValueError:
            logger.warning("Invalid due_time format: %s, using default hour", due_time)
            time_part = datetime.strptime(f"{default_hour:02d}:00", "%H:%M").time()
    else:
        time_part = datetime.strptime(f"{default_hour:02d}:00", "%H:%M").time()

    naive = datetime.combine(date_part, time_part)
    aware = tz.localize(naive)

    # If the resulting time is in the past and it's today, push to tomorrow
    if aware <= now and date_part == now.date():
        aware += timedelta(days=1)
        logger.info("Reminder time was in the past for today, moved to tomorrow: %s", aware)

    return aware


def next_occurrence(
    recurrence: str,
    timezone: str = "Asia/Jakarta",
    default_hour: int = 9,
    from_dt: datetime | None = None,
) -> datetime | None:
    """Calculate the next occurrence for a recurring pattern.

    Supported: daily, weekly, weekdays, monthly.
    """
    tz = pytz.timezone(timezone)
    now = from_dt or datetime.now(tz)
    if now.tzinfo is None:
        now = tz.localize(now)

    base_time = now.replace(hour=default_hour, minute=0, second=0, microsecond=0)

    recurrence = recurrence.lower().strip()

    if recurrence == "daily":
        candidate = base_time + timedelta(days=1)
        return candidate

    if recurrence == "weekdays":
        candidate = base_time + timedelta(days=1)
        while candidate.weekday() >= 5:  # Skip Saturday (5) and Sunday (6)
            candidate += timedelta(days=1)
        return candidate

    if recurrence == "weekly":
        candidate = base_time + timedelta(weeks=1)
        return candidate

    if recurrence == "monthly":
        month = now.month + 1
        year = now.year
        if month > 12:
            month = 1
            year += 1
        candidate = now.replace(year=year, month=month, day=min(now.day, 28),
                                hour=default_hour, minute=0, second=0, microsecond=0)
        return candidate

    logger.warning("Unknown recurrence pattern: %s", recurrence)
    return None
