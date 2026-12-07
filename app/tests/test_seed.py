import pytest
from sqlalchemy import event
from sqlmodel import Session, create_engine, select

from app import db
from app.services.seed import is_demo_data, seed_database

EXPECTED_ORDER = {
    "Taco al pastor": (4, 2800),
    "Taco de suadero": (2, 3000),
    "Horchata grande": (1, 800),
    "Jarrito": (1, 400),
}
SEEDED_TABLES = (
    db.NegocioT,
    db.LugarT,
    db.LetreroT,
    db.ProductoT,
    db.SesionT,
    db.ClienteT,
    db.ParticipanteT,
    db.CargoT,
)


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'seed.db'}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    db.init_db(engine)
    yield engine
    engine.dispose()


def test_seed_creates_el_fogon_with_6_tables_and_markers(engine):
    seed_database(engine)
    with Session(engine) as session:
        negocios = session.exec(select(db.NegocioT)).all()
        assert [negocio.nombre for negocio in negocios] == ["El Fogón"]
        mesas = session.exec(select(db.LugarT)).all()
        assert {mesa.nombre: (mesa.plano_x, mesa.plano_y) for mesa in mesas} == {
            "Mesa 1": (10, 10),
            "Mesa 2": (40, 10),
            "Mesa 3": (70, 10),
            "Mesa 4": (10, 50),
            "Mesa 5": (40, 50),
            "Mesa 6": (70, 50),
        }
        assert {mesa.negocio_id for mesa in mesas} == {negocios[0].id}
        letreros = session.exec(select(db.LetreroT)).all()
        assert len(letreros) == 6
        assert {letrero.lugar_id: letrero.marker_id for letrero in letreros} == {
            mesa.id: int(mesa.nombre.split()[-1]) for mesa in mesas
        }
        assert all(
            letrero.qr_token and letrero.revocado_en is None for letrero in letreros
        )
        assert session.exec(select(db.SesionT)).all() == []


def test_seed_menu_prices_make_demo_order_184(engine):
    seed_database(engine, demo_session=True)
    with Session(engine) as session:
        productos = session.exec(select(db.ProductoT)).all()
        assert {p.nombre: p.precio_base for p in productos} == {
            nombre: precio for nombre, (_, precio) in EXPECTED_ORDER.items()
        }
        sesion = session.exec(select(db.SesionT)).one()
        assert sesion.estado == "ABIERTA"
        assert sesion.abierta_en is not None
        assert session.get(db.LugarT, sesion.lugar_id).nombre == "Mesa 4"
        participantes = session.exec(select(db.ParticipanteT)).all()
        assert len(participantes) == 2
        assert {(p.sesion_id, p.estado) for p in participantes} == {
            (sesion.id, "activo")
        }
        clientes = [session.get(db.ClienteT, p.cliente_id) for p in participantes]
        assert {cliente.nombre_opcional for cliente in clientes} == {"Ana", "Luis"}
        assert all(cliente.verificado_en is not None for cliente in clientes)
        cargos = session.exec(select(db.CargoT)).all()
        assert len(cargos) == 4
        assert {cargo.sesion_id for cargo in cargos} == {sesion.id}
        nombres = {p.id: p.nombre for p in productos}
        assert {
            nombres[cargo.producto_id]: (
                cargo.cantidad,
                cargo.precio_unitario_congelado,
            )
            for cargo in cargos
        } == EXPECTED_ORDER
        assert (
            sum(cargo.cantidad * cargo.precio_unitario_congelado for cargo in cargos)
            == 18400
        )


def test_every_seeded_row_is_demo_data(engine):
    with Session(engine) as session:
        session.add(db.NegocioT(nombre="El Fogón", giro="restaurante"))
        session.commit()
    seed_database(engine, demo_session=True)
    with Session(engine) as session:
        real_negocio = session.exec(
            select(db.NegocioT).where(db.NegocioT.giro == "restaurante")
        ).one()
        assert not is_demo_data(session, real_negocio)
        for model, count in zip(SEEDED_TABLES, (1, 6, 6, 4, 1, 2, 2, 4), strict=True):
            rows = session.exec(select(model)).all()
            assert sum(is_demo_data(session, row) for row in rows) == count


def snapshot(engine):
    with Session(engine) as session:
        return {
            model.__tablename__: [
                row.model_dump() for row in session.exec(select(model))
            ]
            for model in SEEDED_TABLES
        }


def test_seed_is_idempotent(engine):
    seed_database(engine)
    original_catalog = snapshot(engine)
    assert len(original_catalog["lugar"]) == 6
    seed_database(engine)
    assert snapshot(engine) == original_catalog

    seed_database(engine, demo_session=True)
    with Session(engine) as session:
        sesion = session.exec(select(db.SesionT)).one()
        sesion.estado = "CUENTA_PEDIDA"
        session.add(sesion)
        session.commit()
    active_demo = snapshot(engine)
    assert len(active_demo["cargo"]) == 4
    seed_database(engine, demo_session=True)
    seed_database(engine)
    assert snapshot(engine) == active_demo
