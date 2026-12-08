import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers.cargos import get_session
from app.services import realtime
from app.services.seed import seed_database


@pytest.fixture
def catalog(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'catalog.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as session:
        mesa = session.exec(select(db.LugarT).where(db.LugarT.nombre == "Mesa 4")).one()
        cuenta = db.SesionT(lugar_id=mesa.id)
        session.add(cuenta)
        session.commit()
        session_id = cuenta.id
        products = {
            product.nombre: product.id for product in session.exec(select(db.ProductoT))
        }

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        yield TestClient(app), engine, session_id, products
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()


def confirm(client, session_id, quantities):
    return client.post(
        f"/sesiones/{session_id}/cargos",
        json={
            "lineas": [
                {"producto_id": product_id, "cantidad": quantity}
                for product_id, quantity in quantities.items()
            ]
        },
    )


def test_adds_cargo_with_frozen_unit_price(catalog):
    client, engine, session_id, products = catalog
    response = confirm(client, session_id, {products["Taco al pastor"]: 2})
    assert response.status_code == 201
    with Session(engine) as session:
        cargo = session.exec(select(db.CargoT)).one()
        assert cargo.cantidad == 2
        assert cargo.precio_unitario_congelado == 2800


def test_demo_order_totals_184(catalog):
    client, _, session_id, products = catalog
    quantities = {
        products["Taco al pastor"]: 4,
        products["Taco de suadero"]: 2,
        products["Horchata grande"]: 1,
        products["Jarrito"]: 1,
    }
    response = confirm(client, session_id, quantities)
    assert response.status_code == 201
    assert response.json()["total_cents"] == 18400


def test_price_change_does_not_alter_frozen_cargo(catalog):
    client, engine, session_id, products = catalog
    product_id = products["Taco al pastor"]
    assert confirm(client, session_id, {product_id: 1}).status_code == 201
    with Session(engine) as session:
        product = session.get(db.ProductoT, product_id)
        product.precio_base = 3300
        session.add(product)
        session.commit()

    response = confirm(client, session_id, {product_id: 1})
    assert response.status_code == 201
    assert response.json()["total_cents"] == 6100
    with Session(engine) as session:
        prices = session.exec(
            select(db.CargoT.precio_unitario_congelado).order_by(db.CargoT.id)
        ).all()
        assert prices == [2800, 3300]


def test_rejects_cargo_on_closed_session(catalog):
    client, engine, session_id, products = catalog
    with Session(engine) as session:
        cuenta = session.get(db.SesionT, session_id)
        cuenta.estado = "CUENTA_PEDIDA"
        session.add(cuenta)
        session.commit()

    response = confirm(client, session_id, {products["Taco al pastor"]: 1})
    assert response.status_code == 409
    with Session(engine) as session:
        assert session.exec(select(db.CargoT)).first() is None


def test_confirmed_orders_publish_the_running_total(catalog):
    client, _, session_id, products = catalog
    topic = f"sesion:{session_id}"
    subscription = realtime.subscribe(topic)
    try:
        for expected_total in (2800, 5600):
            response = confirm(client, session_id, {products["Taco al pastor"]: 1})
            assert response.status_code == 201
            assert not subscription.queue.empty()
            assert subscription.queue.get_nowait() == {
                "tipo": "cuenta.actualizada",
                "topic": topic,
                "sesion_id": session_id,
                "estado": "ABIERTA",
                "detalle": {"total_cents": expected_total},
            }
    finally:
        subscription.close()


def test_catalog_lists_only_available_products_for_the_session_business(catalog):
    client, engine, session_id, products = catalog
    with Session(engine) as session:
        jarrito = session.get(db.ProductoT, products["Jarrito"])
        jarrito.disponible = False
        other = db.NegocioT(nombre="Otro negocio", giro="fonda")
        session.add(other)
        session.flush()
        session.add(
            db.ProductoT(
                negocio_id=other.id, nombre="Café", tipo="bebida", precio_base=3000
            )
        )
        session.commit()

    response = client.get(f"/api/sesiones/{session_id}/catalogo")

    assert response.status_code == 200
    body = response.json()
    assert body["mesa"] == "Mesa 4"
    assert body["demo_data"] is True
    assert {row["nombre"]: row["precio_base"] for row in body["productos"]} == {
        "Taco al pastor": 2800,
        "Taco de suadero": 3000,
        "Horchata grande": 800,
    }


def test_catalog_can_confirm_an_order_through_the_web_api(catalog):
    client, _, session_id, products = catalog

    response = client.post(
        f"/api/sesiones/{session_id}/cargos",
        json={"lineas": [{"producto_id": products["Taco al pastor"], "cantidad": 1}]},
    )

    assert response.status_code == 201
    assert response.json() == {"total_cents": 2800}


def confirm_with_key(client, session_id, quantities, key):
    return client.post(
        f"/sesiones/{session_id}/cargos",
        json={
            "lineas": [
                {"producto_id": product_id, "cantidad": quantity}
                for product_id, quantity in quantities.items()
            ]
        },
        headers={"Idempotency-Key": key},
    )


def test_reconfirming_same_order_key_does_not_double_cargos(catalog):
    client, engine, session_id, products = catalog
    quantities = {
        products["Taco al pastor"]: 4,
        products["Taco de suadero"]: 2,
        products["Horchata grande"]: 1,
        products["Jarrito"]: 1,
    }
    first = confirm_with_key(client, session_id, quantities, "pedido-mesa-4-a")
    retry = confirm_with_key(client, session_id, quantities, "pedido-mesa-4-a")

    assert first.status_code == 201
    assert retry.status_code == 201
    assert first.json()["total_cents"] == 18400
    assert retry.json()["total_cents"] == 18400
    with Session(engine) as session:
        assert len(session.exec(select(db.CargoT)).all()) == 4


def test_new_round_with_new_key_adds_cargos(catalog):
    client, engine, session_id, products = catalog
    quantities = {products["Taco al pastor"]: 2}
    assert confirm_with_key(client, session_id, quantities, "ronda-1").status_code == 201

    second = confirm_with_key(client, session_id, quantities, "ronda-2")

    assert second.status_code == 201
    assert second.json()["total_cents"] == 11200
    with Session(engine) as session:
        assert len(session.exec(select(db.CargoT)).all()) == 2


def test_reused_key_with_a_different_order_is_refused_without_cargos(catalog):
    client, engine, session_id, products = catalog
    assert confirm_with_key(
        client, session_id, {products["Taco al pastor"]: 1}, "ronda-x"
    ).status_code == 201

    response = confirm_with_key(
        client, session_id, {products["Taco al pastor"]: 3}, "ronda-x"
    )

    assert response.status_code == 422
    with Session(engine) as session:
        assert len(session.exec(select(db.CargoT)).all()) == 1
