import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.main import app
from app.routers import mover as mover_router
from app.services import realtime
from app.services.mover import MoverRefused, mover, unir
from app.services.staff_auth import Principal


def seed(session: Session) -> None:
    session.add(db.NegocioT(id=1, nombre="Taquería", giro="taquería"))
    session.add(db.NegocioT(id=2, nombre="Otro", giro="bar"))
    for lugar_id, negocio_id in ((1, 1), (2, 1), (3, 1), (9, 2)):
        session.add(
            db.LugarT(
                id=lugar_id,
                negocio_id=negocio_id,
                nombre=f"Mesa {lugar_id}",
                plano_x=0,
                plano_y=0,
            )
        )
    session.add(db.PersonalT(id=1, negocio_id=1, nombre="Operadora"))
    session.add(
        db.ProductoT(
            id=1, negocio_id=1, nombre="Taco", tipo="platillo", precio_base=2500
        )
    )
    session.add(db.SesionT(id=1, lugar_id=1, estado="ABIERTA"))
    session.add(db.SesionT(id=2, lugar_id=2, estado="ABIERTA"))
    for cid in (1, 2, 3):
        session.add(db.ClienteT(id=cid, telefono_e164=f"demo-{cid}"))
    # session 1: Ana (p1) and Beto (p2); session 2: Beto again (p3) and Carla (p4)
    for pid, sid, cid in ((1, 1, 1), (2, 1, 2), (3, 2, 2), (4, 2, 3)):
        session.add(db.ParticipanteT(id=pid, sesion_id=sid, cliente_id=cid))
    session.add(
        db.CargoT(
            id=1,
            sesion_id=1,
            producto_id=1,
            cantidad=2,
            precio_unitario_congelado=2500,
            asignado_a=[1],
        )
    )
    session.add(
        db.CargoT(
            id=2,
            sesion_id=2,
            producto_id=1,
            cantidad=1,
            precio_unitario_congelado=2500,
            asignado_a=[3, 4],
        )
    )
    session.commit()


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        seed(s)
        yield s
    engine.dispose()


def test_move_to_free_table_keeps_cargos(session):
    sub = realtime.subscribe("negocio:1")
    try:
        sesion = mover(session, 1, 3, negocio_id=1, actor="personal:1")
        events = [sub.queue.get_nowait() for _ in range(sub.queue.qsize())]
    finally:
        sub.close()

    assert sesion.lugar_id == 3
    assert session.get(db.CargoT, 1).sesion_id == 1
    assert {
        p.id
        for p in session.exec(
            select(db.ParticipanteT).where(db.ParticipanteT.sesion_id == 1)
        )
    } == {1, 2}
    audit = session.exec(select(db.AuditoriaT)).one()
    assert (
        audit.actor,
        audit.accion,
        audit.detalle["de_lugar_id"],
        audit.detalle["a_lugar_id"],
    ) == (
        "personal:1",
        "sesion_movida",
        1,
        3,
    )
    lugares = {
        e["detalle"].get("lugar_id") for e in events if e["tipo"] == "mesa.actualizada"
    }
    assert lugares == {1, 3}


def test_move_to_occupied_table_is_refused(session):
    with pytest.raises(MoverRefused) as err:
        mover(session, 1, 2, negocio_id=1, actor="personal:1")

    assert err.value.status == 409
    assert session.get(db.SesionT, 1).lugar_id == 1
    assert session.exec(select(db.AuditoriaT)).all() == []


def test_move_to_other_business_table_is_not_found(session):
    with pytest.raises(MoverRefused) as err:
        mover(session, 1, 9, negocio_id=1, actor="personal:1")

    assert err.value.status == 404
    assert session.get(db.SesionT, 1).lugar_id == 1


def test_merge_joins_cargos_and_participants(session):
    sesion = unir(session, 1, 2, negocio_id=1, actor="personal:1")

    assert sesion.id == 1
    otra = session.get(db.SesionT, 2)
    assert otra.estado == "CERRADA" and otra.cerrada_en is not None
    assert session.get(db.CargoT, 2).sesion_id == 1
    # Beto was at both tables: one participant (p2); his charge share follows him
    assert session.get(db.CargoT, 2).asignado_a == [2, 4]
    activos = session.exec(
        select(db.ParticipanteT.cliente_id).where(
            db.ParticipanteT.sesion_id == 1, db.ParticipanteT.estado == "activo"
        )
    ).all()
    assert sorted(activos) == [1, 2, 3]
    audit = session.exec(select(db.AuditoriaT)).one()
    assert (audit.accion, audit.detalle["sesion_id"], audit.detalle["unida_id"]) == (
        "sesiones_unidas",
        1,
        2,
    )


def test_merge_refused_while_cobrando(session):
    session.get(db.SesionT, 2).estado = "COBRANDO"
    session.commit()

    with pytest.raises(MoverRefused) as err:
        unir(session, 1, 2, negocio_id=1, actor="personal:1")

    assert err.value.status == 409
    assert session.get(db.CargoT, 2).sesion_id == 2
    assert session.get(db.SesionT, 2).estado == "COBRANDO"


# --- HTTP ---


@pytest.fixture
def http():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        seed(s)

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[mover_router.get_session] = override
    app.dependency_overrides[mover_router.current_staff] = lambda: Principal(
        personal_id=1, negocio_id=1, rol="mesero"
    )
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def test_mover_and_unir_endpoints(http):
    client = TestClient(app)
    moved = client.post("/sesiones/1/mover", json={"lugar_id": 3})
    busy = client.post("/api/sesiones/2/mover", json={"lugar_id": 3})
    merged = client.post("/sesiones/1/unir", json={"sesion_id": 2})

    assert moved.status_code == 200, moved.text
    assert moved.json()["lugar_id"] == 3
    assert busy.status_code == 409
    assert merged.status_code == 200, merged.text
    assert merged.json()["id"] == 1


def test_mover_refuses_non_staff(http):
    app.dependency_overrides[mover_router.current_staff] = lambda: None
    r = TestClient(app).post("/sesiones/1/mover", json={"lugar_id": 3})

    assert r.status_code == 403
    with Session(http) as s:
        assert s.get(db.SesionT, 1).lugar_id == 1
