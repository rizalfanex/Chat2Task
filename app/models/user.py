"""User model with preferences."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Preferences
    preferred_language: Mapped[str] = mapped_column(String(10), default="auto")
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Jakarta")
    default_reminder_hour: Mapped[int] = mapped_column(Integer, default=9)
    draft_style: Mapped[str] = mapped_column(String(20), default="concise")
    summary_style: Mapped[str] = mapped_column(String(20), default="concise")

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    tasks: Mapped[list["Task"]] = relationship("Task", back_populates="user")  # noqa: F821
    reminders: Mapped[list["Reminder"]] = relationship("Reminder", back_populates="user")  # noqa: F821

    def __repr__(self) -> str:
        return f"<User {self.telegram_id} ({self.first_name})>"
