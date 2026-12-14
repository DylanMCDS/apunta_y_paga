"""APY-056: POST /cobros/mi-parte, a participant pays their own share (or another's). Fake pey."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import cobros
from app.services import cuenta, ledger, mesa
from app.services.pey.fake import FakePey
from app.services.pey.webhook import Payment


def build(engine, estado="CUENTA_PEDIDA"):
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(
            db.SesionT(id=1, lugar_id=4, estado=estado, propina_pct=10, abierta_en=datetime.now(UTC))
        )
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        for i in (1, 2, 3):
            s.add(db.ClienteT(id=i, telefono_e164="+52155000000" + str(i).zfill(2), verificado_en=datetime.now(UTC)))
        s.commit()
        for i in (1, 2, 3):
            s.add(db.ParticipanteT(id=i, sesion_id=1, cliente_id=i))
        s.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=2, precio_unitario_congelado=9200))
        s.commit()


@pytest.fixture
def env():
    get_settings.cache_clear()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    build(engine)

    def override():
        with Session(engine) as s:
            yield s

    fake = FakePey()
    app.dependency_overrides[cobros.get_session] = override
    app.dependency_overrides[cobros.get_pey] = lambda: fake
    yield engine, fake
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def pay_for(who, body=None):
    c = TestClient(app)
    c.cookies.set(mesa.COOKIE, mesa.sign_cookie(who))
    return c.post("/cobros/mi-parte", json=body or {})


def expected(engine):
    with Session(engine) as s:
        cargos = list(s.exec(select(db.CargoT)))
    return cuenta.shares(cargos, 10, ["1", "2", "3"], por_consumo=False)


def settle(engine, cobro_id):
    with Session(engine) as s:
        cobro = s.get(db.CobroT, cobro_id)
        ledger.apply_payment(s, 1, Payment(referencia=cobro.pey_referencia, amount_cents=cobro.monto))
        s.commit()


def test_mi_parte_charges_own_share(env):
    engine, _fake = env
    r = pay_for(1)
    assert r.status_code == 200
    with Session(engine) as s:
        cs = s.exec(select(db.CobroT)).all()
    assert len(cs) == 1 and cs[0].participante_id == 1
    assert cs[0].monto == expected(engine)["1"]
    assert cs[0].metodo == "codi_push" and cs[0].estado == "ENVIADO"
    assert r.json()["cobro"]["participante_id"] == 1
    again = pay_for(1)  # idempotent: same cobro, pey is not called twice
    assert again.status_code == 200 and again.json()["cobro"]["id"] == r.json()["cobro"]["id"]
    with Session(engine) as s:
        assert len(s.exec(select(db.CobroT)).all()) == 1
    assert TestClient(app).post("/cobros/mi-parte", json={}).status_code == 401


def test_mi_parte_before_bill_uses_equal_share(env):
    engine, _fake = env
    with Session(engine) as s:
        s.get(db.SesionT, 1).estado = "ABIERTA"
        s.commit()
    r = pay_for(2)
    assert r.status_code == 200
    with Session(engine) as s:
        c = s.exec(select(db.CobroT)).one()
        assert s.get(db.SesionT, 1).estado == "COBRANDO"
    assert c.participante_id == 2 and c.monto == expected(engine)["2"]


def test_paying_for_other_participant_covers_their_share(env):
    engine, _fake = env
    r = pay_for(1, {"por_participante_id": 2})
    assert r.status_code == 200
    with Session(engine) as s:
        c = s.exec(select(db.CobroT)).one()
    assert c.participante_id == 2 and c.monto == expected(engine)["2"]
    assert pay_for(1, {"por_participante_id": 99}).status_code == 422


def test_paid_participant_becomes_inactivo(env):
    engine, _fake = env
    settle(engine, pay_for(1).json()["cobro"]["id"])
    with Session(engine) as s:
        assert s.get(db.ParticipanteT, 1).estado == "inactivo"
        assert s.get(db.ParticipanteT, 2).estado == "activo"


def test_session_is_parcial_until_all_paid(env):
    engine, _fake = env
    settle(engine, pay_for(1).json()["cobro"]["id"])
    with Session(engine) as s:
        assert s.get(db.SesionT, 1).estado == "PARCIAL"
    # the others still owe the same amounts although participant 1 is now inactivo
    for who in (2, 3):
        r = pay_for(who)
        assert r.status_code == 200
        assert r.json()["cobro"]["monto"] == expected(engine)[str(who)]
        settle(engine, r.json()["cobro"]["id"])
        with Session(engine) as s:
            assert s.get(db.SesionT, 1).estado == ("PARCIAL" if who == 2 else "PAGADA")


def test_zero_share_participant_does_not_keep_paid_bill_parcial(env):
    engine, _fake = env
    with Session(engine) as s:
        sesion = s.get(db.SesionT, 1)
        sesion.modo_division = "por_consumo"
        s.add(sesion)
        cargo = s.exec(select(db.CargoT)).first()
        cargo.asignado_a = [1]
        s.add(cargo)
        for pid in (2, 3):
            p = s.get(db.ParticipanteT, pid)
            p.estado = "inactivo"
            s.add(p)
        s.commit()
    with Session(engine) as s:
        s.add(db.ParticipanteT(id=4, sesion_id=1, cliente_id=2))
        p2 = s.get(db.ParticipanteT, 2)
        p2.estado = "activo"
        s.add(p2)
        s.commit()
    settle(engine, pay_for(1).json()["cobro"]["id"])
    with Session(engine) as s:
        assert s.get(db.SesionT, 1).estado == "PAGADA"
