import re
import zlib
from base64 import a85decode, urlsafe_b64decode

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app import db
from app.main import app
from app.routers.letreros import get_session, get_sign_business_id
from app.services.letreros import wifi_qr_image


@pytest.fixture
def sign_client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    db.init_db(engine)
    with Session(engine) as session:
        session.add(db.NegocioT(id=1, nombre="Cafeteria Norte", giro="cafetería"))
        session.flush()
        session.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa 7", plano_x=0, plano_y=0))
        session.flush()
        session.add(db.LetreroT(qr_token="mesa-original", lugar_id=1, marker_id=34))
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        yield TestClient(app), engine
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()


def page_commands(pdf: bytes) -> bytes:
    for stream in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.DOTALL):
        commands = zlib.decompress(a85decode(stream.strip(), adobe=True))
        if b"(Mesa 7) Tj" in commands:
            return commands
    raise AssertionError("Missing printable table face")


def test_revoke_issues_new_token_and_kills_old(sign_client):
    http, engine = sign_client
    old_token = "mesa-original"
    assert http.get(f"/l/{old_token}").status_code == 200
    assert http.post(f"/negocio/letreros/{old_token}/revocar").status_code == 503
    app.dependency_overrides[get_sign_business_id] = lambda: 2
    try:
        assert http.post(f"/negocio/letreros/{old_token}/revocar").status_code == 404
    finally:
        del app.dependency_overrides[get_sign_business_id]

    app.dependency_overrides[get_sign_business_id] = lambda: 1
    try:
        response = http.post(f"/negocio/letreros/{old_token}/revocar")
        assert http.post(f"/negocio/letreros/{old_token}/revocar").status_code == 404
    finally:
        del app.dependency_overrides[get_sign_business_id]

    assert response.status_code == 200
    new_token = response.json()["qr_token"]
    assert new_token != old_token
    assert len(urlsafe_b64decode(new_token + "=" * (-len(new_token) % 4))) >= 16
    assert http.get(f"/l/{old_token}").status_code == 404
    assert http.get(f"/l/{new_token}").json()["lugar"] == "Mesa 7"
    with Session(engine) as session:
        original = session.get(db.LetreroT, old_token)
        replacement = session.get(db.LetreroT, new_token)
        assert original.revocado_en is not None
        assert replacement.revocado_en is None
        assert (replacement.lugar_id, replacement.marker_id) == (1, 34)


def test_tent_card_has_two_faces(sign_client):
    http, _ = sign_client
    response = http.get("/negocio/letreros.pdf")

    assert response.status_code == 200
    assert len(re.findall(rb"/Type /Page\b", response.content)) == 1
    page = page_commands(response.content)
    assert page.count(b"(Mesa 7) Tj") == 2
    assert page.count(b"(Cafeteria Norte) Tj") == 2
    assert page.count(b"Escanea para ver tu cuenta en vivo y pagar desde tu banco. Sin apps.") == 2
    assert len(re.findall(rb"/FormXob\.\w+ Do", page)) == 4


def test_wifi_qr_printed_only_when_configured(sign_client):
    http, engine = sign_client
    without_wifi = page_commands(http.get("/negocio/letreros.pdf").content)
    wifi_config = {"wifi": {"ssid": "Red; de prueba", "password": "clave,ficticia"}}

    with Session(engine) as session:
        business = session.get(db.NegocioT, 1)
        business.config_json = wifi_config
        session.commit()

    with_wifi = page_commands(http.get("/negocio/letreros.pdf").content)
    assert len(re.findall(rb"/FormXob\.\w+ Do", with_wifi)) == (
        len(re.findall(rb"/FormXob\.\w+ Do", without_wifi)) + 2
    )
    qr_image = wifi_qr_image(wifi_config)
    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(np.asarray(qr_image.convert("L")))
    assert decoded == r"WIFI:T:WPA;S:Red\; de prueba;P:clave\,ficticia;;"
    assert wifi_qr_image({"wifi": {"ssid": "Red de prueba"}}) is None
