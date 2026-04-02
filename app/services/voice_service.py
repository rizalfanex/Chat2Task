"""Voice message transcription via Whisper-compatible API."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class VoiceTranscriber:
    """Transcribes voice/audio files using a Whisper-compatible STT endpoint."""

    def __init__(self) -> None:
        base_url = (settings.STT_BASE_URL or settings.LLM_BASE_URL).rstrip("/")
        api_key = settings.STT_API_KEY or settings.LLM_API_KEY
        self.url = f"{base_url}/audio/transcriptions"
        self.model = settings.STT_MODEL
        self.headers = {"Authorization": f"Bearer {api_key}"}
        self.timeout = httpx.Timeout(60.0)

    async def transcribe_file(self, file_path: str | Path) -> str:
        """Transcribe an audio file to text."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            with open(path, "rb") as f:
                resp = await client.post(
                    self.url,
                    headers=self.headers,
                    files={"file": (path.name, f, "audio/ogg")},
                    data={"model": self.model, "response_format": "text"},
                )
            resp.raise_for_status()

            # Handle both JSON and plain text responses
            content_type = resp.headers.get("content-type", "")
            if "json" in content_type:
                data = resp.json()
                return data.get("text", str(data))
            return resp.text.strip()

    async def transcribe_telegram_voice(self, bot, voice_file_id: str) -> str:
        """Download a Telegram voice message and transcribe it."""
        file = await bot.get_file(voice_file_id)
        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
            tmp_path = tmp.name

        await bot.download_file(file.file_path, destination=tmp_path)
        try:
            transcript = await self.transcribe_file(tmp_path)
            logger.info("Transcribed voice message: %d chars", len(transcript))
            return transcript
        finally:
            Path(tmp_path).unlink(missing_ok=True)
