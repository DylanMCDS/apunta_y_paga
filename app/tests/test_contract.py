"""Contract tests for APY-002: schemas, fixtures, state enums, pey Fake."""

import json
from pathlib import Path

import pytest

from app.fixtures import FIXTURE_SCHEMAS
from app.schemas import CobroEstado, SesionEstado
from app.services.pey.fake import FakePey
from app.services.pey.port import ChargeRequest

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _has_float(value) -> bool:
    if isinstance(value, float):
        return True
    if isinstance(value, dict):
        return any(_has_float(v) for v in value.values())
    if isinstance(value, list):
        return any(_has_float(v) for v in value)
    return False


def test_fixtures_validate_against_schemas():
    names = {p.stem for p in FIXTURES.glob("*.json")}
    assert names == set(FIXTURE_SCHEMAS)
    for name, schema in FIXTURE_SCHEMAS.items():
        data = json.loads((FIXTURES / f"{name}.json").read_text())
        assert data["demo_data"] is True, name
        assert not _has_float(data), f"{name}: money must be integer cents"
        schema.model_validate(data)


def test_cobro_states_match_idea_contract():
    assert [e.value for e in SesionEstado] == [
        "ABIERTA", "CUENTA_PEDIDA", "COBRANDO", "PARCIAL", "PAGADA", "CERRADA",
    ]
    assert [e.value for e in CobroEstado] == [
        "CREADO", "ENVIADO", "PAGADO", "RECHAZADO", "EXPIRADO", "ERROR", "CANCELADO",
    ]


def test_fake_pey_records_each_charge_once_per_idempotency_key():
    fake = FakePey(webhook_secret="s")
    req = ChargeRequest(
        idempotency_key="k1", amount_cents=10120, metodo="codi_push", phone_e164="+525500000000"
    )
    a = fake.create_charge(req)
    b = fake.create_charge(req)
    assert a.reference == b.reference
    assert len(fake.charges) == 1
    fake.create_charge(req.model_copy(update={"idempotency_key": "k2"}))
    assert len(fake.charges) == 2
    assert fake.get_charge(a.reference).amount_cents == 10120
    body = b'{"x":1}'
    assert fake.verify_signature(body, fake.sign(body))
    assert not fake.verify_signature(body, "bad")
    with pytest.raises(ValueError):
        fake.create_charge(req.model_copy(update={"idempotency_key": "k3", "amount_cents": 0}))
