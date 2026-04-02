"""Reminder service – creates, schedules, and manages reminders."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.time_parser import next_occurrence, parse_due_datetime
from app.models.action_log import ActionLog
from app.models.reminder import Reminder
from app.models.task import Task

logger = logging.getLogger(__name__)


class ReminderService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_from_task(self, task: Task, timezone: str = "Asia/Jakarta", default_hour: int = 9) -> Reminder | None:
        """Create a reminder from an approved task."""
        if task.action_type == "recurring_reminder" and task.recurrence_pattern:
            scheduled_at = next_occurrence(task.recurrence_pattern, timezone, default_hour)
        else:
            scheduled_at = parse_due_datetime(task.due_date, task.due_time, timezone, default_hour)

        if not scheduled_at:
            logger.warning("Could not determine schedule time for task %d", task.id)
            return None

        # Check for duplicate
        existing = (
            self.db.query(Reminder)
            .filter(
                Reminder.task_id == task.id,
                Reminder.status.in_(["scheduled", "snoozed"]),
            )
            .first()
        )
        if existing:
            logger.info("Reminder already exists for task %d, skipping", task.id)
            return existing

        reminder = Reminder(
            task_id=task.id,
            user_id=task.user_id,
            telegram_chat_id=task.parse_session.telegram_chat_id if task.parse_session else 0,
            scheduled_at=scheduled_at,
            status="scheduled",
        )
        self.db.add(reminder)
        self.db.commit()
        self.db.refresh(reminder)

        self._log(task.user_id, "created", reminder_id=reminder.id, task_id=task.id)
        logger.info("Created reminder %d for task %d at %s", reminder.id, task.id, scheduled_at)
        return reminder

    def snooze(self, reminder_id: int, minutes: int = 10) -> Reminder | None:
        reminder = self.db.get(Reminder, reminder_id)
        if not reminder:
            return None

        from pytz import timezone as pytz_tz
        import pytz

        now = datetime.now(pytz.utc)
        new_time = now + timedelta(minutes=minutes)

        reminder.scheduled_at = new_time
        reminder.status = "snoozed"
        reminder.snooze_count += 1
        self.db.commit()
        self.db.refresh(reminder)

        self._log(reminder.user_id, "snoozed", reminder_id=reminder.id,
                  task_id=reminder.task_id, details=f"+{minutes}m")
        return reminder

    def mark_fired(self, reminder_id: int) -> Reminder | None:
        reminder = self.db.get(Reminder, reminder_id)
        if not reminder:
            return None
        reminder.status = "fired"
        reminder.fired_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(reminder)
        self._log(reminder.user_id, "fired", reminder_id=reminder.id, task_id=reminder.task_id)
        return reminder

    def mark_done(self, reminder_id: int) -> Reminder | None:
        reminder = self.db.get(Reminder, reminder_id)
        if not reminder:
            return None
        reminder.status = "done"
        self.db.commit()
        self.db.refresh(reminder)
        self._log(reminder.user_id, "completed", reminder_id=reminder.id, task_id=reminder.task_id)
        return reminder

    def cancel(self, reminder_id: int) -> Reminder | None:
        reminder = self.db.get(Reminder, reminder_id)
        if not reminder:
            return None
        reminder.status = "cancelled"
        self.db.commit()
        self.db.refresh(reminder)
        self._log(reminder.user_id, "cancelled", reminder_id=reminder.id, task_id=reminder.task_id)
        return reminder

    def get_pending_reminders(self) -> list[Reminder]:
        """Get all reminders that are scheduled or snoozed (for scheduler restoration)."""
        return (
            self.db.query(Reminder)
            .filter(Reminder.status.in_(["scheduled", "snoozed"]))
            .all()
        )

    def get_due_reminders(self, before: datetime) -> list[Reminder]:
        """Get reminders that are due before the given time."""
        return (
            self.db.query(Reminder)
            .filter(
                Reminder.status.in_(["scheduled", "snoozed"]),
                Reminder.scheduled_at <= before,
            )
            .all()
        )

    def get_user_reminders(self, user_id: int, active_only: bool = True) -> list[Reminder]:
        q = self.db.query(Reminder).filter(Reminder.user_id == user_id)
        if active_only:
            q = q.filter(Reminder.status.in_(["scheduled", "snoozed"]))
        return q.order_by(Reminder.scheduled_at.asc()).all()

    def schedule_next_recurring(self, reminder: Reminder) -> Reminder | None:
        """After a recurring reminder fires, schedule the next one."""
        task = self.db.get(Task, reminder.task_id)
        if not task or not task.recurrence_pattern:
            return None

        tz = task.timezone or "Asia/Jakarta"
        from app.models.user import User
        user = self.db.get(User, task.user_id)
        default_hour = user.default_reminder_hour if user else 9

        next_time = next_occurrence(task.recurrence_pattern, tz, default_hour,
                                    from_dt=reminder.scheduled_at)
        if not next_time:
            return None

        new_reminder = Reminder(
            task_id=task.id,
            user_id=task.user_id,
            telegram_chat_id=reminder.telegram_chat_id,
            scheduled_at=next_time,
            status="scheduled",
        )
        self.db.add(new_reminder)
        self.db.commit()
        self.db.refresh(new_reminder)
        logger.info("Scheduled next recurring reminder %d at %s", new_reminder.id, next_time)
        return new_reminder

    def _log(
        self, user_id: int, action: str,
        reminder_id: int | None = None, task_id: int | None = None,
        details: str | None = None,
    ) -> None:
        log = ActionLog(
            user_id=user_id, task_id=task_id, reminder_id=reminder_id,
            action=action, details=details,
        )
        self.db.add(log)
        self.db.commit()
