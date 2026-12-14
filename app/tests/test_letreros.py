import re
from datetime import UTC, datetime
from secrets import token_urlsafe
from urllib.parse import parse_qs, quote, urlsplit

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app import db
from app.config import get_settings
from app.main import app
from app.routers.letreros import get_session
from app.services import staff_auth
from app.services.letreros import marker_image, qr_image

PUBLIC_URL = "https://apunta.example"


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    db.init_db(engine)
    with Session(engine) as session:
        session.add(db.NegocioT(id=1, nombre="El Fogón", giro="taquería"))
        session.flush()
        session.add_all(
            db.LugarT(id=i, negocio_id=1, nombre=f"Mesa {i}", plano_x=i, plano_y=i)
            for i in range(1, 5)
        )
        session.flush()
        session.add_all(
            [
                db.LetreroT(qr_token="mesa-uno", lugar_id=1, marker_id=34),
                db.LetreroT(qr_token="mesa-dos", lugar_id=2, marker_id=9),
                db.LetreroT(
                    qr_token="revocado",
                    lugar_id=3,
                    marker_id=41,
                    revocado_en=datetime(2026, 12, 6, tzinfo=UTC),
                ),
            ]
        )
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    monkeypatch.setattr(get_settings(), "session_secret", token_urlsafe(32))
    cookie = staff_auth.sign_session(staff_auth.Principal(1, 1, "encargado"))
    try:
        yield TestClient(app, base_url=PUBLIC_URL, cookies={staff_auth.COOKIE: cookie}), engine
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()


def test_pdf_has_one_sign_per_active_table(client):
    http, _ = client

    response = http.get("/negocio/letreros.pdf")

    assert response.status_code == 200
    assert response.headers.get("content-type") == "application/pdf"
    assert "attachment" in response.headers.get("content-disposition", "")
    assert response.content.startswith(b"%PDF-")
    assert len(re.findall(rb"/Type /Page\b", response.content)) == 2


def test_qr_encodes_whatsapp_or_table_link():
    image = np.asarray(qr_image(PUBLIC_URL, "mesa #1").convert("L"))

    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(image)

    assert decoded == "https://apunta.example/l/mesa%20%231"

    def demo_whatsapp_link(message):
        return f"https://wa.me/15550100000?text={quote(message, safe='')}"

    image = np.asarray(qr_image(PUBLIC_URL, "mesa #1", demo_whatsapp_link).convert("L"))
    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(image)
    target = urlsplit(decoded)
    assert (target.scheme, target.netloc, target.path) == (
        "https",
        "wa.me",
        "/15550100000",
    )
    assert parse_qs(target.query)["text"] == [
        "Hola, quiero entrar a mi mesa. Código: mesa #1"
    ]


def test_marker_matches_lugar_mapping():
    image = np.asarray(marker_image(34))
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_1000)

    corners, ids, _ = cv2.aruco.ArucoDetector(dictionary).detectMarkers(image)

    assert ids is not None
    assert ids.flatten().tolist() == [34]
    points = corners[0][0]
    assert (points[1, 0] - points[0, 0] + 1) / image.shape[1] == pytest.approx(0.75)


def test_revoked_letrero_is_excluded(client):
    http, engine = client
    with Session(engine) as session:
        letrero = session.get(db.LetreroT, "mesa-dos")
        letrero.revocado_en = datetime(2026, 12, 6, tzinfo=UTC)
        session.commit()

    response = http.get("/negocio/letreros.pdf")

    assert response.status_code == 200
    assert len(re.findall(rb"/Type /Page\b", response.content)) == 1
