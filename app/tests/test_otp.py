import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app import db
from app.config import get_settings
from app.main import app
from app.routers import otp as otp_router
from app.routers.mesa import get_session
from app.services import otp
from app.services.otp import FakeCaptcha, FakeSms
from app.services.whatsapp.fake import FakeWhatsApp

PHONE = "5512345678"
OTHER = "5598765432"
E164 = "+525512345678"


@pytest.fixture
def env(monkeypatch):
    """Provider configured (a Fake SMS), clean state, Fakes injected."""
    monkeypatch.setenv("SMS_PROVIDER", "fake")
    monkeypatch.setenv("SMS_API_KEY", "k")
    monkeypatch.setenv("CAPTCHA_SECRET", "s")
    get_settings.cache_clear()
    otp.reset()
    sms, captcha = FakeSms(), FakeCaptcha()
    app.dependency_overrides[otp_router.get_sms] = lambda: sms
    app.dependency_overrides[otp_router.get_whatsapp_sender] = lambda: FakeWhatsApp()
    app.dependency_overrides[otp_router.get_captcha] = lambda: captcha
    yield sms
    app.dependency_overrides.pop(otp_router.get_sms, None)
    app.dependency_overrides.pop(otp_router.get_whatsapp_sender, None)
    app.dependency_overrides.pop(otp_router.get_captcha, None)
    otp.reset()
    get_settings.cache_clear()


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    db.init_db(engine)
    with Session(engine) as session:
        session.add(db.NegocioT(id=1, nombre="El Fogón", giro="taquería", config_json={}))
        session.flush()
        session.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        session.flush()
        session.add(db.LetreroT(qr_token="mesa-cuatro", lugar_id=4, marker_id=4))
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        yield TestClient(app)
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()


def send(http, phone=PHONE, **extra):
    return http.post("/api/auth/otp/enviar", json={"telefono": phone, **extra})


def verify(http, code, phone=PHONE, headers=None):
    return http.post(
        "/api/auth/otp/verificar",
        json={"qr_token": "mesa-cuatro", "telefono": phone, "codigo": code, "consentimiento": True},
        headers=headers or {},
    )


def test_code_is_sent_once_and_stored_hashed(client, env):
    response = send(client)

    assert response.status_code == 200
    assert len(env.sent) == 1
    to, text = env.sent[0]
    code = re.search(r"\b\d{6}\b", text).group()
    assert len(code) == 6 and to == E164
    (stored,) = otp._codes.values()
    assert stored[0] != code and len(stored[0]) == 64  # only a SHA-256 hash is kept
    assert "codigo" not in response.json()
    assert verify(client, code).status_code == 200
    # the code is single use
    assert verify(client, code).status_code == 400


def test_wrong_code_three_times_requires_captcha(client, env):
    send(client)
    code = re.search(r"\b\d{6}\b", env.sent[0][1]).group()

    for _ in range(3):
        assert verify(client, "000000").status_code == 400
    blocked = verify(client, code)  # even the right code needs the CAPTCHA now
    assert blocked.status_code == 403
    assert "captcha" in blocked.json()["detail"].lower()
    assert verify(client, code, headers={"X-Captcha-Token": "mala"}).status_code == 403
    assert verify(client, code, headers={"X-Captcha-Token": "captcha-ok"}).status_code == 200


def test_send_rate_limited_per_number(client, env):
    for _ in range(otp.MAX_SENDS_PER_NUMBER):
        assert send(client).status_code == 200

    assert send(client).status_code == 429
    assert send(client, phone=OTHER).status_code == 200  # another number is untouched
    assert len(env.sent) == otp.MAX_SENDS_PER_NUMBER + 1


def test_simulated_code_only_without_provider(client, monkeypatch):
    monkeypatch.delenv("SMS_PROVIDER", raising=False)
    monkeypatch.delenv("SMS_API_KEY", raising=False)
    monkeypatch.delenv("WHATSAPP_OTP_TEMPLATE", raising=False)
    get_settings.cache_clear()
    otp.reset()
    try:
        ok = verify(client, otp.OTP_DEMO_CODE)
        assert ok.status_code == 200 and ok.json()["demo_data"] is True

        monkeypatch.setenv("SMS_PROVIDER", "fake")
        monkeypatch.setenv("SMS_API_KEY", "k")
        get_settings.cache_clear()
        refused = verify(client, otp.OTP_DEMO_CODE, phone=OTHER)
        assert refused.status_code == 400  # a real provider: the demo code is dead
    finally:
        get_settings.cache_clear()
