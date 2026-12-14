"""ClaudeAI over the Messages API. Reads only ANTHROPIC_API_KEY (STT lives elsewhere)."""

import base64

import httpx
from pydantic import ValidationError

from app.services.ai.models import CHAT_MODEL, VISION_MODEL
from app.services.ai.port import (
    AIError,
    AINotConfigured,
    AIResult,
    AISchemaError,
    Tool,
    ToolCall,
)

_URL = "https://api.anthropic.com/v1/messages"


class ClaudeAI:
    demo_data = False

    def __init__(self, api_key: str, stt_provider: str = "", client: httpx.Client | None = None):
        self._key = api_key
        self._stt_provider = stt_provider
        self._client = client or httpx.Client(timeout=30)

    def _post(self, model: str, content: list, tools: list[dict], force: str | None = None) -> list[dict]:
        body: dict = {
            "model": model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": content}],
            "tools": tools,
        }
        if force:
            body["tool_choice"] = {"type": "tool", "name": force}
        try:
            r = self._client.post(
                _URL,
                json=body,
                headers={"x-api-key": self._key, "anthropic-version": "2023-06-01"},
            )
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise AIError(f"IA no disponible: {type(e).__name__}") from e
        return r.json().get("content", [])

    def structured(self, prompt, schema, *, session_id, image=None):
        content: list = [{"type": "text", "text": prompt}]
        model = CHAT_MODEL
        if image is not None:
            model = VISION_MODEL
            data = base64.b64encode(image).decode()
            content.insert(
                0, {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}}
            )
        tool = {"name": "responder", "description": "Responde con este esquema", "input_schema": schema.model_json_schema()}
        blocks = self._post(model, content, [tool], force="responder")
        raw = next((b["input"] for b in blocks if b.get("type") == "tool_use"), None)
        try:
            return AIResult(schema.model_validate(raw), demo_data=False)
        except ValidationError as e:
            raise AISchemaError(f"respuesta de IA fuera de esquema: {e.error_count()} errores") from e

    def tool_call(self, prompt, tools: list[Tool], *, session_id):
        specs = [{"name": t.name, "description": t.description, "input_schema": t.schema or {"type": "object"}} for t in tools]
        blocks = self._post(CHAT_MODEL, [{"type": "text", "text": prompt}], specs)
        return AIResult([ToolCall(b["name"], b["input"]) for b in blocks if b.get("type") == "tool_use"])

    def transcribe(self, audio, *, session_id):
        # Server STT is a separate provider (STT_PROVIDER / STT_API_KEY); no adapter is verified yet.
        raise AINotConfigured("STT no configurado: falta un proveedor de transcripción")
