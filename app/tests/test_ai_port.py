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
