"""APY-042: nightly sweep and pey-down retry queue. Fake pey only (demo_data)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import barrido as barrido_router
from app.routers import reconcile
from app.schemas import CobroEstado
from app.services import barrido, realtime
from app.services.pey import llaves
from app.services.pey.fake import FakePey
from app.services.pey.port import ChargeRequest


class DownPey(FakePey):
    down = True

    def create_charge(self, req):
        if self.down:
            raise TimeoutError("pey timeout")
        return super().create_charge(req)


@pytest.fixture
def env(monkeypatch):
    get_settings.cache_clear()
    barrido.COLA.items.clear()
    published: list[tuple[str, dict]] = []
    monkeypatch.setattr(realtime, "publish", lambda t, e: published.append((t, e)))
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    fake = DownPey()
    fake.down = False
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="COBRANDO"))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001"))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.commit()
        for i in (1, 2):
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
                    enviado_en=datetime.now(UTC) - timedelta(minutes=30),
                )
            )
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[reconcile.get_session] = override
    app.dependency_overrides[barrido_router.get_pey] = lambda: fake
    # no per-business client in these tests: the sweep falls back to the injected Fake
    monkeypatch.setattr(llaves, "get_pey", lambda _s, _negocio_id: None)
    yield engine, fake, published
    app.dependency_overrides.clear()
    get_settings.cache_clear()
    barrido.COLA.items.clear()


def estado(engine, cid):
    with Session(engine) as s:
        return s.get(db.CobroT, cid).estado


def sweep():
    return TestClient(app).post("/internal/barrido")


def test_sweep_marks_paid_cobro_missed_by_webhook(env):
    engine, fake, _ = env
    fake.charges["k-1"].estado = CobroEstado.PAGADO
    res = sweep()
    assert res.status_code == 200
    assert estado(engine, 1) == "PAGADO"
    assert estado(engine, 2) == "ENVIADO"
    body = res.json()
    assert body["corregidos"] == 1
    assert body["discrepancias"][0]["cobro_id"] == 1
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.cobro_id == 1)).all()
        assert [m.tipo for m in movs] == ["cobro_pagado"]


def test_sweep_twice_is_idempotent(env):
    engine, fake, _ = env
    fake.charges["k-1"].estado = CobroEstado.PAGADO
    sweep()
    second = sweep().json()
    assert second["corregidos"] == 0
    assert second["discrepancias"] == []
    with Session(engine) as s:
        assert len(s.exec(select(db.MovimientoT)).all()) == 1


def test_pey_failure_is_queued_and_retried(env):
    _, fake, _ = env
    fake.down = True
    now = datetime.now(UTC)
    req = ChargeRequest(idempotency_key="k-new", amount_cents=5000, metodo="codi_push")
    assert barrido.crear_cargo(fake, req, 1, 1, now=now) is None
    assert len(barrido.COLA.items) == 1
    # backoff: not due yet
    assert barrido.reintentar(fake, now=now)["reintentados"] == 0
    later = now + timedelta(minutes=5)
    assert barrido.reintentar(fake, now=later)["pendientes"] == 1  # retried, still down
    fake.down = False
    much_later = later + timedelta(hours=1)
    out = barrido.reintentar(fake, now=much_later)
    assert out["creados"] == 1
    assert barrido.COLA.items == []
    assert "k-new" in fake.charges


def test_pey_down_publishes_alert(env):
    _, fake, published = env
    fake.down = True
    req = ChargeRequest(idempotency_key="k-new", amount_cents=5000, metodo="codi_push")
    barrido.crear_cargo(fake, req, 1, 1)
    alerts = [e for t, e in published if t == "negocio:1" and e["tipo"] == "pey_caido"]
    assert len(alerts) == 1


def test_retry_stores_reference_on_cobro(env):
    engine, fake, _ = env
    fake.down = True
    with Session(engine) as s:
        s.add(
            db.CobroT(
                id=9,
                sesion_id=1,
                participante_id=1,
                monto=5000,
                metodo="codi_push",
                estado="CREADO",
                idempotency_key="k-new",
            )
        )
        s.commit()
    req = ChargeRequest(idempotency_key="k-new", amount_cents=5000, metodo="codi_push")
    now = datetime.now(UTC)
    barrido.crear_cargo(fake, req, 1, 1, now=now)
    fake.down = False
    with Session(engine) as s:
        out = barrido.reintentar(fake, now=now + timedelta(hours=1), session=s)
        assert out["creados"] == 1
        assert s.get(db.CobroT, 9).pey_referencia == fake.charges["k-new"].reference
        assert s.get(db.CobroT, 9).estado == "ENVIADO"
        # and the sweep can now settle it
        fake.charges["k-new"].estado = CobroEstado.PAGADO
        assert barrido.barrer(s, fake)["corregidos"] == 1
        assert s.get(db.CobroT, 9).estado == "PAGADO"


def test_sweep_after_midnight_covers_previous_business_day(env):
    engine, fake, _ = env
    # 03:00 CDMX = 09:00 UTC; the cobro was sent at 23:00 CDMX the night before
    run_at = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)
    with Session(engine) as s:
        c = s.get(db.CobroT, 1)
        c.estado = "PAGADO"  # settled earlier: only the previous-day window still lists it
        c.enviado_en = datetime(2026, 12, 14, 5, 0, tzinfo=UTC)
        s.add(c)
        s.commit()
    with Session(engine) as s:
        out = barrido.barrer(s, fake, now=run_at)
    assert out["revisados"] >= 2  # cobro 1 (settled, previous day) and cobro 2
    assert any(d["cobro_id"] == 1 for d in out["discrepancias"])  # pey still says ENVIADO
