"""APY-097: workshop quote (cotización) with deposit + final charge and evidence photos.
Fake data only (demo_data)."""

import base64
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers import cobros, webhooks
from app.services import mesa, staff_auth, taller
from app.services.pey.fake import FakePey
from app.services.staff_auth import Principal

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 32).decode()
ITEMS = [
    {"concepto": "Cambio de balatas", "monto": 120000, "urgente": True},
    {"concepto": "Afinación", "monto": 80000, "urgente": False},
]


def seed(engine):
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="Taller El Rayo", giro="taller"))
        s.add(db.NegocioT(id=2, nombre="Otro taller", giro="taller"))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Bahía 1", plano_x=0, plano_y=0, tipo="bahia"))
        s.add(db.SesionT(id=1, lugar_id=1, estado="ABIERTA", abierta_en=datetime.now(UTC)))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001", verificado_en=datetime.now(UTC)))
        s.add(db.ClienteT(id=2, telefono_e164="+5215500000002", verificado_en=datetime.now(UTC)))
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.commit()


@pytest.fixture
def env(monkeypatch):
    pinned = staff_auth.get_settings().model_copy(update={"session_secret": token_urlsafe(32)})
    monkeypatch.setattr(staff_auth, "get_settings", lambda: pinned)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    db.init_db(engine)
    seed(engine)

    def override():
        with Session(engine) as s:
            yield s

    fake = FakePey()
    app.dependency_overrides[webhooks.get_session] = override
    app.dependency_overrides[cobros.get_pey] = lambda: fake
    yield engine, fake
    app.dependency_overrides.clear()
    engine.dispose()


def staff(negocio_id=1):
    return TestClient(app, cookies={staff_auth.COOKIE: staff_auth.sign_session(Principal(1, negocio_id, "dueño"))})


def customer(cliente_id=1):
    c = TestClient(app)
    c.cookies.set(mesa.COOKIE, mesa.sign_cookie(cliente_id))
    return c


def quote(client=None, pct=30, items=ITEMS):
    return (client or staff()).post("/api/taller/1/cotizacion", json={"items": items, "anticipo_pct": pct})


def test_customer_approves_quote(env):
    _, fake = env
    assert quote().status_code == 201
    shown = customer().get("/api/taller/1/cotizacion").json()
    assert shown["total"] == 200000 and shown["anticipo"] == 60000
    assert shown["estado"] == "PENDIENTE"
    assert [i["concepto"] for i in shown["urgentes"]] == ["Cambio de balatas"]
    r = customer().post("/api/taller/1/aprobar")
    assert r.status_code == 200 and r.json()["estado"] == "APROBADA"
    assert r.json()["cobro"]["monto"] == 60000
    assert [c.amount_cents for c in fake.charges.values()] == [60000]
    again = customer().post("/api/taller/1/aprobar")  # idempotent: no second deposit
    assert again.status_code == 200 and len(fake.charges) == 1


def test_only_a_participant_of_the_session_can_approve(env):
    _, fake = env
    quote()
    assert customer(2).post("/api/taller/1/aprobar").status_code == 403
    assert TestClient(app).post("/api/taller/1/aprobar").status_code == 401
    assert fake.charges == {}


def test_deposit_then_final_sum_to_total(env):
    engine, fake = env
    quote(pct=30)
    assert staff().post("/api/taller/1/final").status_code == 409  # not approved yet
    customer().post("/api/taller/1/aprobar")
    r = staff().post("/api/taller/1/final")
    assert r.status_code == 200 and r.json()["cobro"]["monto"] == 140000
    assert sorted(c.amount_cents for c in fake.charges.values()) == [60000, 140000]
    assert sum(c.amount_cents for c in fake.charges.values()) == 200000
    with Session(engine) as s:
        assert sorted(c.monto for c in s.exec(select(db.CobroT))) == [60000, 140000]
    assert staff().post("/api/taller/1/final").status_code == 409  # never charged twice
    assert len(fake.charges) == 2


def test_evidence_photo_attached_to_session(env):
    r = staff().post("/api/taller/1/evidencia", json={"contenido_b64": PNG, "tipo": "image/png", "nota": "Disco"})
    assert r.status_code == 201
    listed = staff().get("/api/taller/1/evidencia").json()
    assert [(e["nota"], e["tipo"]) for e in listed["fotos"]] == [("Disco", "image/png")]
    raw = staff().get(f"/api/taller/evidencia/{r.json()['id']}")
    assert raw.status_code == 200 and raw.headers["content-type"] == "image/png"
    assert raw.content.startswith(b"\x89PNG")


def test_evidence_must_be_a_real_small_image(env):
    bad = base64.b64encode(b"<script>alert(1)</script>").decode()
    assert staff().post("/api/taller/1/evidencia", json={"contenido_b64": bad, "tipo": "image/png"}).status_code == 422
    big = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * (taller.MAX_FOTO_BYTES + 1)).decode()
    assert staff().post("/api/taller/1/evidencia", json={"contenido_b64": big, "tipo": "image/png"}).status_code == 413


def test_retention_deletes_old_evidence(env):
    engine, _ = env
    staff().post("/api/taller/1/evidencia", json={"contenido_b64": PNG, "tipo": "image/png"})
    with Session(engine) as s:
        foto = s.exec(select(taller.EvidenciaT)).one()
        foto.creada_en = datetime.now(UTC) - timedelta(days=taller.RETENCION_DIAS + 1)
        s.add(foto)
        s.commit()
        assert taller.purgar_evidencia(s) == 1
        assert s.exec(select(taller.EvidenciaT)).all() == []


def test_staff_of_another_business_cannot_touch_the_session(env):
    assert quote(staff(2)).status_code == 404
    quote()
    assert staff(2).post("/api/taller/1/final").status_code == 404
    assert staff(2).post("/api/taller/1/evidencia", json={"contenido_b64": PNG, "tipo": "image/png"}).status_code == 404


def test_quote_validation(env):
    assert quote(pct=0).status_code == 422
    assert quote(pct=101).status_code == 422
    assert quote(items=[]).status_code == 422
    assert quote(items=[{"concepto": "x", "monto": 0, "urgente": False}]).status_code == 422
