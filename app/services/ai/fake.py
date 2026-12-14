"""FakeAI replays recorded responses. Every result carries demo_data=True."""

import json
from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.services.ai.port import AIResult, AISchemaError, Tool, ToolCall

_RECORDINGS = Path(__file__).with_name("demo_responses.json")

_PLACEHOLDER = {str: "demo", int: 0, float: 0.0, bool: False, list: [], dict: {}}


def _placeholder(schema: type[BaseModel]) -> dict:
    return {
        name: _PLACEHOLDER.get(f.annotation, None)
        for name, f in schema.model_fields.items()
        if f.is_required()
    }


class FakeAI:
    demo_data = True

    def __init__(
        self,
        responses: dict | None = None,
        transcript: str = "demo: una orden de tacos",
        tokens_per_call: int = 0,
    ):
        self.responses = responses or {}
        self.transcript = transcript
        self.tokens_per_call = tokens_per_call
        self.calls = 0

    @classmethod
    def from_recordings(cls) -> "FakeAI":
        """FakeAI loaded with the recorded demo responses shipped in demo_responses.json."""
        return cls(json.loads(_RECORDINGS.read_text(encoding="utf-8")))

    def structured(self, prompt, schema, *, session_id, image=None):
        self.calls += 1
        raw = self.responses.get(prompt, _placeholder(schema))
        try:
            return AIResult(schema.model_validate(raw), demo_data=True, tokens=self.tokens_per_call)
        except ValidationError as e:
            raise AISchemaError(f"respuesta de IA fuera de esquema: {e.error_count()} errores", tokens=self.tokens_per_call) from e

    def tool_call(self, prompt, tools: list[Tool], *, session_id):
        self.calls += 1
        raw = self.responses.get(prompt)
        if raw is None:
            raw = {"name": tools[0].name, "input": {}} if tools else None
        return AIResult(
            [ToolCall(raw["name"], raw["input"])] if raw else [], demo_data=True, tokens=self.tokens_per_call
        )

    def transcribe(self, audio, *, session_id):
        self.calls += 1
        return AIResult(self.transcript, demo_data=True, tokens=self.tokens_per_call)
