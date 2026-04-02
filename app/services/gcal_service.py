"""Google Calendar integration – creates events from approved reminders."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

# Lazy imports – these are optional dependencies
_service = None


def _get_calendar_service():
    """Build or return cached Google Calendar API service."""
    global _service
    if _service is not None:
        return _service

    if not settings.GOOGLE_CALENDAR_ENABLED:
        return None

    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        logger.warning("Google Calendar dependencies not installed. Run: pip install google-api-python-client google-auth-oauthlib")
        return None

    SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
    creds = None
    token_path = Path(settings.GOOGLE_TOKEN_FILE)
    creds_path = Path(settings.GOOGLE_CREDENTIALS_FILE)

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not creds_path.exists():
                logger.warning("Google credentials file not found: %s", creds_path)
                return None
            flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
            creds = flow.run_local_server(port=0)

        token_path.write_text(creds.to_json())

    _service = build("calendar", "v3", credentials=creds)
    return _service


class GoogleCalendarService:
    """Creates Google Calendar events from Chat2Task reminders."""

    def create_event(
        self,
        title: str,
        start_dt: datetime,
        description: str | None = None,
        duration_minutes: int = 60,
        timezone: str = "Asia/Jakarta",
    ) -> dict | None:
        """Create a calendar event. Returns the event dict or None if unavailable."""
        service = _get_calendar_service()
        if not service:
            return None

        end_dt = start_dt + timedelta(minutes=duration_minutes)

        event = {
            "summary": title,
            "description": description or f"Created by Chat2Task",
            "start": {
                "dateTime": start_dt.isoformat(),
                "timeZone": timezone,
            },
            "end": {
                "dateTime": end_dt.isoformat(),
                "timeZone": timezone,
            },
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "popup", "minutes": 10},
                ],
            },
        }

        try:
            created = service.events().insert(calendarId="primary", body=event).execute()
            logger.info("Created Google Calendar event: %s", created.get("htmlLink"))
            return created
        except Exception as exc:
            logger.error("Failed to create Google Calendar event: %s", exc)
            return None

    def is_available(self) -> bool:
        return settings.GOOGLE_CALENDAR_ENABLED and _get_calendar_service() is not None
