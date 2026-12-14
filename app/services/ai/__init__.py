"""AI port entry point: `get_ai(settings)` returns a guarded port (caps + cache)."""

import hashlib
import json
from collections import OrderedDict, defaultdict

from app.config import Settings
from app.services.ai.claude import ClaudeAI
from app.services.ai.fake import FakeAI
from app.services.ai.port import (
    AIError,
    AINotConfigured,
    AIPort,
    AIResult,
    AISchemaError,
    AISessionCapExceeded,
    Tool,
    ToolCall,
)
from app.services.ai.stt import build_stt

__all__ = [
    "AIError", "AINotConfigured", "AIPort", "AIResult", "AISchemaError", "AISessionCapExceeded",
    "ClaudeAI", "FakeAI", "GuardedAI", "Tool", "ToolCall", "get_ai",
]

DEFAULT_MAX_MESSAGES = 30
# SOFT cap (Dylan's decision, APY-062 #996): a request may overshoot by at most one
# response (<= 1024 output tokens + that request's input); once reached, no further
# provider request is dispatched in the session. Billed invalid-structured responses count.
DEFAULT_MAX_TOKENS = 40_000
_CACHE_SIZE = 256


class GuardedAI:
    """Per-session message cap plus a response cache for repeated text questions.

    The token cap is soft by design: a call's cost is unknown before dispatch, so the
    call that crosses it completes (overshoot bounded by ClaudeAI max_tokens=1024 output
    plus its input) and every later call in that session is refused."""

    def __init__(
        self,
        inner: AIPort,
        max_messages: int = DEFAULT_MAX_MESSAGES,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ):
        self.inner = inner
        self.max_messages = max_messages
        self.max_tokens = max_tokens
        self._used: dict[str, int] = defaultdict(int)
        self._tokens: dict[str, int] = defaultdict(int)
        self._cache: OrderedDict[str, AIResult] = OrderedDict()

    @property
    def demo_data(self) -> bool:
        return self.inner.demo_data

    def _spend(self, session_id: str) -> None:
        if self._used[session_id] >= self.max_messages:
            raise AISessionCapExceeded("Límite de mensajes de IA alcanzado en esta sesión")
        if self._tokens[session_id] >= self.max_tokens:
            raise AISessionCapExceeded("Límite de tokens de IA alcanzado en esta sesión")
        self._used[session_id] += 1

    def _record(self, session_id: str, result: AIResult) -> AIResult:
        self._tokens[session_id] += result.tokens
        return result

    def structured(self, prompt, schema, *, session_id, image=None):
        # Only text questions are cached; images are one-off.
        key = None
        if image is None:
            key = hashlib.sha256(json.dumps([prompt, schema.__qualname__, schema.model_json_schema()], sort_keys=True).encode()).hexdigest()
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
        self._spend(session_id)
        try:
            inner = self.inner.structured(prompt, schema, session_id=session_id, image=image)
        except AISchemaError as e:  # billed answer: it still counts against the cap
            self._tokens[session_id] += e.tokens
            raise
        result = self._record(session_id, inner)
        if key is not None:
            self._cache[key] = result
            if len(self._cache) > _CACHE_SIZE:
                self._cache.popitem(last=False)
        return result

    def tool_call(self, prompt, tools, *, session_id):
        self._spend(session_id)
        return self._record(session_id, self.inner.tool_call(prompt, tools, session_id=session_id))

    def transcribe(self, audio, *, session_id):
        self._spend(session_id)
        return self._record(session_id, self.inner.transcribe(audio, session_id=session_id))


def get_ai(settings: Settings) -> GuardedAI:
    if settings.anthropic_api_key:
        stt = build_stt(settings.stt_provider, settings.stt_api_key)
        return GuardedAI(ClaudeAI(settings.anthropic_api_key, stt=stt))
    if settings.demo_mode:
        return GuardedAI(FakeAI.from_recordings())
    raise AINotConfigured("IA no configurada: falta ANTHROPIC_API_KEY")
