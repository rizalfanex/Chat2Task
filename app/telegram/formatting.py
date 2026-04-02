"""Message formatting helpers for Telegram output."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.reminder import Reminder
    from app.models.task import Task


ACTION_TYPE_EMOJI = {
    "reminder": "⏰",
    "recurring_reminder": "🔁",
    "summary": "📝",
    "draft": "✉️",
}


def format_parsed_actions(tasks: list[Task]) -> str:
    """Format detected tasks for the approval message."""
    if not tasks:
        return "No actionable items detected."

    lines = ["🎯 *Detected Actions*\n"]

    for i, task in enumerate(tasks, 1):
        emoji = ACTION_TYPE_EMOJI.get(task.action_type, "•")
        conf_bar = _confidence_indicator(task.confidence)

        lines.append(f"{emoji} *#{task.id}* — {_escape_md(task.title)}")
        lines.append(f"   Type: `{task.action_type}` {conf_bar}")

        if task.due_date:
            time_str = f" {task.due_time}" if task.due_time else ""
            lines.append(f"   📅 {task.due_date}{time_str}")

        if task.recurrence_pattern:
            lines.append(f"   🔁 {task.recurrence_pattern}")

        if task.target_channel:
            lines.append(f"   📨 To: {_escape_md(task.target_channel)}")

        if task.description:
            lines.append(f"   _{_escape_md(task.description[:100])}_")

        lines.append("")

    lines.append("Use the buttons below to approve or cancel each action.")
    return "\n".join(lines)


def format_task_approved(task: Task) -> str:
    """Confirmation message when a task is approved."""
    emoji = ACTION_TYPE_EMOJI.get(task.action_type, "✅")
    return f"{emoji} *#{task.id}* approved: {_escape_md(task.title)}"


def format_task_cancelled(task: Task) -> str:
    return f"❌ *#{task.id}* cancelled: {_escape_md(task.title)}"


def format_reminder_notification(task: Task | None, reminder: Reminder) -> str:
    """Format a reminder notification message."""
    title = task.title if task else "Reminder"
    desc = task.description if task and task.description else ""

    lines = [
        "⏰ *Reminder*",
        "",
        f"📌 {_escape_md(title)}",
    ]
    if desc:
        lines.append(f"_{_escape_md(desc[:200])}_")
    lines.append("")
    lines.append("What would you like to do?")
    return "\n".join(lines)


def format_summary_result(task: Task, summary: str) -> str:
    return f"📝 *Summary for #{task.id}*\n\n{_escape_md(summary)}"


def format_draft_result(task: Task, draft: str) -> str:
    lines = [
        f"✉️ *Draft #{task.id}*",
    ]
    if task.target_channel:
        lines.append(f"To: {_escape_md(task.target_channel)}")
    lines.append("")
    lines.append(_escape_md(draft))
    lines.append("\n_Copy and send when ready._")
    return "\n".join(lines)


def format_task_list(tasks: list[Task]) -> str:
    """Format a task inbox list."""
    if not tasks:
        return "📭 No active tasks."

    lines = ["📋 *Task Inbox*\n"]
    for task in tasks:
        emoji = ACTION_TYPE_EMOJI.get(task.action_type, "•")
        status_icon = _status_icon(task.status)
        date_str = f" | 📅 {task.due_date}" if task.due_date else ""
        lines.append(f"{emoji} {status_icon} *#{task.id}* {_escape_md(task.title)}{date_str}")

    return "\n".join(lines)


def _confidence_indicator(confidence: float) -> str:
    if confidence >= 0.9:
        return "🟢"
    if confidence >= 0.7:
        return "🟡"
    return "🔴"


def _status_icon(status: str) -> str:
    icons = {
        "pending_approval": "⏳",
        "approved": "✅",
        "in_progress": "🔄",
        "completed": "✔️",
        "cancelled": "❌",
    }
    return icons.get(status, "•")


def _escape_md(text: str) -> str:
    """Escape Markdown v1 special characters (safe subset)."""
    # Only escape characters that could break formatting
    for ch in ("_", "*", "`", "["):
        text = text.replace(ch, f"\\{ch}")
    return text
