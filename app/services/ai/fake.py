"""FakeAI replays recorded responses. Every result carries demo_data=True."""

from pydantic import BaseModel, ValidationError

from app.services.ai.port import AIResult, AISchemaError, Tool, ToolCall

_PLACEHOLDER = {str: "demo", int: 0, float: 0.0, bool: False, list: [], dict: {}}


def _placeholder(schema: type[BaseModel]) -> dict:
    return {
        name: _PLACEHOLDER.get(f.annotation, None)
        for name, f in schema.model_fields.items()
        if f.is_required()
    }


class FakeAI:
    demo_data = True

    def __init__(self, responses: dict | None = None, transcript: str = "demo: una orden de tacos"):
        self.responses = responses or {}
        self.transcript = transcript
        self.calls = 0

    def structured(self, prompt, schema, *, session_id, image=None):
        self.calls += 1
        raw = self.responses.get(prompt, _placeholder(schema))
        try:
            return AIResult(schema.model_validate(raw), demo_data=True)
        except ValidationError as e:
            raise AISchemaError(f"respuesta de IA fuera de esquema: {e.error_count()} errores") from e

    def tool_call(self, prompt, tools: list[Tool], *, session_id):
        self.calls += 1
        raw = self.responses.get(prompt)
        if raw is None:
            raw = {"name": tools[0].name, "input": {}} if tools else None
        return AIResult([ToolCall(raw["name"], raw["input"])] if raw else [], demo_data=True)

    def transcribe(self, audio, *, session_id):
        self.calls += 1
        return AIResult(self.transcript, demo_data=True)
