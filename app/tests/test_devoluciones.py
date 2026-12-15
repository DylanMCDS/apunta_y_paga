import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.main import app
from app.routers import devoluciones as dev_router
from app.services import realtime
from app.services.devoluciones import DevolucionRefused, refund
from app.services.staff_auth import Principal


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(db.NegocioT(id=1, nombre="Taquería", giro="taquería"))
        session.add(db.NegocioT(id=2, nombre="Otra", giro="café"))
        session.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa", plano_x=0, plano_y=0))
        session.add(db.SesionT(id=1, lugar_id=1, estado="PAGADA"))
        session.add(db.ClienteT(id=1, telefono_e164="demo-1"))
        session.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        session.add(
            db.CobroT(
                id=1,
                sesion_id=1,
                participante_id=1,
                monto=1500,
                propina=150,
                metodo="codi_push",
                estado="PAGADO",
                pey_referencia="demo-1",
                idempotency_key="share-1",
            )
        )
        session.commit()
        yield session
    engine.dispose()


def do_refund(session, monto, cobro_id=1):
    return refund(session, cobro_id, monto, negocio_id=1, personal_id=1)


def test_full_refund_marks_devuelto_and_appends_movement(session):
    subscription = realtime.subscribe("negocio:1")
    try:
        result = do_refund(session, 1650)
        event = subscription.queue.get_nowait()
    finally:
        subscription.close()

    assert event["tipo"] == "cobro_devuelto"
    assert result.cobro.estado == "DEVUELTO"
    move = session.exec(
        select(db.MovimientoT).where(db.MovimientoT.tipo == "devolucion")
    ).one()
    assert (move.cobro_id, move.monto, move.actor) == (1, 1650, "personal:1")
    audit = session.exec(select(db.AuditoriaT)).one()
    assert (audit.negocio_id, audit.actor, audit.accion) == (
        1,
        "personal:1",
        "cobro_devuelto",
    )
    assert audit.detalle["monto"] == 1650


def test_partial_refund_keeps_remaining(session):
    first = do_refund(session, 500)
    assert first.cobro.estado == "PAGADO"
    assert first.restante == 1150

    second = do_refund(session, 1150)
    assert second.cobro.estado == "DEVUELTO"
    assert second.restante == 0
    moves = session.exec(
        select(db.MovimientoT).where(db.MovimientoT.tipo == "devolucion")
    ).all()
    assert [m.monto for m in moves] == [500, 1150]


def test_refund_over_paid_amount_is_refused(session):
    do_refund(session, 1000)
    with pytest.raises(DevolucionRefused) as err:
        do_refund(session, 651)
    assert err.value.status == 409
    with pytest.raises(DevolucionRefused) as err:
        do_refund(session, 0)
    assert err.value.status == 422
    with pytest.raises(DevolucionRefused) as err:
        refund(session, 1, 10, negocio_id=2, personal_id=1)
    assert err.value.status == 404

    assert session.get(db.CobroT, 1).estado == "PAGADO"
    moves = session.exec(
        select(db.MovimientoT).where(db.MovimientoT.tipo == "devolucion")
    ).all()
    assert [m.monto for m in moves] == [1000]


def test_unpaid_cobro_cannot_be_refunded(session):
    cobro = session.get(db.CobroT, 1)
    cobro.estado = "ENVIADO"
    session.add(cobro)
    session.commit()
    with pytest.raises(DevolucionRefused) as err:
        do_refund(session, 100)
    assert err.value.status == 409


@pytest.fixture
def http(session):
    engine = session.get_bind()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[dev_router.get_session] = override
    app.dependency_overrides[dev_router.current_staff] = lambda: Principal(
        personal_id=1, negocio_id=1, rol="dueño"
    )
    yield
    app.dependency_overrides.clear()


def test_manual_record_when_pey_has_no_refunds(session, http):
    client = TestClient(app)
    r = client.post("/cobros/1/devolver", json={"monto": 400})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["manual"] is True
    assert "banco" in body["aviso"]
    assert (body["estado"], body["monto"], body["restante"]) == ("PAGADO", 400, 1250)

    over = client.post("/api/cobros/1/devolver", json={"monto": 9999})
    assert over.status_code == 409
    full = client.post("/cobros/1/devolver", json={"monto": 1250})
    assert full.json()["estado"] == "DEVUELTO"
    again = client.post("/cobros/1/devolver", json={"monto": 1})
    assert again.status_code == 409
