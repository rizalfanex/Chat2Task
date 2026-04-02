"""Task service – manages task lifecycle from parsing to completion."""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.action_log import ActionLog
from app.models.task import ParseSession, Task
from app.schemas.action import DetectedAction

logger = logging.getLogger(__name__)


class TaskService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_parse_session(
        self,
        user_id: int,
        chat_id: int,
        message_text: str,
        message_id: int | None = None,
    ) -> ParseSession:
        session = ParseSession(
            user_id=user_id,
            telegram_chat_id=chat_id,
            source_message_text=message_text,
            source_message_id=message_id,
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session

    def create_tasks_from_actions(
        self,
        user_id: int,
        parse_session_id: int,
        actions: list[DetectedAction],
        timezone: str = "Asia/Jakarta",
    ) -> list[Task]:
        tasks = []
        for action in actions:
            task = Task(
                user_id=user_id,
                parse_session_id=parse_session_id,
                action_type=action.action_type.value,
                title=action.title,
                description=action.description,
                original_text=action.original_text,
                status="pending_approval",
                confidence=action.confidence,
                due_date=action.due_date,
                due_time=action.due_time,
                timezone=timezone,
                recurrence_pattern=action.recurrence,
                target_channel=action.target_channel,
                draft_content=action.draft_content,
            )
            self.db.add(task)
            tasks.append(task)

        self.db.commit()
        for t in tasks:
            self.db.refresh(t)
            self._log(t.user_id, "created", task_id=t.id)
        return tasks

    def approve_task(self, task_id: int) -> Task | None:
        task = self.db.get(Task, task_id)
        if not task or task.status != "pending_approval":
            return None
        task.status = "approved"
        self.db.commit()
        self.db.refresh(task)
        self._log(task.user_id, "approved", task_id=task.id)
        return task

    def complete_task(self, task_id: int, result_text: str | None = None) -> Task | None:
        task = self.db.get(Task, task_id)
        if not task:
            return None
        task.status = "completed"
        task.completed_at = datetime.utcnow()
        if result_text:
            task.result_text = result_text
        self.db.commit()
        self.db.refresh(task)
        self._log(task.user_id, "completed", task_id=task.id)
        return task

    def cancel_task(self, task_id: int) -> Task | None:
        task = self.db.get(Task, task_id)
        if not task:
            return None
        task.status = "cancelled"
        self.db.commit()
        self.db.refresh(task)
        self._log(task.user_id, "cancelled", task_id=task.id)
        return task

    def get_task(self, task_id: int) -> Task | None:
        return self.db.get(Task, task_id)

    def get_user_tasks(
        self,
        user_id: int,
        status: str | None = None,
        limit: int = 50,
    ) -> list[Task]:
        q = self.db.query(Task).filter(Task.user_id == user_id)
        if status:
            q = q.filter(Task.status == status)
        return q.order_by(Task.created_at.desc()).limit(limit).all()

    def get_pending_tasks(self, user_id: int) -> list[Task]:
        return self.get_user_tasks(user_id, status="pending_approval")

    def get_active_tasks(self, user_id: int) -> list[Task]:
        return (
            self.db.query(Task)
            .filter(Task.user_id == user_id)
            .filter(Task.status.in_(["approved", "in_progress"]))
            .order_by(Task.due_date.asc().nullslast(), Task.created_at.desc())
            .all()
        )

    def update_parse_session_bot_message(self, session_id: int, bot_message_id: int) -> None:
        ps = self.db.get(ParseSession, session_id)
        if ps:
            ps.bot_message_id = bot_message_id
            self.db.commit()

    def _log(self, user_id: int, action: str, task_id: int | None = None, details: str | None = None) -> None:
        log = ActionLog(user_id=user_id, task_id=task_id, action=action, details=details)
        self.db.add(log)
        self.db.commit()
