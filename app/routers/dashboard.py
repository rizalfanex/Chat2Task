"""Web dashboard – simple Jinja2-based task viewer."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.database import SessionLocal
from app.models.task import Task

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    db = SessionLocal()
    try:
        total = db.query(Task).count()
        pending = db.query(Task).filter(Task.status == "pending_approval").count()
        approved = db.query(Task).filter(Task.status == "approved").count()
        completed = db.query(Task).filter(Task.status == "completed").count()

        tasks = db.query(Task).order_by(Task.created_at.desc()).limit(20).all()

        return templates.TemplateResponse(request, "dashboard.html", {
            "stats": {
                "total": total,
                "pending": pending,
                "approved": approved,
                "completed": completed,
            },
            "tasks": tasks,
        })
    finally:
        db.close()


@router.get("/tasks", response_class=HTMLResponse)
async def task_list(request: Request, status: str | None = None):
    db = SessionLocal()
    try:
        q = db.query(Task)
        if status:
            q = q.filter(Task.status == status)
        tasks = q.order_by(Task.created_at.desc()).limit(100).all()

        return templates.TemplateResponse(request, "tasks.html", {
            "tasks": tasks,
            "status_filter": status,
        })
    finally:
        db.close()
