import pytest
from pydantic import BaseModel

from app.config import Settings
from app.services.ai import (
    AINotConfigured,
    AISchemaError,
    AISessionCapExceeded,
    ClaudeAI,
    FakeAI,
    GuardedAI,
    get_ai,
)
from app.services.ai.models import CHAT_MODEL, VISION_MODEL


class Plato(BaseModel):
    nombre: str
    precio_centavos: int


def _settings(**kw) -> Settings:
    return Settings(_env_file=None, **kw)


def test_models_are_pinned_in_one_place():
    assert CHAT_MODEL == "claude-haiku-5-5"
    assert VISION_MODEL == "claude-sonnet-5-5"


def test_output_not_matching_schema_is_rejected():
    ai = FakeAI({"menu": {"nombre": "Taco"}})  # precio_centavos missing
    with pytest.raises(AISchemaError):
        ai.structured("menu", Plato, session_id="s1")


def test_fake_is_used_only_in_demo_mode_and_flagged():
    fake = get_ai(_settings(demo_mode=True))
    assert isinstance(fake.inner, FakeAI)
    assert fake.demo_data is True
    out = fake.structured("hola", Plato, session_id="s1")
    assert out.demo_data is True and out.value.nombre

    real = get_ai(_settings(anthropic_api_key="k", demo_mode=True))
    assert isinstance(real.inner, ClaudeAI)
    assert real.demo_data is False


def test_missing_key_without_demo_mode_errors():
    with pytest.raises(AINotConfigured, match="IA no configurada"):
        get_ai(_settings())


def test_session_message_cap_is_enforced():
    ai = GuardedAI(FakeAI({"q": {"nombre": "Taco", "precio_centavos": 100}}), max_messages=2)
    ai.structured("q", Plato, session_id="a")
    ai.structured("q2", Plato, session_id="a")
    with pytest.raises(AISessionCapExceeded):
        ai.structured("q3", Plato, session_id="a")
    ai.structured("q3", Plato, session_id="b")  # other session unaffected


def test_repeated_question_is_cached_and_not_counted():
    inner = FakeAI({"q": {"nombre": "Taco", "precio_centavos": 100}})
    ai = GuardedAI(inner, max_messages=5)
    ai.structured("q", Plato, session_id="a")
    ai.structured("q", Plato, session_id="a")
    assert inner.calls == 1


class RespuestaMenu(BaseModel):
    respuesta: str


class FakeSTT:
    def __init__(self):
        self.heard: list[bytes] = []

    def transcribe(self, audio: bytes) -> str:
        self.heard.append(audio)
        return "dos tacos al pastor"


def test_configured_stt_provider_receives_the_audio():
    stt = FakeSTT()
    ai = ClaudeAI("k", stt=stt)
    out = ai.transcribe(b"audio", session_id="s")
    assert out.value == "dos tacos al pastor" and out.demo_data is False
    assert stt.heard == [b"audio"]
    with pytest.raises(AINotConfigured, match="STT no configurado"):
        ClaudeAI("k").transcribe(b"audio", session_id="s")


def test_get_ai_builds_the_stt_adapter_from_settings():
    ai = get_ai(_settings(anthropic_api_key="k", stt_provider="openai", stt_api_key="s"))
    assert ai.inner._stt is not None
    assert get_ai(_settings(anthropic_api_key="k")).inner._stt is None


def test_session_token_cap_is_enforced():
    inner = FakeAI({"q": {"nombre": "Taco", "precio_centavos": 100}}, tokens_per_call=60)
    ai = GuardedAI(inner, max_messages=50, max_tokens=100)
    ai.structured("q1", Plato, session_id="a")
    ai.structured("q2", Plato, session_id="a")  # 120 spent now
    with pytest.raises(AISessionCapExceeded, match="tokens"):
        ai.structured("q3", Plato, session_id="a")
    ai.structured("q3", Plato, session_id="b")  # other session unaffected


def test_claude_reports_token_usage_from_the_response():
    import httpx

    def handler(request):
        return httpx.Response(
            200,
            json={
                "content": [{"type": "tool_use", "name": "responder", "input": {"respuesta": "x"}}],
                "usage": {"input_tokens": 30, "output_tokens": 12},
            },
        )

    ai = ClaudeAI("k", client=httpx.Client(transport=httpx.MockTransport(handler)))
    out = ai.structured("hola", RespuestaMenu, session_id="s")
    assert out.value.respuesta == "x" and out.tokens == 42


def test_demo_factory_replays_a_recorded_menu_query():
    from app.services.ai import Tool

    ai = get_ai(_settings(demo_mode=True))
    out = ai.structured("¿Qué lleva el taco al pastor?", RespuestaMenu, session_id="s")
    assert out.demo_data is True
    assert "piña" in out.value.respuesta
    calls = ai.tool_call("agrega dos tacos al pastor", [Tool("agregar_item", "Agrega")], session_id="s")
    assert calls.value[0].name == "agregar_item" and calls.value[0].input["cantidad"] == 2


def test_billed_schema_failure_counts_against_the_token_cap():
    import httpx

    sent = []

    def handler(request):
        sent.append(1)
        return httpx.Response(
            200,
            json={
                "content": [{"type": "tool_use", "name": "responder", "input": {"nope": 1}}],
                "usage": {"input_tokens": 90, "output_tokens": 30},
            },
        )

    claude = ClaudeAI("k", client=httpx.Client(transport=httpx.MockTransport(handler)))
    ai = GuardedAI(claude, max_messages=50, max_tokens=100)
    with pytest.raises(AISchemaError):
        ai.structured("q1", RespuestaMenu, session_id="s")  # 120 billed, invalid
    with pytest.raises(AISessionCapExceeded, match="tokens"):
        ai.structured("q2", RespuestaMenu, session_id="s")
    assert len(sent) == 1  # the second request never reached Claude


def test_fake_schema_failure_also_counts_against_the_token_cap():
    inner = FakeAI({"q1": {"mal": 1}}, tokens_per_call=120)
    ai = GuardedAI(inner, max_messages=50, max_tokens=100)
    with pytest.raises(AISchemaError):
        ai.structured("q1", Plato, session_id="s")
    with pytest.raises(AISessionCapExceeded, match="tokens"):
        ai.structured("q2", Plato, session_id="s")
    assert inner.calls == 1


def test_vision_request_does_not_force_a_named_tool_choice():
    import json

    import httpx

    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "content": [{"type": "tool_use", "name": "responder", "input": {"respuesta": "x"}}],
                "usage": {"input_tokens": 5, "output_tokens": 5},
            },
        )

    ai = ClaudeAI("k", client=httpx.Client(transport=httpx.MockTransport(handler)))
    out = ai.structured("lee el menú", RespuestaMenu, session_id="s", image=b"\xff\xd8\xff\xe0test")
    assert out.value.respuesta == "x"
    assert seen["model"] == "claude-sonnet-5-5"
    assert seen["tool_choice"] == {"type": "auto"}
    assert seen["tools"][0]["strict"] is True
    assert seen["max_tokens"] <= 1024  # bounds the overshoot of the soft session cap


def test_claude_request_schema_is_strict_but_validation_uses_the_model():
    import json

    import httpx

    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "content": [{"type": "tool_use", "name": "responder", "input": {"respuesta": "x"}}],
                "usage": {"input_tokens": 1, "output_tokens": 1},
            },
        )

    ai = ClaudeAI("k", client=httpx.Client(transport=httpx.MockTransport(handler)))
    ai.structured("hola", RespuestaMenu, session_id="s")

    def objects(n):
        if isinstance(n, dict):
            if n.get("type") == "object" or "properties" in n:
                yield n
            for v in n.values():
                yield from objects(v)
        elif isinstance(n, list):
            for v in n:
                yield from objects(v)

    objs = list(objects(seen["tools"][0]["input_schema"]))
    assert objs
    for o in objs:
        assert o["additionalProperties"] is False
        assert set(o["required"]) == set(o.get("properties", []))
