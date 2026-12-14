"""APY-023: WhatsApp Cloud API connection (verify handshake, signed inbound, Fake). Fake data only."""

import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import whatsapp
from app.services.whatsapp import get_whatsapp
from app.services.whatsapp.cloud import CloudWhatsApp
from app.services.whatsapp.fake import FakeWhatsApp

VERIFY = "demo-verify-token"
SECRET = "demo-app-secret"
FROM = "5215500000009"  # Meta sends digits without "+"


def sign(body: bytes, secret: str = SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def inbound(text: str, sender: str = FROM) -> bytes:
    return json.dumps(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {
                                        "from": sender,
                                        "type": "text",
                                        "text": {"body": text},
                                    }
                                ]
                            }
                        }
                    ]
                }
            ]
        }
    ).encode()


@pytest.fixture
def engine():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(eng)
    with Session(eng) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.LetreroT(qr_token="tok-mesa4", lugar_id=4, marker_id=4))
        s.commit()
    return eng


@pytest.fixture
def client(engine):
    def _session():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[whatsapp.get_session] = _session
    yield TestClient(app)
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def set_env(monkeypatch, on: bool = True):
    for k, v in (
        ("WHATSAPP_TOKEN", "demo-token"),
        ("WHATSAPP_PHONE_NUMBER_ID", "1000"),
        ("WHATSAPP_VERIFY_TOKEN", VERIFY),
        ("WHATSAPP_APP_SECRET", SECRET),
        ("PUBLIC_BASE_URL", "https://demo.example.com"),  # links sent outside are absolute (APY-046)
    ):
        if on:
            monkeypatch.setenv(k, v)
        else:
            monkeypatch.setenv(k, "")
    get_settings.cache_clear()


def test_get_webhook_verify_returns_challenge_when_token_matches(client, monkeypatch):
    set_env(monkeypatch)
    r = client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": VERIFY,
            "hub.challenge": "1158201444",
        },
    )
    assert r.status_code == 200
    assert r.text == "1158201444"
    assert r.headers["content-type"].startswith("text/plain")


def test_get_webhook_verify_rejects_wrong_token(client, monkeypatch):
    set_env(monkeypatch)
    for token in ("nope", ""):
        r = client.get(
            "/webhooks/whatsapp",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": token,
                "hub.challenge": "1",
            },
        )
        assert r.status_code == 403
    # With no credentials configured an empty token must not match an empty secret.
    set_env(monkeypatch, on=False)
    r = client.get(
        "/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "", "hub.challenge": "1"},
    )
    assert r.status_code == 403


def test_post_inbound_with_valid_x_hub_signature_is_accepted(
    client, engine, monkeypatch
):
    set_env(monkeypatch)
    fake = FakeWhatsApp(app_secret=SECRET, verify_token=VERIFY)
    monkeypatch.setattr(whatsapp, "get_whatsapp", lambda: fake)
    body = inbound("Hola, quiero entrar a mi mesa. Código: tok-mesa4")
    r = client.post(
        "/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": sign(body)}
    )
    assert r.status_code == 200
    with Session(engine) as s:
        cliente = s.exec(select(db.ClienteT)).one()
        assert cliente.telefono_e164 == "+" + FROM
        assert cliente.verificado_en is not None
        sesion = s.exec(select(db.SesionT)).one()
        assert (sesion.lugar_id, sesion.estado) == (4, "ABIERTA")
        part = s.exec(select(db.ParticipanteT)).one()
        assert (part.sesion_id, part.cliente_id) == (sesion.id, cliente.id)
    assert len(fake.sent) == 1
    to, text = fake.sent[0]
    assert to == "+" + FROM and "/l/tok-mesa4" in text
    # A second message from the same sender does not duplicate the participant.
    client.post(
        "/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": sign(body)}
    )
    with Session(engine) as s:
        assert len(s.exec(select(db.ParticipanteT)).all()) == 1
        assert len(s.exec(select(db.SesionT)).all()) == 1


def test_post_inbound_with_invalid_signature_returns_401_without_state_change(
    client, engine, monkeypatch
):
    set_env(monkeypatch)
    fake = FakeWhatsApp(app_secret=SECRET, verify_token=VERIFY)
    monkeypatch.setattr(whatsapp, "get_whatsapp", lambda: fake)
    body = inbound("Código: tok-mesa4")
    bad = [
        {},
        {"X-Hub-Signature-256": sign(body, "other")},
        {"X-Hub-Signature-256": "sha256=zz"},
    ]
    for headers in bad:
        r = client.post("/webhooks/whatsapp", content=body, headers=headers)
        assert r.status_code == 401
    # A Fake without a secret never accepts anything (fail closed).
    monkeypatch.setattr(whatsapp, "get_whatsapp", lambda: FakeWhatsApp())
    r = client.post(
        "/webhooks/whatsapp",
        content=body,
        headers={"X-Hub-Signature-256": sign(body, "")},
    )
    assert r.status_code == 401
    with Session(engine) as s:
        assert s.exec(select(db.ClienteT)).all() == []
        assert s.exec(select(db.SesionT)).all() == []
        assert s.exec(select(db.ParticipanteT)).all() == []
    assert fake.sent == []


def test_fake_adapter_records_and_sends_without_credentials():
    fake = FakeWhatsApp()
    fake.send_message("+5215500000009", "hola")
    assert fake.sent == [("+5215500000009", "hola")]
    assert fake.wa_me_link("Hola mundo") is None  # no public number configured


def test_cloud_adapter_is_not_wired_when_env_vars_are_empty(monkeypatch):
    set_env(monkeypatch, on=False)
    assert isinstance(get_whatsapp(), FakeWhatsApp)
    set_env(monkeypatch, on=True)
    assert isinstance(get_whatsapp(), CloudWhatsApp)
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "")  # one missing var is still not wired
    get_settings.cache_clear()
    assert isinstance(get_whatsapp(), FakeWhatsApp)
    get_settings.cache_clear()
