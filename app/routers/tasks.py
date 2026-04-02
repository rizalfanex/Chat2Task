"""REST API for task management (supplement to Telegram interface)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.database import SessionLocal
from app.schemas.task import TaskListOut, TaskOut, TaskUpdate
from app.services.task_service import TaskService

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("/", response_model=TaskListOut)
async def list_tasks(
    telegram_id: int = Query(..., description="Telegram user ID"),
    status: str | None = Query(None, description="Filter by status"),
    limit: int = Query(50, ge=1, le=200),
) -> TaskListOut:
    db = SessionLocal()
    try:
        from app.services.user_service import UserService

        user_svc = UserService(db)
        user = user_svc.get_by_telegram_id(telegram_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        task_svc = TaskService(db)
        tasks = task_svc.get_user_tasks(user.id, status=status, limit=limit)
        return TaskListOut(
            tasks=[TaskOut.model_validate(t) for t in tasks],
            total=len(tasks),
        )
    finally:
        db.close()


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(task_id: int) -> TaskOut:
    db = SessionLocal()
    try:
        task_svc = TaskService(db)
        task = task_svc.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        return TaskOut.model_validate(task)
    finally:
        db.close()


@router.patch("/{task_id}", response_model=TaskOut)
async def update_task(task_id: int, update: TaskUpdate) -> TaskOut:
    db = SessionLocal()
    try:
        task_svc = TaskService(db)
        task = task_svc.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        if update.title is not None:
            task.title = update.title
        if update.description is not None:
            task.description = update.description
        if update.due_date is not None:
            task.due_date = update.due_date
        if update.due_time is not None:
            task.due_time = update.due_time
        if update.status is not None:
            task.status = update.status

        db.commit()
        db.refresh(task)
        return TaskOut.model_validate(task)
    finally:
        db.close()


@router.post("/{task_id}/approve", response_model=TaskOut)
async def approve_task(task_id: int) -> TaskOut:
    db = SessionLocal()
    try:
        task_svc = TaskService(db)
        task = task_svc.approve_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found or already processed")
        return TaskOut.model_validate(task)
    finally:
        db.close()


@router.post("/{task_id}/cancel", response_model=TaskOut)
async def cancel_task(task_id: int) -> TaskOut:
    db = SessionLocal()
    try:
        task_svc = TaskService(db)
        task = task_svc.cancel_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        return TaskOut.model_validate(task)
    finally:
        db.close()
