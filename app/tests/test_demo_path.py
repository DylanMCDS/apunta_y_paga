"""APY-020: the whole demo path on a real DB engine (file SQLite) with the Fake pey. Fake data only."""

import base64
import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import cobros, whatsapp
from app.services.pey.fake import FakePey
from app.services.seed import seed_database
from app.services.whatsapp.fake import FakeWhatsApp

WA_SECRET = "demo-app-secret"
WA_VERIFY = "demo-verify-token"
KEY = b"demo-webhook-key"
WH_SECRET = "whsec_" + base64.b64encode(KEY).decode()
MESA4 = "demo-fogon-mesa-4"
ANA, LUIS = "5215500000001", "5215500000002"  # Meta sends digits without "+"


def inbound(text: str, sender: str) -> bytes:
    msg = {"from": sender, "type": "text", "text": {"body": text}}
    return json.dumps(
        {"entry": [{"changes": [{"value": {"messages": [msg]}}]}]}
    ).encode()


def scan(client: TestClient, sender: str) -> None:
    """The customer scans the QR, WhatsApp sends the prefilled message, Meta posts it signed."""
    body = inbound(f"Hola, quiero entrar a mi mesa. Código: {MESA4}", sender)
    sig = "sha256=" + hmac.new(WA_SECRET.encode(), body, hashlib.sha256).hexdigest()
    r = client.post(
        "/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": sig}
    )
    assert r.status_code == 200


def pey_event(tx: str, amount: float) -> bytes:
    return json.dumps(
        {
            "type": "codi.pn.payment_received",
            "transactionId": tx,
            "amount": amount,
            "datePaid": int(time.time()),
        }
    ).encode()


def webhook(client: TestClient, body: bytes, msg_id: str):
    ts = int(time.time())
    mac = hmac.new(KEY, f"{msg_id}.{ts}.".encode() + body, hashlib.sha256).digest()
    headers = {
        "webhook-id": msg_id,
        "webhook-timestamp": str(ts),
        "webhook-signature": "v1," + base64.b64encode(mac).decode(),
    }
    return client.post("/webhooks/pey/1", content=body, headers=headers)


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'demo.db'}")
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", WH_SECRET)
    get_settings.cache_clear()
    engine = db.get_engine()
    db.init_db(engine)
    seed_database(engine)  # El Fogón: 6 mesas, the menu, no open session
    fake_pey = FakePey()
    fake_wa = FakeWhatsApp(app_secret=WA_SECRET, verify_token=WA_VERIFY)
    app.dependency_overrides[cobros.get_pey] = lambda: fake_pey
    monkeypatch.setattr(whatsapp, "get_whatsapp", lambda: fake_wa)
    client = TestClient(app)
    yield client, engine, fake_pey
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def order_184(client: TestClient, engine, sesion_id: int) -> None:
    with Session(engine) as s:
        ids = {p.nombre: p.id for p in s.exec(select(db.ProductoT))}
    lineas = [
        {"producto_id": ids["Taco al pastor"], "cantidad": 4},
        {"producto_id": ids["Taco de suadero"], "cantidad": 2},
        {"producto_id": ids["Horchata grande"], "cantidad": 1},
        {"producto_id": ids["Jarrito"], "cantidad": 1},
    ]
    r = client.post(f"/api/sesiones/{sesion_id}/cargos", json={"lineas": lineas})
    assert r.status_code == 201 and r.json() == {"total_cents": 18400}


def walk_to_cuenta_pedida(client: TestClient, engine) -> int:
    scan(client, ANA)
    scan(client, LUIS)
    with Session(engine) as s:
        sesion = s.exec(select(db.SesionT)).one()  # both joined the same open table
        assert sesion.estado == "ABIERTA"
        assert len(s.exec(select(db.ParticipanteT)).all()) == 2
        sid = sesion.id
    order_184(client, engine, sid)
    r = client.post(f"/api/sesiones/{sid}/pedir-cuenta", json={"propina_pct": 10})
    assert r.status_code == 200
    assert r.json()["total"] == 18400 and r.json()["propina"] == 1840
    return sid


def test_demo_path_from_scan_to_pagado(demo):
    client, engine, fake_pey = demo
    sid = walk_to_cuenta_pedida(client, engine)

    r = client.post(f"/sesiones/{sid}/cobrar")
    assert r.status_code == 200
    with Session(engine) as s:
        cobros_ = s.exec(select(db.CobroT).order_by(db.CobroT.id)).all()
        assert s.get(db.SesionT, sid).estado == "COBRANDO"
    # $184 + 10% tip = $202.40 split in two = $101.20 each
    assert [c.monto for c in cobros_] == [10120, 10120]
    assert all(c.estado == "ENVIADO" for c in cobros_)
    assert len(fake_pey.charges) == 2

    refs = [c.pey_referencia for c in cobros_]
    assert webhook(client, pey_event(refs[0], 101.2), "m1").status_code == 200
    with Session(engine) as s:
        assert s.get(db.SesionT, sid).estado == "PARCIAL"
    assert webhook(client, pey_event(refs[1], 101.2), "m2").status_code == 200
    with Session(engine) as s:
        assert {c.estado for c in s.exec(select(db.CobroT))} == {"PAGADO"}
        assert s.get(db.SesionT, sid).estado == "PAGADA"
        assert sum(m.monto for m in s.exec(select(db.MovimientoT))) == 20240


def test_duplicate_webhook_does_not_double_pay(demo):
    client, engine, _ = demo
    sid = walk_to_cuenta_pedida(client, engine)
    assert client.post(f"/sesiones/{sid}/cobrar").status_code == 200
    with Session(engine) as s:
        ref = s.exec(select(db.CobroT).order_by(db.CobroT.id)).first().pey_referencia

    body = pey_event(ref, 101.2)
    assert webhook(client, body, "dup-1").status_code == 200
    assert webhook(client, body, "dup-1").status_code == 200  # same delivery, retried
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT)).all()
        assert [(m.tipo, m.monto) for m in movs] == [("cobro_pagado", 10120)]
        assert len(s.exec(select(db.EventoPeyT)).all()) == 1
        assert s.get(db.SesionT, sid).estado == "PARCIAL"  # the other one still owes


def test_unverified_number_cannot_be_charged(demo):
    client, engine, fake_pey = demo
    sid = walk_to_cuenta_pedida(client, engine)
    with Session(engine) as s:
        luis = s.exec(
            select(db.ClienteT).where(db.ClienteT.telefono_e164 == "+" + LUIS)
        ).one()
        luis.verificado_en = None  # a number that never proved it owns the phone
        s.add(luis)
        s.commit()
        luis_part = s.exec(
            select(db.ParticipanteT).where(db.ParticipanteT.cliente_id == luis.id)
        ).one()

    r = client.post(f"/sesiones/{sid}/cobrar", json={"participante_ids": [luis_part.id]})
    assert r.status_code == 422
    with Session(engine) as s:
        assert s.exec(select(db.CobroT)).all() == []
        assert s.get(db.SesionT, sid).estado == "CUENTA_PEDIDA"
    assert fake_pey.charges == {}
