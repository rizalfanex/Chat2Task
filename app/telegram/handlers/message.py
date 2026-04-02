"""Message handler – processes free-text messages through the LLM parser.

Supports: text, voice/audio messages, multi-turn clarification, group chats.
"""

from __future__ import annotations

import asyncio
import logging

from aiogram import Dispatcher, F, Router
from aiogram.enums import ChatAction
from aiogram.types import Message

from app.database import SessionLocal
from app.llm.openai_compat import OpenAICompatProvider
from app.llm.parser import TaskParser
from app.services.conversation import ConversationPhase, conversation_manager
from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.services.voice_service import VoiceTranscriber
from app.telegram.formatting import format_parsed_actions
from app.telegram.keyboards import approval_keyboard

logger = logging.getLogger(__name__)
router = Router(name="messages")

# Shared singletons
_provider: OpenAICompatProvider | None = None
_voice: VoiceTranscriber | None = None


def _get_provider() -> OpenAICompatProvider:
    global _provider
    if _provider is None:
        _provider = OpenAICompatProvider()
    return _provider


def _get_voice() -> VoiceTranscriber:
    global _voice
    if _voice is None:
        _voice = VoiceTranscriber()
    return _voice


def _is_group_chat(message: Message) -> bool:
    return message.chat.type in ("group", "supergroup")


async def _should_respond_in_group(message: Message) -> bool:
    """In groups, only respond to @mentions, replies to bot, or direct commands."""
    if not _is_group_chat(message):
        return True  # always respond in private chats

    bot_username = None
    try:
        me = await message.bot.me()
        bot_username = me.username
    except Exception:
        pass

    # Check if the message text mentions the bot
    text = message.text or message.caption or ""
    if bot_username and f"@{bot_username}" in text:
        return True

    # Check if it's a reply to one of our messages
    if message.reply_to_message and message.reply_to_message.from_user:
        if message.reply_to_message.from_user.is_bot:
            return True

    return False


# ── Voice / Audio Handler ─────────────────────────────────


@router.message(F.voice | F.audio)
async def handle_voice_message(message: Message) -> None:
    """Transcribe voice/audio then process like text."""
    if _is_group_chat(message) and not await _should_respond_in_group(message):
        return

    file_id = message.voice.file_id if message.voice else message.audio.file_id

    await message.bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)

    try:
        voice = _get_voice()
        transcript = await voice.transcribe_telegram_voice(message.bot, file_id)
    except Exception as exc:
        logger.error("Voice transcription failed: %s", exc, exc_info=True)
        await message.reply("⚠️ Could not transcribe voice message. Please try sending text instead.")
        return

    if not transcript or len(transcript.strip()) < 3:
        await message.reply("🤔 I couldn't understand the voice message. Please try again.")
        return

    # Show the transcript then parse it
    await message.reply(f"🎙 _Transcript:_ {transcript}")
    await _parse_and_respond(message, transcript)


# ── Multi-turn Clarification ─────────────────────────────


async def _handle_clarification_reply(message: Message, text: str) -> bool:
    """Check if user is replying to a pending clarification. Returns True if handled."""
    tid = message.from_user.id
    state = conversation_manager.get(tid)

    if state.phase == ConversationPhase.AWAITING_SETTING:
        # Settings update flow
        db = SessionLocal()
        try:
            user_svc = UserService(db)
            key = state.setting_key
            val = text.strip()

            mapping = {
                "language": "preferred_language",
                "timezone": "timezone",
                "hour": "default_reminder_hour",
                "draft_style": "draft_style",
            }
            attr = mapping.get(key)
            if attr:
                if key == "hour":
                    try:
                        val = int(val)
                    except ValueError:
                        await message.reply("⚠️ Please send a number between 0 and 23.")
                        return True
                user = user_svc.get_by_telegram_id(message.from_user.id)
                if user:
                    user_svc.update_preferences(user, **{attr: val})
                await message.reply(f"✅ *{key}* updated to `{val}`.")
            else:
                await message.reply("⚠️ Unknown setting.")
        finally:
            db.close()
            conversation_manager.clear(tid)
        return True

    if state.phase == ConversationPhase.AWAITING_CLARIFICATION:
        # User replied with clarification — merge with original and re-parse
        combined = f"{state.original_message}\n\nClarification: {text}"
        conversation_manager.clear(tid)
        await _parse_and_respond(message, combined)
        return True

    return False


# ── Main Text Handler ─────────────────────────────────────


@router.message(F.text & ~F.text.startswith("/"))
async def handle_text_message(message: Message) -> None:
    """Main handler: parse user text into actions and present for approval."""
    text = message.text
    if not text or len(text.strip()) < 3:
        return

    # In groups, only reply when explicitly addressed
    if not await _should_respond_in_group(message):
        return

    # Strip the @bot mention from the text in group chats
    if _is_group_chat(message) and message.bot:
        try:
            me = await message.bot.me()
            if me.username:
                text = text.replace(f"@{me.username}", "").strip()
        except Exception:
            pass

    # Check for pending multi-turn state
    if await _handle_clarification_reply(message, text):
        return

    await _parse_and_respond(message, text)


async def _parse_and_respond(message: Message, text: str) -> None:
    """Core parse-and-respond logic shared by text and voice handlers."""
    db = SessionLocal()
    try:
        user_svc = UserService(db)
        user = user_svc.get_or_create(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )

        await message.bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)

        provider = _get_provider()
        parser = TaskParser(provider)
        result = await parser.parse(text, timezone=user.timezone)

        if result.error:
            await message.reply(f"⚠️ Parsing failed: {result.error}\nPlease try again.")
            return

        if not result.has_actions:
            await message.reply(
                "🤔 I couldn't detect any actionable items in your message.\n"
                "Try something like:\n"
                '_"Remind me to call the dentist tomorrow at 3pm"_'
            )
            return

        # Check for low-confidence actions that need clarification
        needs_clarification = any(a.confidence < 0.5 for a in result.actions)
        if needs_clarification:
            low = [a for a in result.actions if a.confidence < 0.5]
            conversation_manager.set_awaiting_clarification(
                telegram_id=message.from_user.id,
                pending_actions=[a.model_dump() for a in result.actions],
                clarification_index=0,
                original_message=text,
            )
            items = "\n".join(f"  • {a.title}" for a in low)
            await message.reply(
                f"🤔 I'm not sure about these items:\n{items}\n\n"
                "Could you provide more details? Or say *skip* to proceed anyway."
            )
            return

        # Create parse session and tasks
        task_svc = TaskService(db)
        parse_session = task_svc.create_parse_session(
            user_id=user.id,
            chat_id=message.chat.id,
            message_text=text,
            message_id=message.message_id,
        )
        tasks = task_svc.create_tasks_from_actions(
            user_id=user.id,
            parse_session_id=parse_session.id,
            actions=result.actions,
            timezone=user.timezone,
        )

        approval_text = format_parsed_actions(tasks)
        task_ids = [t.id for t in tasks]
        keyboard = approval_keyboard(task_ids)

        bot_msg = await message.reply(approval_text, reply_markup=keyboard)
        task_svc.update_parse_session_bot_message(parse_session.id, bot_msg.message_id)

    except Exception as exc:
        logger.error("Error handling message: %s", exc, exc_info=True)
        await message.reply("⚠️ Something went wrong. Please try again.")
    finally:
        db.close()


@router.message(F.forward_date)
async def handle_forwarded_message(message: Message) -> None:
    """Handle forwarded messages – treat them the same as direct text."""
    if message.text:
        await handle_text_message(message)


def register_message_handlers(dp: Dispatcher) -> None:
    dp.include_router(router)
