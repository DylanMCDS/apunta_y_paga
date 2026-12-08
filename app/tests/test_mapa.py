"""APY-011: owner live map. GET /negocio/mapa and the /ws/negocio relay. Fake data only."""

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
from app.services.seed import seed_database

KEY = b"demo-webhook-key"
SECRET = "whsec_" + base64.b64encode(KEY).decode()


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", SECRET)
    get_settings.cache_clear()
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    seed_database(eng)

    def override():
        with Session(eng) as s:
            yield s

    app.dependency_overrides[webhooks.get_session] = override
    yield eng
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def open_table(engine, lugar_id=4, estado="ABIERTA", people=2):
    """Mesa `lugar_id` with an open session and `people` participants, each with an ENVIADO cobro."""
    with Session(engine) as s:
        sesion = db.SesionT(lugar_id=lugar_id, estado=estado)
        s.add(sesion)
        s.commit()
        s.refresh(sesion)
        producto = s.exec(select(db.ProductoT)).first()
        s.add(db.CargoT(sesion_id=sesion.id, producto_id=producto.id, cantidad=2, precio_unitario_congelado=5060))
        for i in range(people):
            cliente = db.ClienteT(telefono_e164=f"+52155000000{i:02d}", nombre_opcional=f"Cliente {i + 1}")
            s.add(cliente)
            s.commit()
            s.refresh(cliente)
            participante = db.ParticipanteT(sesion_id=sesion.id, cliente_id=cliente.id)
            s.add(participante)
            s.commit()
            s.refresh(participante)
            s.add(
                db.CobroT(
                    sesion_id=sesion.id,
                    participante_id=participante.id,
                    monto=5060,
                    metodo="codi_push",
                    estado="ENVIADO",
                    pey_referencia=f"tx-{i + 1}",
                    idempotency_key=f"k-{i + 1}",
                )
            )
        s.commit()
        return sesion.id


def mesa(client, lugar_id=4):
    body = client.get("/negocio/mapa").json()
    return next(m for m in body["mesas"] if m["lugar_id"] == lugar_id)


def pey_event(tx: str, amount: float = 50.6) -> bytes:
    return json.dumps(
        {"type": "codi.pn.payment_received", "transactionId": tx, "amount": amount, "datePaid": int(time.time())}
    ).encode()


def post_payment(client, tx: str):
    body, msg_id, ts = pey_event(tx), f"msg-{tx}", int(time.time())
    mac = hmac.new(KEY, f"{msg_id}.{ts}.".encode() + body, hashlib.sha256).digest()
    headers = {
        "webhook-id": msg_id,
        "webhook-timestamp": str(ts),
        "webhook-signature": "v1," + base64.b64encode(mac).decode(),
    }
    return client.post("/webhooks/pey/1", content=body, headers=headers)


def test_mapa_lists_6_tables_with_marker_ids(engine):
    body = TestClient(app).get("/negocio/mapa").json()
    mesas = body["mesas"]
    assert [m["nombre"] for m in mesas] == [f"Mesa {n}" for n in range(1, 7)]
    assert [m["marker_id"] for m in mesas] == [1, 2, 3, 4, 5, 6]
    assert {"lugar_id", "plano_x", "plano_y", "estado", "sesion_id", "participantes"} <= set(mesas[0])
    assert all(m["estado"] == "libre" and m["sesion_id"] is None and m["participantes"] == [] for m in mesas)


def test_table_state_follows_session_events(engine):
    client = TestClient(app)
    sesion_id = open_table(engine, lugar_id=4)
    m = mesa(client)
    assert (m["estado"], m["sesion_id"], m["total_cents"]) == ("comiendo", sesion_id, 10120)
    assert [(p["nombre"], p["pagado"]) for p in m["participantes"]] == [("Cliente 1", False), ("Cliente 2", False)]

    with Session(engine) as s:
        s.get(db.SesionT, sesion_id).estado = "CUENTA_PEDIDA"
        s.commit()
    assert mesa(client)["estado"] == "cuenta"

    with Session(engine) as s:
        s.get(db.SesionT, sesion_id).estado = "COBRANDO"
        s.commit()
    assert post_payment(client, "tx-1").status_code == 200
    m = mesa(client)
    assert (m["estado"], [p["pagado"] for p in m["participantes"]]) == ("cobrando", [True, False])

    assert post_payment(client, "tx-2").status_code == 200
    m = mesa(client)
    assert (m["estado"], [p["pagado"] for p in m["participantes"]]) == ("pagado", [True, True])
    assert mesa(client, 1)["estado"] == "libre"


def test_ws_negocio_relays_cobro_pagado(engine):
    open_table(engine, lugar_id=4, estado="COBRANDO")
    with TestClient(app) as client, client.websocket_connect("/ws/negocio") as ws:
        assert post_payment(client, "tx-1").status_code == 200
        tipos = {ws.receive_json()["tipo"], ws.receive_json()["tipo"]}
    assert tipos == {"cobro.actualizado", "mesa.actualizada"}


def test_ws_close_without_events_releases_subscription(engine):
    from app.services import realtime

    with TestClient(app) as client:
        with client.websocket_connect("/ws/sesion/4"):
            time.sleep(0.4)
            assert "sesion:4" in realtime._subs
        deadline = time.monotonic() + 3
        while "sesion:4" in realtime._subs and time.monotonic() < deadline:
            time.sleep(0.05)
        assert "sesion:4" not in realtime._subs
