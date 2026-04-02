"""Task and ParseSession models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ParseSession(Base):
    """Groups actions extracted from a single user message."""

    __tablename__ = "parse_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    telegram_chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    source_message_text: Mapped[str] = mapped_column(Text, nullable=False)
    bot_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    tasks: Mapped[list[Task]] = relationship("Task", back_populates="parse_session")


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    parse_session_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("parse_sessions.id"), nullable=True
    )

    # Action details
    action_type: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Status: pending_approval | approved | in_progress | completed | cancelled
    status: Mapped[str] = mapped_column(String(20), default="pending_approval", index=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)

    # Scheduling
    due_date: Mapped[str | None] = mapped_column(String(10), nullable=True)  # YYYY-MM-DD
    due_time: Mapped[str | None] = mapped_column(String(5), nullable=True)   # HH:MM
    timezone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    recurrence_pattern: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Draft-specific
    target_channel: Mapped[str | None] = mapped_column(String(255), nullable=True)
    draft_content: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Result (generated output for summaries/drafts)
    result_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="tasks")  # noqa: F821
    parse_session: Mapped[ParseSession | None] = relationship("ParseSession", back_populates="tasks")
    reminders: Mapped[list["Reminder"]] = relationship("Reminder", back_populates="task")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Task {self.id} [{self.action_type}] {self.title[:40]}>"
