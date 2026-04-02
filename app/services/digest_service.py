"""Digest service – builds daily task summaries."""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.reminder import Reminder
from app.models.task import Task

logger = logging.getLogger(__name__)


class DigestService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def build_digest(self, user_id: int, timezone: str = "Asia/Jakarta") -> str:
        """Build a text digest of today's tasks and reminders."""
        import pytz

        tz = pytz.timezone(timezone)
        now = datetime.now(tz)
        today = now.date()

        # Active tasks
        active_tasks = (
            self.db.query(Task)
            .filter(Task.user_id == user_id, Task.status.in_(["approved", "in_progress"]))
            .order_by(Task.due_date.asc().nullslast())
            .all()
        )

        # Today's reminders
        today_reminders = (
            self.db.query(Reminder)
            .filter(
                Reminder.user_id == user_id,
                Reminder.status.in_(["scheduled", "snoozed"]),
            )
            .order_by(Reminder.scheduled_at.asc())
            .all()
        )

        # Overdue
        overdue_tasks = [t for t in active_tasks if t.due_date and t.due_date < today.isoformat()]

        lines = ["📋 *Daily Digest*", f"📅 {now.strftime('%A, %B %d %Y')}", ""]

        if overdue_tasks:
            lines.append("🔴 *Overdue*")
            for t in overdue_tasks:
                lines.append(f"  • {t.title} (due {t.due_date})")
            lines.append("")

        today_tasks = [t for t in active_tasks if t.due_date == today.isoformat()]
        if today_tasks:
            lines.append("📌 *Today*")
            for t in today_tasks:
                time_str = f" at {t.due_time}" if t.due_time else ""
                lines.append(f"  • {t.title}{time_str}")
            lines.append("")

        upcoming = [t for t in active_tasks if t.due_date and t.due_date > today.isoformat()]
        if upcoming[:5]:
            lines.append("📆 *Upcoming*")
            for t in upcoming[:5]:
                lines.append(f"  • {t.title} ({t.due_date})")
            lines.append("")

        if today_reminders:
            lines.append(f"⏰ *{len(today_reminders)} active reminder(s)*")
            for r in today_reminders[:5]:
                task = self.db.query(Task).get(r.task_id)
                title = task.title if task else "Unknown"
                time_str = r.scheduled_at.strftime("%H:%M") if r.scheduled_at else "?"
                lines.append(f"  • {title} at {time_str}")
            lines.append("")

        if not overdue_tasks and not today_tasks and not upcoming and not today_reminders:
            lines.append("✨ No active tasks. Enjoy your day!")

        return "\n".join(lines)
