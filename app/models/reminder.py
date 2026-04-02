"""Reminder model for scheduled notifications."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    telegram_chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)

    # Schedule
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    # Status: scheduled | fired | snoozed | cancelled | done
    status: Mapped[str] = mapped_column(String(20), default="scheduled", index=True)
    snooze_count: Mapped[int] = mapped_column(Integer, default=0)

    fired_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    task: Mapped["Task"] = relationship("Task", back_populates="reminders")  # noqa: F821
    user: Mapped["User"] = relationship("User", back_populates="reminders")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Reminder {self.id} task={self.task_id} at={self.scheduled_at}>"
