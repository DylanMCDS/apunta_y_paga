"""AI port: the LLM understands, code computes. Output is always validated against a schema."""

from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class AIError(Exception):
    pass


class AINotConfigured(AIError):
    pass


class AISchemaError(AIError):
    """The model answered, but not in the shape the schema demands.

    `tokens` is what that (billed) answer cost, so the session cap still counts it."""

    def __init__(self, message: str, tokens: int = 0):
        super().__init__(message)
        self.tokens = tokens


class AISessionCapExceeded(AIError):
    pass


@dataclass(frozen=True)
class AIResult:
    value: Any
    demo_data: bool = False
    tokens: int = 0


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ToolCall:
    name: str
    input: dict


class AIPort(Protocol):
    demo_data: bool

    def structured(
        self, prompt: str, schema: type[T], *, session_id: str, image: bytes | None = None
    ) -> AIResult: ...

    def tool_call(self, prompt: str, tools: list[Tool], *, session_id: str) -> AIResult: ...

    def transcribe(self, audio: bytes, *, session_id: str) -> AIResult: ...
