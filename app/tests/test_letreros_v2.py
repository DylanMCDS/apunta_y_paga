import re
import zlib
from base64 import a85decode, urlsafe_b64decode
from secrets import token_urlsafe

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app import db
from app.config import get_settings
from app.main import app
from app.routers.letreros import get_session, get_sign_business_id
from app.services import staff_auth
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
    assert http.post(f"/negocio/letreros/{old_token}/revocar").status_code == 401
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


@pytest.fixture
def print_client(sign_client, monkeypatch):
    http, engine = sign_client
    monkeypatch.setattr(get_settings(), "session_secret", token_urlsafe(32))
    cookie = staff_auth.sign_session(staff_auth.Principal(1, 1, "encargado"))
    http.cookies.set(staff_auth.COOKIE, cookie)
    return http, engine


def test_tent_card_has_two_faces(print_client):
    http, _ = print_client
    response = http.get("/negocio/letreros.pdf")

    assert response.status_code == 200
    assert len(re.findall(rb"/Type /Page\b", response.content)) == 1
    page = page_commands(response.content)
    assert page.count(b"(Mesa 7) Tj") == 2
    assert page.count(b"(Cafeteria Norte) Tj") == 2
    assert page.count(b"Escanea para ver tu cuenta en vivo y pagar desde tu banco. Sin apps.") == 2
    assert len(re.findall(rb"/FormXob\.\w+ Do", page)) == 4


def test_wifi_qr_printed_only_when_configured(print_client):
    http, engine = print_client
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


def test_revoke_requires_the_staff_role_and_business(sign_client, monkeypatch):
    http, engine = sign_client
    monkeypatch.setattr(get_settings(), "session_secret", token_urlsafe(32))
    pin = "1234"
    with Session(engine) as session:
        session.add(db.NegocioT(id=2, nombre="Otra cafetería", giro="cafetería"))
        session.flush()
        for negocio_id, phone, role in [
            (1, "1", "operador"),
            (2, "2", "dueño"),
            (1, "3", "encargado"),
        ]:
            session.add(
                db.PersonalT(
                    negocio_id=negocio_id,
                    nombre=role,
                    telefono=phone,
                    rol=role,
                    pin_hash=staff_auth.hash_pin(pin),
                )
            )
        session.commit()

    route = "/negocio/letreros/mesa-original/revocar"
    assert http.post(route).status_code == 401
    for phone, expected in [("1", 403), ("2", 404), ("3", 200)]:
        login = http.post("/auth/personal/login", json={"telefono": phone, "pin": pin})
        assert login.status_code == 200
        assert http.post(route).status_code == expected


def test_pdf_requires_staff_and_uses_their_business(sign_client, monkeypatch):
    http, engine = sign_client
    monkeypatch.setattr(get_settings(), "session_secret", token_urlsafe(32))
    with Session(engine) as session:
        session.add(db.NegocioT(id=2, nombre="Cafeteria Sur", giro="cafetería"))
        session.flush()
        session.add(db.LugarT(id=2, negocio_id=2, nombre="Mesa 7", plano_x=0, plano_y=0))
        session.flush()
        session.add(db.LetreroT(qr_token="mesa-sur", lugar_id=2, marker_id=35))
        session.commit()

    route = "/negocio/letreros.pdf"
    assert http.get(route).status_code == 401
    cookie = staff_auth.sign_session(staff_auth.Principal(1, 2, "dueño"))
    http.cookies.set(staff_auth.COOKIE, cookie)
    response = http.get(route)
    assert response.status_code == 200
    page = page_commands(response.content)
    assert page.count(b"(Cafeteria Sur) Tj") == 2
    assert b"(Cafeteria Norte) Tj" not in page
