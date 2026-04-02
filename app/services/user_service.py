"""User service – manages user records and preferences."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.models.user import User

logger = logging.getLogger(__name__)


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create(
        self,
        telegram_id: int,
        username: str | None = None,
        first_name: str | None = None,
    ) -> User:
        user = self.db.query(User).filter(User.telegram_id == telegram_id).first()
        if user:
            # Update profile info if changed
            changed = False
            if username and user.username != username:
                user.username = username
                changed = True
            if first_name and user.first_name != first_name:
                user.first_name = first_name
                changed = True
            if changed:
                self.db.commit()
            return user

        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        logger.info("Created new user: %s (tg:%d)", first_name, telegram_id)
        return user

    def get_by_telegram_id(self, telegram_id: int) -> User | None:
        return self.db.query(User).filter(User.telegram_id == telegram_id).first()

    def update_preferences(
        self,
        user: User,
        preferred_language: str | None = None,
        timezone: str | None = None,
        default_reminder_hour: int | None = None,
        draft_style: str | None = None,
        summary_style: str | None = None,
    ) -> User:
        if preferred_language is not None:
            user.preferred_language = preferred_language
        if timezone is not None:
            user.timezone = timezone
        if default_reminder_hour is not None:
            user.default_reminder_hour = default_reminder_hour
        if draft_style is not None:
            user.draft_style = draft_style
        if summary_style is not None:
            user.summary_style = summary_style
        self.db.commit()
        self.db.refresh(user)
        return user
