"""Inline keyboard builders for Telegram interactions."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def approval_keyboard(task_ids: list[int]) -> InlineKeyboardMarkup:
    """Build approval keyboard for a set of parsed tasks."""
    buttons = []

    if len(task_ids) > 1:
        buttons.append([
            InlineKeyboardButton(text="✅ Approve All", callback_data=f"approve_all:{','.join(map(str, task_ids))}"),
        ])

    for tid in task_ids:
        buttons.append([
            InlineKeyboardButton(text=f"✅ #{tid}", callback_data=f"approve:{tid}"),
            InlineKeyboardButton(text=f"❌ #{tid}", callback_data=f"cancel:{tid}"),
        ])

    buttons.append([
        InlineKeyboardButton(text="🗑 Ignore All", callback_data=f"ignore_all:{','.join(map(str, task_ids))}"),
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def reminder_action_keyboard(reminder_id: int) -> InlineKeyboardMarkup:
    """Build action keyboard for a fired reminder."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Done", callback_data=f"rdone:{reminder_id}"),
            InlineKeyboardButton(text="⏰ 10m", callback_data=f"rsnooze:{reminder_id}:10"),
        ],
        [
            InlineKeyboardButton(text="⏰ 1h", callback_data=f"rsnooze:{reminder_id}:60"),
            InlineKeyboardButton(text="📅 Tomorrow", callback_data=f"rsnooze:{reminder_id}:1440"),
        ],
    ])


def settings_keyboard() -> InlineKeyboardMarkup:
    """Settings menu."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🌐 Language", callback_data="set:language"),
            InlineKeyboardButton(text="🕐 Timezone", callback_data="set:timezone"),
        ],
        [
            InlineKeyboardButton(text="⏰ Default Hour", callback_data="set:hour"),
            InlineKeyboardButton(text="✍️ Draft Style", callback_data="set:draft_style"),
        ],
    ])
