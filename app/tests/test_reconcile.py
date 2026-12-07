"""APY-017: reconciliation of ENVIADO cobros against pey. Fake data only (demo_data)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import reconcile
from app.schemas import CobroEstado
from app.services.pey.fake import FakePey
from app.services.pey.port import ChargeRequest


@pytest.fixture
def env():
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    fake = FakePey()
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="COBRANDO"))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001"))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.commit()
        old = datetime.now(UTC) - timedelta(minutes=10)
        for i in (1, 2, 3):
            ch = fake.create_charge(
                ChargeRequest(
                    idempotency_key=f"k-{i}", amount_cents=10120, metodo="codi_push"
                )
            )
            s.add(
                db.CobroT(
                    id=i,
                    sesion_id=1,
                    participante_id=1,
                    monto=10120,
                    metodo="codi_push",
                    estado="ENVIADO",
                    pey_referencia=ch.reference,
                    idempotency_key=f"k-{i}",
                    enviado_en=old if i < 3 else datetime.now(UTC),
                )
            )
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[reconcile.get_session] = override
    app.dependency_overrides[reconcile.get_pey] = lambda: fake
    yield engine, fake
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def run():
    return TestClient(app).post("/internal/reconciliar")


def estado(engine, cid):
    with Session(engine) as s:
        return s.get(db.CobroT, cid).estado


def test_reconciles_enviado_cobro_paid_at_pey_without_webhook(env):
    engine, fake = env
    fake.charges["k-1"].estado = CobroEstado.PAGADO
    assert run().status_code == 200
    assert estado(engine, 1) == "PAGADO"
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.cobro_id == 1)).all()
        assert [m.tipo for m in movs] == ["cobro_pagado"]
        assert s.get(db.SesionT, 1).estado == "PARCIAL"
    run()  # idempotent: no second movimiento
    with Session(engine) as s:
        assert len(s.exec(select(db.MovimientoT)).all()) == 1


def test_leaves_pending_cobro_unchanged(env):
    engine, fake = env
    fake.charges[
        "k-3"
    ].estado = CobroEstado.PAGADO  # paid but younger than the threshold
    assert run().status_code == 200
    assert estado(engine, 2) == "ENVIADO"  # still pending at pey
    assert estado(engine, 3) == "ENVIADO"  # too recent to ask


def test_expired_cobro_moves_to_expirado(env):
    engine, fake = env
    fake.charges["k-2"].estado = CobroEstado.EXPIRADO
    assert run().status_code == 200
    assert estado(engine, 2) == "EXPIRADO"
    with Session(engine) as s:
        assert s.get(db.SesionT, 1).estado == "COBRANDO"
