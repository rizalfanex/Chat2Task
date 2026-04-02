"""Tests for scheduling and time parsing."""

from __future__ import annotations

from datetime import datetime

import pytz
import pytest

from app.core.time_parser import next_occurrence, parse_due_datetime


def test_parse_due_datetime_basic():
    result = parse_due_datetime("2025-07-15", "14:30", timezone="Asia/Jakarta")
    assert result is not None
    assert result.hour == 14
    assert result.minute == 30
    assert result.tzinfo is not None


def test_parse_due_datetime_no_time_uses_default():
    result = parse_due_datetime("2025-07-15", None, timezone="UTC", default_hour=9)
    assert result is not None
    assert result.hour == 9
    assert result.minute == 0


def test_parse_due_datetime_no_date_returns_none():
    result = parse_due_datetime(None, "14:30")
    assert result is None


def test_parse_due_datetime_invalid_date():
    result = parse_due_datetime("not-a-date", "14:30")
    assert result is None


def test_parse_due_datetime_invalid_time_uses_default():
    result = parse_due_datetime("2025-07-15", "invalid", default_hour=10)
    assert result is not None
    assert result.hour == 10


def test_next_occurrence_daily():
    tz = pytz.timezone("Asia/Jakarta")
    now = datetime(2025, 6, 15, 10, 0, tzinfo=tz)
    result = next_occurrence("daily", "Asia/Jakarta", default_hour=9, from_dt=now)
    assert result is not None
    assert result.day == 16
    assert result.hour == 9


def test_next_occurrence_weekly():
    tz = pytz.timezone("UTC")
    now = datetime(2025, 6, 15, 10, 0, tzinfo=tz)  # Sunday
    result = next_occurrence("weekly", "UTC", default_hour=9, from_dt=now)
    assert result is not None
    assert result.day == 22


def test_next_occurrence_weekdays():
    tz = pytz.timezone("UTC")
    # Friday
    now = datetime(2025, 6, 13, 10, 0, tzinfo=tz)
    result = next_occurrence("weekdays", "UTC", default_hour=9, from_dt=now)
    assert result is not None
    # Should skip Saturday and Sunday, land on Monday
    assert result.weekday() < 5  # Monday-Friday


def test_next_occurrence_monthly():
    tz = pytz.timezone("UTC")
    now = datetime(2025, 6, 15, 10, 0, tzinfo=tz)
    result = next_occurrence("monthly", "UTC", default_hour=9, from_dt=now)
    assert result is not None
    assert result.month == 7


def test_next_occurrence_unknown_pattern():
    result = next_occurrence("biweekly", "UTC")
    assert result is None


def test_reminder_service_create(db_session):
    from app.models.task import ParseSession, Task
    from app.models.user import User
    from app.services.reminder_service import ReminderService

    user = User(telegram_id=99901, first_name="Sched")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    ps = ParseSession(user_id=user.id, telegram_chat_id=99901, source_message_text="test")
    db_session.add(ps)
    db_session.commit()
    db_session.refresh(ps)

    task = Task(
        user_id=user.id,
        parse_session_id=ps.id,
        action_type="reminder",
        title="Test reminder",
        status="approved",
        due_date="2026-12-25",
        due_time="10:00",
        timezone="UTC",
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)

    svc = ReminderService(db_session)
    reminder = svc.create_from_task(task, timezone="UTC", default_hour=9)
    assert reminder is not None
    assert reminder.status == "scheduled"
    assert reminder.scheduled_at.hour == 10


def test_reminder_service_snooze(db_session):
    from app.models.reminder import Reminder
    from app.models.task import ParseSession, Task
    from app.models.user import User
    from app.services.reminder_service import ReminderService

    user = User(telegram_id=99902, first_name="Snooze")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    ps = ParseSession(user_id=user.id, telegram_chat_id=99902, source_message_text="test")
    db_session.add(ps)
    db_session.commit()
    db_session.refresh(ps)

    task = Task(
        user_id=user.id, parse_session_id=ps.id,
        action_type="reminder", title="Snooze test",
        status="approved", due_date="2026-12-25", timezone="UTC",
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)

    svc = ReminderService(db_session)
    reminder = svc.create_from_task(task, timezone="UTC")
    assert reminder is not None

    snoozed = svc.snooze(reminder.id, minutes=30)
    assert snoozed is not None
    assert snoozed.status == "snoozed"
    assert snoozed.snooze_count == 1
