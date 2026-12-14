"""Server-side speech to text, chosen by STT_PROVIDER. Only providers listed here are supported."""

from typing import Protocol

import httpx

from app.services.ai.port import AIError


class STT(Protocol):
    def transcribe(self, audio: bytes) -> str: ...


class OpenAIWhisperSTT:
    """OpenAI audio transcriptions endpoint (STT_PROVIDER=openai, key in STT_API_KEY)."""

    _URL = "https://api.openai.com/v1/audio/transcriptions"

    def __init__(self, api_key: str, client: httpx.Client | None = None):
        self._key = api_key
        self._client = client or httpx.Client(timeout=60)

    def transcribe(self, audio: bytes) -> str:
        try:
            r = self._client.post(
                self._URL,
                headers={"Authorization": f"Bearer {self._key}"},
                data={"model": "whisper-1", "language": "es"},
                files={"file": ("audio.webm", audio, "application/octet-stream")},
            )
            r.raise_for_status()
            return r.json()["text"]
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise AIError(f"STT no disponible: {type(e).__name__}") from e


def build_stt(provider: str, api_key: str) -> STT | None:
    """Adapter for the configured provider, or None when STT is not (fully) configured."""
    if provider.lower() == "openai" and api_key:
        return OpenAIWhisperSTT(api_key)
    return None
