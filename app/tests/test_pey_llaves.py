"""APY-058: per-business pey key and webhook secret, encrypted at rest. Fake data only."""

import base64
import hashlib
import hmac
import json
import time
from types import SimpleNamespace

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import pey_config, webhooks
from app.services.pey import llaves

BIZ_KEY = "pey_demo_biz_key_1234"
ENV_KEY = "pey_demo_env_key_9999"
BIZ_SECRET_RAW = b"business-one-webhook-key"
BIZ_SECRET = "whsec_" + base64.b64encode(BIZ_SECRET_RAW).decode()
ENV_SECRET_RAW = b"env-wide-webhook-key"
ENV_SECRET = "whsec_" + base64.b64encode(ENV_SECRET_RAW).decode()


def sign(body: bytes, msg_id: str, ts: int, key: bytes) -> str:
    mac = hmac.new(key, f"{msg_id}.{ts}.".encode() + body, hashlib.sha256).digest()
    return "v1," + base64.b64encode(mac).decode()


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("PEY_API_KEY", ENV_KEY)
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", ENV_SECRET)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://apunta.example")
    monkeypatch.setenv("STAFF_AUTH", "false")
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.NegocioT(id=2, nombre="Otro", giro="bar"))
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[pey_config.get_session] = override
    app.dependency_overrides[webhooks.get_session] = override
    app.dependency_overrides[pey_config.current_staff] = lambda: SimpleNamespace(
        personal_id=7, rol="dueño", negocio_id=1
    )
    yield engine
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def put(negocio=1, key=BIZ_KEY, secret=BIZ_SECRET):
    return TestClient(app).put(
        "/negocio/pey",
        json={"negocio_id": negocio, "api_key": key, "webhook_secret": secret},
    )


def bearer(client) -> str:
    return client._http.headers["Authorization"].removeprefix("Bearer ")


def paid(tx: str) -> bytes:
    return json.dumps(
        {
            "type": "codi.pn.payment_received",
            "transactionId": tx,
            "amount": 10.0,
            "datePaid": int(time.time()),
        }
    ).encode()


def post_webhook(body: bytes, raw_key: bytes, msg_id: str, negocio=1):
    ts = int(time.time())
    return TestClient(app).post(
        f"/webhooks/pey/{negocio}",
        content=body,
        headers={
            "webhook-id": msg_id,
            "webhook-timestamp": str(ts),
            "webhook-signature": sign(body, msg_id, ts, raw_key),
        },
    )


def test_key_is_stored_encrypted_and_never_returned(env):
    r = put()
    assert r.status_code == 200
    out = r.text
    assert BIZ_KEY not in out and BIZ_SECRET not in out
    assert r.json()["api_key_ultimos4"] == BIZ_KEY[-4:]
    assert r.json()["webhook_url"] == "https://apunta.example/webhooks/pey/1"
    with Session(env) as s:
        row = s.get(db.NegocioT, 1)
        assert row.pey_key_enc and BIZ_KEY not in row.pey_key_enc
        assert row.webhook_secret_enc and BIZ_SECRET not in row.webhook_secret_enc
        assert llaves.decrypt(row.pey_key_enc) == BIZ_KEY
    assert BIZ_KEY not in TestClient(app).get("/negocio/pey?negocio_id=1").text


def test_config_fails_closed_without_owner_of_that_business(env):
    app.dependency_overrides[pey_config.current_staff] = lambda: None
    assert put().status_code == 403
    assert TestClient(app).get("/negocio/pey?negocio_id=1").status_code == 403
    app.dependency_overrides[pey_config.current_staff] = lambda: SimpleNamespace(
        id=8, rol="mesero", negocio_id=1
    )
    assert put().status_code == 403
    app.dependency_overrides[pey_config.current_staff] = lambda: SimpleNamespace(
        id=7, rol="dueño", negocio_id=1
    )
    assert put(negocio=2).status_code == 403
    assert TestClient(app).get("/negocio/pey?negocio_id=2").status_code == 403


def test_validation_error_does_not_echo_credentials(env):
    r = TestClient(app).put(
        "/negocio/pey", json={"negocio_id": 1, "api_key": "secret-xyz", "webhook_secret": "s"}
    )
    assert r.status_code == 422
    assert "secret-xyz" not in r.text


def test_charge_uses_business_key(env):
    put(negocio=1)
    with Session(env) as s:
        assert bearer(llaves.get_pey(s, 1)) == BIZ_KEY
        # a business without its own key falls back to PEY_API_KEY
        assert bearer(llaves.get_pey(s, 2)) == ENV_KEY


def test_webhook_verifies_with_business_secret(env):
    put(negocio=1)
    assert post_webhook(paid("t1"), BIZ_SECRET_RAW, "m1", negocio=1).status_code == 200
    # the env-wide secret no longer signs for a business that has its own
    assert post_webhook(paid("t2"), ENV_SECRET_RAW, "m2", negocio=1).status_code == 401
    # a business without its own secret still verifies with the env one
    assert post_webhook(paid("t3"), ENV_SECRET_RAW, "m3", negocio=2).status_code == 200


def test_rotation_is_audited(env):
    put(key=BIZ_KEY)
    assert put(key="pey_demo_biz_key_5678").status_code == 200
    with Session(env) as s:
        assert llaves.decrypt(s.get(db.NegocioT, 1).pey_key_enc) == "pey_demo_biz_key_5678"
        rows = s.exec(select(db.AuditoriaT).where(db.AuditoriaT.negocio_id == 1)).all()
    assert [r.accion for r in rows] == ["pey.llaves.guardar", "pey.llaves.rotar"]
    assert all(BIZ_KEY not in json.dumps(r.detalle) for r in rows)
    assert [r.actor for r in rows] == ["7", "7"]  # the authenticated owner's personal_id
