"""APY-128: negocio map and reconciliation are scoped to the signed-in staff business. Fake data only."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app import db
from app.config import get_settings
from app.main import app
from app.routers import mesa, reconcile, webhooks
from app.schemas import CobroEstado
from app.services import staff_auth
from app.services.pey.fake import FakePey
from app.services.pey.port import ChargeRequest

PIN = "4821"
DUENO_A = "5500000001"
DUENO_B = "5500000002"


def build(monkeypatch, staff_auth_flag: str | None):
    monkeypatch.setenv("SESSION_SECRET", "test-secret-not-real")
    if staff_auth_flag is None:
        monkeypatch.delenv("STAFF_AUTH", raising=False)
    else:
        monkeypatch.setenv("STAFF_AUTH", staff_auth_flag)
    get_settings.cache_clear()
    staff_auth.reset_rate_limits()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    db.init_db(engine)
    fake = FakePey()
    old = datetime.now(UTC) - timedelta(minutes=10)
    with Session(engine) as s:
        for nid, nombre, tel, lugar, sesion, cobro in (
            (1, "Negocio A", DUENO_A, 10, 100, 1),
            (2, "Negocio B", DUENO_B, 20, 200, 2),
        ):
            s.add(db.NegocioT(id=nid, nombre=nombre, giro="taquería"))
            s.flush()
            s.add(
                db.PersonalT(
                    negocio_id=nid,
                    nombre=f"Dueño {nid}",
                    telefono=tel,
                    rol="dueño",
                    pin_hash=staff_auth.hash_pin(PIN),
                )
            )
            s.add(
                db.LugarT(
                    id=lugar, negocio_id=nid, nombre=f"Mesa {nid}", plano_x=1, plano_y=1
                )
            )
            s.add(db.SesionT(id=sesion, lugar_id=lugar, estado="COBRANDO"))
            s.add(db.ClienteT(id=nid, telefono_e164=f"+521550000000{nid}"))
            s.commit()
            s.add(db.ParticipanteT(id=nid, sesion_id=sesion, cliente_id=nid))
            s.commit()
            ch = fake.create_charge(
                ChargeRequest(
                    idempotency_key=f"k-{cobro}", amount_cents=10120, metodo="codi_push"
                )
            )
            fake.charges[f"k-{cobro}"].estado = CobroEstado.PAGADO
            s.add(
                db.CobroT(
                    id=cobro,
                    sesion_id=sesion,
                    participante_id=nid,
                    monto=10120,
                    metodo="codi_push",
                    estado="ENVIADO",
                    pey_referencia=ch.reference,
                    idempotency_key=f"k-{cobro}",
                    enviado_en=old,
                )
            )
            s.commit()

    def override():
        with Session(engine) as s:
            yield s

    for module in (mesa, webhooks, reconcile):
        app.dependency_overrides[module.get_session] = override
    app.dependency_overrides[reconcile.get_pey] = lambda: fake
    return engine


@pytest.fixture
def env(monkeypatch):
    engine = build(monkeypatch, "1")
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


@pytest.fixture
def env_off(monkeypatch):
    engine = build(monkeypatch, None)
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def login(telefono):
    http = TestClient(app)
    response = http.post(
        "/auth/personal/login", json={"telefono": telefono, "pin": PIN}
    )
    assert response.status_code == 200
    return http


def estado(engine, cobro_id):
    with Session(engine) as s:
        return s.get(db.CobroT, cobro_id).estado


def test_negocio_uses_staff_business_not_first(env):
    mapa = login(DUENO_B).get("/negocio/mapa")

    assert mapa.status_code == 200
    assert mapa.json()["negocio_id"] == 2
    assert [m["nombre"] for m in mapa.json()["mesas"]] == ["Mesa 2"]


def test_staff_of_a_cannot_read_b(env):
    http = login(DUENO_A)

    mapa = http.get("/api/negocio/mapa").json()

    assert mapa["negocio_id"] == 1
    assert all(m["lugar_id"] != 20 for m in mapa["mesas"])


def test_reconcile_scoped_to_staff_business(env):
    response = login(DUENO_A).post("/internal/reconciliar")

    assert response.status_code == 200
    assert response.json()["pagados"] == 1
    assert estado(env, 1) == "PAGADO"
    assert estado(env, 2) == "ENVIADO"  # business B was not touched by A's staff


def test_reconcile_ignores_orphan_cobro_of_other_scope(env):
    with Session(env) as s:
        s.add(
            db.CobroT(
                id=3,
                sesion_id=999,  # no such sesion: must never be dereferenced
                participante_id=1,
                monto=100,
                metodo="codi_push",
                estado="ENVIADO",
                pey_referencia="orphan-ref",
                idempotency_key="k-3",
                enviado_en=datetime.now(UTC),
            )
        )
        s.commit()

    response = login(DUENO_A).post("/internal/reconciliar")

    assert response.status_code == 200
    assert response.json()["pagados"] == 1
    assert estado(env, 1) == "PAGADO"
    assert estado(env, 3) == "ENVIADO"


def test_guard_off_when_flag_unset_unchanged(env_off):
    http = TestClient(app)

    mapa = http.get("/negocio/mapa")
    result = http.post("/internal/reconciliar")

    assert mapa.status_code == 200
    assert mapa.json()["negocio_id"] == 1  # first business, as before
    assert result.json()["pagados"] == 2
    assert estado(env_off, 1) == "PAGADO"
    assert estado(env_off, 2) == "PAGADO"
