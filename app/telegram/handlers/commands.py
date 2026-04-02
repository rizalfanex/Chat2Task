"""Command handlers: /start, /tasks, /digest, /settings, /help."""

from __future__ import annotations

import logging

from aiogram import Dispatcher, Router
from aiogram.filters import Command
from aiogram.types import Message

from app.database import SessionLocal
from app.services.digest_service import DigestService
from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.telegram.formatting import format_task_list
from app.telegram.keyboards import settings_keyboard

logger = logging.getLogger(__name__)
router = Router(name="commands")


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    db = SessionLocal()
    try:
        user_svc = UserService(db)
        user_svc.get_or_create(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
    finally:
        db.close()

    await message.answer(
        "👋 *Welcome to Chat2Task!*\n\n"
        "Send me any message and I'll turn it into structured actions:\n"
        "⏰ Reminders  ·  📝 Summaries  ·  ✉️ Drafts\n\n"
        "*Try it:*\n"
        '_"Besok ingetin saya bayar listrik, rangkum meeting ini, '
        'terus bikin draft WA ke tim"_\n\n'
        "*Commands:*\n"
        "/tasks — View your task inbox\n"
        "/digest — Today's summary\n"
        "/settings — Preferences\n"
        "/help — Show this message",
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "🤖 *Chat2Task Help*\n\n"
        "Just send me a natural-language message and I'll extract:\n"
        "• ⏰ *Reminders* — one-time or recurring\n"
        "• 📝 *Summaries* — concise structured summaries\n"
        "• ✉️ *Drafts* — ready-to-send messages\n\n"
        "I'll show you what I found and let you approve each action.\n\n"
        "You can also *forward* any message to me to turn it into tasks.\n\n"
        "*Commands:*\n"
        "/tasks — Task inbox\n"
        "/digest — Daily digest\n"
        "/settings — Preferences\n"
        "/help — This message",
    )


@router.message(Command("tasks"))
async def cmd_tasks(message: Message) -> None:
    db = SessionLocal()
    try:
        user_svc = UserService(db)
        user = user_svc.get_or_create(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        task_svc = TaskService(db)
        tasks = task_svc.get_active_tasks(user.id)
        pending = task_svc.get_pending_tasks(user.id)
        all_tasks = pending + tasks
        text = format_task_list(all_tasks)
        await message.answer(text)
    finally:
        db.close()


@router.message(Command("digest"))
async def cmd_digest(message: Message) -> None:
    db = SessionLocal()
    try:
        user_svc = UserService(db)
        user = user_svc.get_or_create(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        digest_svc = DigestService(db)
        text = digest_svc.build_digest(user.id, user.timezone)
        await message.answer(text)
    finally:
        db.close()


@router.message(Command("settings"))
async def cmd_settings(message: Message) -> None:
    db = SessionLocal()
    try:
        user_svc = UserService(db)
        user = user_svc.get_or_create(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        await message.answer(
            "⚙️ *Settings*\n\n"
            f"🌐 Language: `{user.preferred_language}`\n"
            f"🕐 Timezone: `{user.timezone}`\n"
            f"⏰ Default reminder hour: `{user.default_reminder_hour}:00`\n"
            f"✍️ Draft style: `{user.draft_style}`\n"
            f"📝 Summary style: `{user.summary_style}`\n",
            reply_markup=settings_keyboard(),
        )
    finally:
        db.close()


def register_command_handlers(dp: Dispatcher) -> None:
    dp.include_router(router)
