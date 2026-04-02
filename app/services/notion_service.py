"""Notion integration – creates database entries for Chat2Task items."""

from __future__ import annotations

import logging
from datetime import datetime

from app.config import settings

logger = logging.getLogger(__name__)

_client = None


def _get_client():
    """Lazy-init Notion client."""
    global _client
    if _client is not None:
        return _client

    if not settings.NOTION_ENABLED or not settings.NOTION_API_KEY:
        return None

    try:
        from notion_client import Client
    except ImportError:
        logger.warning("notion-client not installed. Run: pip install notion-client")
        return None

    _client = Client(auth=settings.NOTION_API_KEY)
    return _client


class NotionService:
    """Creates Notion database pages for approved tasks."""

    STATUS_MAP = {
        "pending_approval": "To Do",
        "approved": "To Do",
        "in_progress": "In Progress",
        "completed": "Done",
        "cancelled": "Cancelled",
    }

    def create_task_page(
        self,
        title: str,
        action_type: str,
        status: str = "approved",
        due_date: str | None = None,
        description: str | None = None,
        task_id: int | None = None,
    ) -> dict | None:
        """Create a page in the configured Notion database."""
        client = _get_client()
        if not client or not settings.NOTION_DATABASE_ID:
            return None

        properties: dict = {
            "Name": {"title": [{"text": {"content": title}}]},
            "Type": {"select": {"name": action_type}},
            "Status": {"select": {"name": self.STATUS_MAP.get(status, "To Do")}},
        }

        if due_date:
            properties["Due"] = {"date": {"start": due_date}}

        if task_id is not None:
            properties["Task ID"] = {"number": task_id}

        children = []
        if description:
            children.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"text": {"content": description[:2000]}}]
                },
            })

        try:
            page = client.pages.create(
                parent={"database_id": settings.NOTION_DATABASE_ID},
                properties=properties,
                children=children or None,
            )
            logger.info("Created Notion page: %s", page["id"])
            return page
        except Exception as exc:
            logger.error("Failed to create Notion page: %s", exc)
            return None

    def update_task_status(self, page_id: str, status: str) -> bool:
        """Update the status of an existing Notion page."""
        client = _get_client()
        if not client:
            return False

        try:
            client.pages.update(
                page_id=page_id,
                properties={
                    "Status": {"select": {"name": self.STATUS_MAP.get(status, "To Do")}},
                },
            )
            return True
        except Exception as exc:
            logger.error("Failed to update Notion page %s: %s", page_id, exc)
            return False

    def is_available(self) -> bool:
        return settings.NOTION_ENABLED and _get_client() is not None
