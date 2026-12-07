"""APY-016: signed, idempotent pey webhook (Standard Webhooks) and ledger. Fake data only."""

import base64
import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import webhooks
from app.services import realtime

KEY = b"demo-webhook-key"
SECRET = "whsec_" + base64.b64encode(KEY).decode()


def sign(body: bytes, msg_id: str, ts: int, key: bytes = KEY) -> str:
    mac = hmac.new(key, f"{msg_id}.{ts}.".encode() + body, hashlib.sha256).digest()
    return "v1," + base64.b64encode(mac).decode()


def event(
    tx: str, amount: float = 101.2, typ: str = "codi.pn.payment_received"
) -> bytes:
    payload = {
        "type": typ,
        "transactionId": tx,
        "amount": amount,
        "datePaid": int(time.time()),
    }
    return json.dumps(payload).encode()


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", SECRET)
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.NegocioT(id=2, nombre="Otro", giro="bar"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="COBRANDO"))
        for i, tel in ((1, "+5215500000001"), (2, "+5215500000002")):
            s.add(db.ClienteT(id=i, telefono_e164=tel))
        s.commit()
        for i in (1, 2):
            s.add(db.ParticipanteT(id=i, sesion_id=1, cliente_id=i))
        s.commit()
        for i in (1, 2):
            s.add(
                db.CobroT(
                    id=i,
                    sesion_id=1,
                    participante_id=i,
                    monto=10120,
                    metodo="codi_push",
                    estado="ENVIADO",
                    pey_referencia=f"tx-{i}",
                    idempotency_key=f"k-{i}",
                )
            )
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[webhooks.get_session] = override
    yield engine
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def post(body: bytes, msg_id="msg-1", ts=None, sig=None, negocio=1):
    ts = int(time.time()) if ts is None else ts
    headers = {
        "webhook-id": msg_id,
        "webhook-timestamp": str(ts),
        "webhook-signature": sig if sig is not None else sign(body, msg_id, ts),
    }
    return TestClient(app).post(
        f"/webhooks/pey/{negocio}", content=body, headers=headers
    )


def state(engine):
    with Session(engine) as s:
        return {
            "cobros": {c.id: c.estado for c in s.exec(select(db.CobroT))},
            "sesion": s.get(db.SesionT, 1).estado,
            "eventos": len(s.exec(select(db.EventoPeyT)).all()),
            "movs": len(s.exec(select(db.MovimientoT)).all()),
        }


def test_valid_signed_webhook_marks_cobro_pagado(env):
    sub = realtime.subscribe("sesion:1")
    try:
        r = post(event("tx-1"))
        assert r.status_code == 200
        assert state(env) == {
            "cobros": {1: "PAGADO", 2: "ENVIADO"},
            "sesion": "PARCIAL",
            "eventos": 1,
            "movs": 1,
        }
        with Session(env) as s:
            mov = s.exec(select(db.MovimientoT)).one()
            assert (mov.cobro_id, mov.tipo, mov.monto) == (1, "cobro_pagado", 10120)
            ev = s.exec(select(db.EventoPeyT)).one()
            assert ev.pey_event_id == "msg-1" and ev.firma_valida is True
        published = sub.queue.get_nowait()
        assert published["tipo"] == "cobro.actualizado"
        assert published["estado"] == "PAGADO"
        assert published["detalle"]["cobro_id"] == 1
    finally:
        sub.close()


def test_invalid_signature_returns_401_without_state_change(env):
    before = state(env)
    body = event("tx-1")
    assert (
        post(body, sig=sign(body, "msg-1", int(time.time()), key=b"wrong")).status_code
        == 401
    )
    assert post(body, ts=int(time.time()) - 3600).status_code == 401  # stale delivery
    assert post(body, sig="").status_code == 401
    assert state(env) == before


def test_duplicate_event_is_ignored(env):
    body = event("tx-1")
    assert post(body).status_code == 200
    after_first = state(env)
    assert post(body).status_code == 200
    assert state(env) == after_first


def test_session_becomes_pagada_when_all_cobros_paid(env):
    assert post(event("tx-1"), msg_id="m1").status_code == 200
    assert state(env)["sesion"] == "PARCIAL"
    assert post(event("tx-2"), msg_id="m2").status_code == 200
    assert state(env) == {
        "cobros": {1: "PAGADO", 2: "PAGADO"},
        "sesion": "PAGADA",
        "eventos": 2,
        "movs": 2,
    }


def test_event_for_another_negocio_or_wrong_amount_changes_no_cobro(env):
    assert post(event("tx-1"), msg_id="m1", negocio=2).status_code == 200
    assert post(event("tx-2", amount=1.0), msg_id="m2").status_code == 200
    s = state(env)
    assert s["cobros"] == {1: "ENVIADO", 2: "ENVIADO"} and s["movs"] == 0


def test_non_ascii_signature_is_rejected_not_an_error():
    from app.services.pey import webhook

    now = time.time()
    assert (
        webhook.verify(SECRET, "m", str(int(now)), "v1,ñandú", b"{}", now=now) is False
    )
