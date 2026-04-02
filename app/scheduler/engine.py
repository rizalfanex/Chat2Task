"""APScheduler engine – manages reminder scheduling and firing."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.config import settings
from app.database import SessionLocal

logger = logging.getLogger(__name__)

# Will be set from main.py after bot is created
_bot_instance = None
_scheduler: AsyncIOScheduler | None = None


def get_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler(timezone=pytz.timezone(settings.DEFAULT_TIMEZONE))
    return _scheduler


def set_bot(bot) -> None:
    global _bot_instance
    _bot_instance = bot


async def fire_reminder(reminder_id: int) -> None:
    """Called by APScheduler when a reminder is due."""
    from app.services.reminder_service import ReminderService
    from app.telegram.formatting import format_reminder_notification
    from app.telegram.keyboards import reminder_action_keyboard

    if not _bot_instance:
        logger.error("Bot not initialized, cannot fire reminder %d", reminder_id)
        return

    db = SessionLocal()
    try:
        svc = ReminderService(db)
        reminder = db.query(
            __import__("app.models.reminder", fromlist=["Reminder"]).Reminder
        ).get(reminder_id)

        if not reminder or reminder.status not in ("scheduled", "snoozed"):
            logger.info("Reminder %d no longer active, skipping", reminder_id)
            return

        svc.mark_fired(reminder_id)

        task = db.query(
            __import__("app.models.task", fromlist=["Task"]).Task
        ).get(reminder.task_id)

        text = format_reminder_notification(task, reminder)
        keyboard = reminder_action_keyboard(reminder.id)

        await _bot_instance.send_message(
            chat_id=reminder.telegram_chat_id,
            text=text,
            reply_markup=keyboard,
            parse_mode="Markdown",
        )
        logger.info("Fired reminder %d to chat %d", reminder_id, reminder.telegram_chat_id)

        # If recurring, schedule next occurrence
        if task and task.recurrence_pattern:
            next_reminder = svc.schedule_next_recurring(reminder)
            if next_reminder:
                schedule_reminder(next_reminder.id, next_reminder.scheduled_at)

    except Exception as exc:
        logger.error("Error firing reminder %d: %s", reminder_id, exc, exc_info=True)
    finally:
        db.close()


def schedule_reminder(reminder_id: int, scheduled_at: datetime) -> None:
    """Add a reminder job to the scheduler."""
    scheduler = get_scheduler()
    job_id = f"reminder_{reminder_id}"

    # Remove existing job if any
    existing = scheduler.get_job(job_id)
    if existing:
        existing.remove()

    # Ensure timezone awareness
    if scheduled_at.tzinfo is None:
        tz = pytz.timezone(settings.DEFAULT_TIMEZONE)
        scheduled_at = tz.localize(scheduled_at)

    now = datetime.now(pytz.utc)
    if scheduled_at <= now:
        # Fire immediately if in the past
        scheduled_at = now + timedelta(seconds=5)

    scheduler.add_job(
        fire_reminder,
        trigger=DateTrigger(run_date=scheduled_at),
        id=job_id,
        args=[reminder_id],
        replace_existing=True,
        misfire_grace_time=3600,  # 1 hour grace
    )
    logger.info("Scheduled reminder %d for %s", reminder_id, scheduled_at)


def restore_reminders() -> None:
    """Restore all pending reminders from DB into the scheduler."""
    from app.services.reminder_service import ReminderService

    db = SessionLocal()
    try:
        svc = ReminderService(db)
        pending = svc.get_pending_reminders()
        count = 0
        for reminder in pending:
            schedule_reminder(reminder.id, reminder.scheduled_at)
            count += 1
        logger.info("Restored %d pending reminders from database", count)
    finally:
        db.close()


async def check_digest() -> None:
    """Periodic job to send daily digests to users who have active tasks."""
    from app.models.user import User
    from app.services.digest_service import DigestService

    if not _bot_instance:
        return

    db = SessionLocal()
    try:
        digest_svc = DigestService(db)
        users = db.query(User).all()
        for user in users:
            try:
                digest = digest_svc.build_digest(user.id, user.timezone)
                if "No active tasks" not in digest:
                    await _bot_instance.send_message(
                        chat_id=user.telegram_id,
                        text=digest,
                        parse_mode="Markdown",
                    )
            except Exception as exc:
                logger.warning("Failed to send digest to user %d: %s", user.id, exc)
    finally:
        db.close()


def start_scheduler() -> None:
    """Start the scheduler and restore pending reminders."""
    scheduler = get_scheduler()

    # Add daily digest job at 7:00 AM
    scheduler.add_job(
        check_digest,
        trigger=IntervalTrigger(hours=24),
        id="daily_digest",
        replace_existing=True,
        next_run_time=None,  # Don't run immediately
    )

    restore_reminders()

    if not scheduler.running:
        scheduler.start()
        logger.info("Scheduler started.")


def stop_scheduler() -> None:
    scheduler = get_scheduler()
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")
