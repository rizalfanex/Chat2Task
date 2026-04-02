"""Callback query handlers – approval, cancellation, snooze, settings."""

from __future__ import annotations

import logging

from aiogram import Dispatcher, F, Router
from aiogram.types import CallbackQuery

from app.database import SessionLocal
from app.llm.drafter import Drafter
from app.llm.openai_compat import OpenAICompatProvider
from app.llm.summarizer import Summarizer
from app.scheduler.engine import schedule_reminder
from app.services.conversation import conversation_manager
from app.services.gcal_service import GoogleCalendarService
from app.services.notion_service import NotionService
from app.services.reminder_service import ReminderService
from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.telegram.formatting import (
    format_draft_result,
    format_summary_result,
    format_task_approved,
    format_task_cancelled,
)

logger = logging.getLogger(__name__)
router = Router(name="callbacks")

_provider: OpenAICompatProvider | None = None


def _get_provider() -> OpenAICompatProvider:
    global _provider
    if _provider is None:
        _provider = OpenAICompatProvider()
    return _provider


# ── Task Approval ─────────────────────────────────────────


@router.callback_query(F.data.startswith("approve:"))
async def on_approve_task(callback: CallbackQuery) -> None:
    task_id = int(callback.data.split(":")[1])
    db = SessionLocal()
    try:
        task_svc = TaskService(db)
        task = task_svc.approve_task(task_id)
        if not task:
            await callback.answer("Task not found or already processed.", show_alert=True)
            return

        await callback.answer(f"✅ Task #{task_id} approved")
        await callback.message.answer(format_task_approved(task))

        # Execute the approved action
        await _execute_task(task, db, callback)

    except Exception as exc:
        logger.error("Error approving task %d: %s", task_id, exc, exc_info=True)
        await callback.answer("Error processing approval.", show_alert=True)
    finally:
        db.close()


@router.callback_query(F.data.startswith("approve_all:"))
async def on_approve_all(callback: CallbackQuery) -> None:
    task_ids_str = callback.data.split(":")[1]
    task_ids = [int(x) for x in task_ids_str.split(",") if x]
    db = SessionLocal()
    try:
        task_svc = TaskService(db)
        approved = []
        for tid in task_ids:
            task = task_svc.approve_task(tid)
            if task:
                approved.append(task)

        if not approved:
            await callback.answer("No tasks to approve.", show_alert=True)
            return

        await callback.answer(f"✅ {len(approved)} task(s) approved")
        names = "\n".join(f"  ✅ #{t.id} {t.title}" for t in approved)
        await callback.message.answer(f"*All approved:*\n{names}")

        for task in approved:
            await _execute_task(task, db, callback)

    except Exception as exc:
        logger.error("Error approving all: %s", exc, exc_info=True)
        await callback.answer("Error processing approval.", show_alert=True)
    finally:
        db.close()


@router.callback_query(F.data.startswith("cancel:"))
async def on_cancel_task(callback: CallbackQuery) -> None:
    task_id = int(callback.data.split(":")[1])
    db = SessionLocal()
    try:
        task_svc = TaskService(db)
        task = task_svc.cancel_task(task_id)
        if not task:
            await callback.answer("Task not found.", show_alert=True)
            return
        await callback.answer(f"❌ Task #{task_id} cancelled")
        await callback.message.answer(format_task_cancelled(task))
    finally:
        db.close()


@router.callback_query(F.data.startswith("ignore_all:"))
async def on_ignore_all(callback: CallbackQuery) -> None:
    task_ids_str = callback.data.split(":")[1]
    task_ids = [int(x) for x in task_ids_str.split(",") if x]
    db = SessionLocal()
    try:
        task_svc = TaskService(db)
        for tid in task_ids:
            task_svc.cancel_task(tid)
        await callback.answer("All actions ignored.")
        await callback.message.answer("🗑 All detected actions have been ignored.")
    finally:
        db.close()


# ── Reminder Actions ──────────────────────────────────────


@router.callback_query(F.data.startswith("rdone:"))
async def on_reminder_done(callback: CallbackQuery) -> None:
    reminder_id = int(callback.data.split(":")[1])
    db = SessionLocal()
    try:
        svc = ReminderService(db)
        reminder = svc.mark_done(reminder_id)
        if not reminder:
            await callback.answer("Reminder not found.", show_alert=True)
            return

        # Also complete the parent task
        task_svc = TaskService(db)
        task_svc.complete_task(reminder.task_id)

        await callback.answer("✅ Marked as done!")
        await callback.message.edit_text(
            callback.message.text + "\n\n✅ *Done!*",
            reply_markup=None,
        )
    finally:
        db.close()


@router.callback_query(F.data.startswith("rsnooze:"))
async def on_reminder_snooze(callback: CallbackQuery) -> None:
    parts = callback.data.split(":")
    reminder_id = int(parts[1])
    minutes = int(parts[2])
    db = SessionLocal()
    try:
        svc = ReminderService(db)
        reminder = svc.snooze(reminder_id, minutes)
        if not reminder:
            await callback.answer("Reminder not found.", show_alert=True)
            return

        # Reschedule in APScheduler
        schedule_reminder(reminder.id, reminder.scheduled_at)

        if minutes >= 1440:
            label = f"{minutes // 1440}d"
        elif minutes >= 60:
            label = f"{minutes // 60}h"
        else:
            label = f"{minutes}m"

        await callback.answer(f"⏰ Snoozed for {label}")
        await callback.message.edit_text(
            callback.message.text + f"\n\n⏰ *Snoozed for {label}*",
            reply_markup=None,
        )
    finally:
        db.close()


# ── Settings ──────────────────────────────────────────────


@router.callback_query(F.data.startswith("set:"))
async def on_settings(callback: CallbackQuery) -> None:
    setting = callback.data.split(":")[1]
    prompts = {
        "language": "Send your preferred language code (e.g., `id`, `en`, `auto`):",
        "timezone": "Send your timezone (e.g., `Asia/Jakarta`, `America/New_York`):",
        "hour": "Send your default reminder hour (0-23):",
        "draft_style": "Send your preferred draft style (`concise` or `formal`):",
    }
    prompt = prompts.get(setting, "Unknown setting.")
    await callback.answer()
    await callback.message.answer(f"⚙️ {prompt}\n\n_Reply with your choice._")

    # Track pending setting via ConversationManager
    conversation_manager.set_awaiting_setting(callback.from_user.id, setting)


# ── Execution Logic ───────────────────────────────────────


async def _execute_task(task, db, callback: CallbackQuery) -> None:
    """Execute an approved task based on its type."""
    from app.models.task import Task

    # Sync to Notion (non-blocking, fire-and-forget)
    try:
        notion = NotionService()
        if notion.is_available():
            notion.create_task_page(
                title=task.title,
                action_type=task.action_type,
                status=task.status,
                due_date=task.due_date,
                description=task.description,
                task_id=task.id,
            )
    except Exception as exc:
        logger.warning("Notion sync failed for task %d: %s", task.id, exc)

    if task.action_type in ("reminder", "recurring_reminder"):
        await _execute_reminder(task, db, callback)
    elif task.action_type == "summary":
        await _execute_summary(task, db, callback)
    elif task.action_type == "draft":
        await _execute_draft(task, db, callback)


async def _execute_reminder(task, db, callback: CallbackQuery) -> None:
    """Schedule a reminder for the approved task."""
    from app.models.user import User

    user = db.query(User).get(task.user_id)
    tz = user.timezone if user else "Asia/Jakarta"
    default_hour = user.default_reminder_hour if user else 9

    svc = ReminderService(db)
    reminder = svc.create_from_task(task, timezone=tz, default_hour=default_hour)
    if reminder:
        schedule_reminder(reminder.id, reminder.scheduled_at)
        time_str = reminder.scheduled_at.strftime("%Y-%m-%d %H:%M %Z")
        gcal_note = ""

        # Sync to Google Calendar
        try:
            gcal = GoogleCalendarService()
            if gcal.is_available():
                event = gcal.create_event(
                    title=task.title,
                    start_dt=reminder.scheduled_at,
                    description=task.description,
                )
                if event:
                    gcal_note = f"\n📅 [Google Calendar]({event.get('htmlLink', '')})"
        except Exception as exc:
            logger.warning("Google Calendar sync failed: %s", exc)

        await callback.message.answer(f"⏰ Reminder set for *{time_str}*{gcal_note}")
    else:
        await callback.message.answer(
            f"⚠️ Could not schedule reminder for #{task.id}. "
            "Missing date/time information."
        )


async def _execute_summary(task, db, callback: CallbackQuery) -> None:
    """Generate a summary for the approved task."""
    from app.models.user import User

    user = db.query(User).get(task.user_id)
    style = user.summary_style if user else "concise"

    # The text to summarize comes from the original message or description
    text_to_summarize = task.original_text or task.description or task.title

    provider = _get_provider()
    summarizer = Summarizer(provider)
    summary = await summarizer.summarize(text_to_summarize, style=style)

    task_svc = TaskService(db)
    task_svc.complete_task(task.id, result_text=summary)

    await callback.message.answer(format_summary_result(task, summary))


async def _execute_draft(task, db, callback: CallbackQuery) -> None:
    """Generate a draft message for the approved task."""
    from app.models.user import User

    user = db.query(User).get(task.user_id)
    style = user.draft_style if user else "concise"
    target = task.target_channel or "general"

    provider = _get_provider()
    drafter = Drafter(provider)
    draft = await drafter.draft(
        request=task.title,
        target=target,
        style=style,
        context=task.original_text or "",
    )

    task_svc = TaskService(db)
    task_svc.complete_task(task.id, result_text=draft)

    await callback.message.answer(format_draft_result(task, draft))


def register_callback_handlers(dp: Dispatcher) -> None:
    dp.include_router(router)
