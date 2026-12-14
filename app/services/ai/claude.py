"""ClaudeAI over the Messages API. Reads only ANTHROPIC_API_KEY; STT is an injected adapter (see stt.py)."""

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
from app.services.ai.stt import STT

_URL = "https://api.anthropic.com/v1/messages"
MAX_OUTPUT_TOKENS = 1024


def strict_schema(node):
    """Anthropic strict tool use needs additionalProperties:false and every property required
    on each object. Applied to the request copy only; validation uses the original model."""
    if isinstance(node, list):
        return [strict_schema(n) for n in node]
    if not isinstance(node, dict):
        return node
    out = {k: strict_schema(v) for k, v in node.items()}
    if out.get("type") == "object" or "properties" in out:
        out["additionalProperties"] = False
        out["required"] = list(out.get("properties", {}))
    return out


_UNSUPPORTED = (b"GIF8", b"BM", b"II*\x00", b"MM\x00*")  # GIF, BMP, TIFF: recognised, not accepted


def _media_block(data: bytes) -> dict:
    """Pick the Messages API block from the file signature. An unrecognised signature keeps the
    legacy image/jpeg default (the API rejects bad bytes); a recognised unsupported one is refused."""
    if data.startswith(b"%PDF-"):
        kind, media = "document", "application/pdf"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        kind, media = "image", "image/png"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        kind, media = "image", "image/webp"
    elif data.startswith(_UNSUPPORTED) or data[4:8] == b"ftyp":
        raise AIError("Tipo de archivo no soportado: usa JPEG, PNG, WEBP o PDF")
    else:
        kind, media = "image", "image/jpeg"
    source = {"type": "base64", "media_type": media, "data": base64.b64encode(data).decode()}
    return {"type": kind, "source": source}


class ClaudeAI:
    demo_data = False
    max_output_tokens = MAX_OUTPUT_TOKENS

    def __init__(self, api_key: str, stt: STT | None = None, client: httpx.Client | None = None):
        self._key = api_key
        self._stt = stt
        self._client = client or httpx.Client(timeout=30)

    def _post(
        self, model: str, content: list, tools: list[dict], force: str | None = None
    ) -> tuple[list[dict], int]:
        body: dict = {
            "model": model,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "messages": [{"role": "user", "content": content}],
            "tools": tools,
        }
        if force:
            # Named tool_choice is rejected (HTTP 400) by claude-sonnet-5-5: use auto + strict tool use.
            body["tool_choice"] = {"type": "auto"}
            body["tools"] = [{**t, "strict": True} if t["name"] == force else t for t in tools]
        try:
            r = self._client.post(
                _URL,
                json=body,
                headers={"x-api-key": self._key, "anthropic-version": "2023-06-01"},
            )
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise AIError(f"IA no disponible: {type(e).__name__}") from e
        data = r.json()
        usage = data.get("usage", {})
        return data.get("content", []), usage.get("input_tokens", 0) + usage.get("output_tokens", 0)

    def structured(self, prompt, schema, *, session_id, image=None):
        content: list = [{"type": "text", "text": f"{prompt}\n\nResponde únicamente llamando a la herramienta responder."}]
        model = CHAT_MODEL
        if image is not None:
            model = VISION_MODEL
            content.insert(0, _media_block(image))
        tool = {"name": "responder", "description": "Responde con este esquema", "input_schema": strict_schema(schema.model_json_schema())}
        blocks, tokens = self._post(model, content, [tool], force="responder")
        raw = next((b["input"] for b in blocks if b.get("type") == "tool_use"), None)
        try:
            return AIResult(schema.model_validate(raw), demo_data=False, tokens=tokens)
        except ValidationError as e:
            raise AISchemaError(f"respuesta de IA fuera de esquema: {e.error_count()} errores", tokens=tokens) from e

    def tool_call(self, prompt, tools: list[Tool], *, session_id):
        specs = [{"name": t.name, "description": t.description, "input_schema": t.schema or {"type": "object"}} for t in tools]
        blocks, tokens = self._post(CHAT_MODEL, [{"type": "text", "text": prompt}], specs)
        calls = [ToolCall(b["name"], b["input"]) for b in blocks if b.get("type") == "tool_use"]
        return AIResult(calls, tokens=tokens)

    def transcribe(self, audio, *, session_id):
        if self._stt is None:
            raise AINotConfigured("STT no configurado: falta STT_PROVIDER/STT_API_KEY")
        return AIResult(self._stt.transcribe(audio))
