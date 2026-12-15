import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers.carrito import get_session
from app.services import carrito as carrito_service
from app.services.mesa import COOKIE, sign_cookie
from app.services.seed import seed_database


@pytest.fixture
def ctx(tmp_path):
    carrito_service.reset()
    engine = create_engine(f"sqlite:///{tmp_path / 'carrito.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as session:
        negocio = session.exec(select(db.NegocioT)).first()
        mesa = session.exec(select(db.LugarT).where(db.LugarT.nombre == "Mesa 4")).one()
        cuenta = db.SesionT(lugar_id=mesa.id)
        cliente = db.ClienteT(telefono_e164="+520000000002")
        otro = db.ClienteT(telefono_e164="+520000000003")
        session.add_all([cuenta, cliente, otro])
        session.commit()
        participante = db.ParticipanteT(sesion_id=cuenta.id, cliente_id=cliente.id)
        session.add(participante)
        session.commit()
        productos = {p.nombre: p for p in session.exec(select(db.ProductoT))}
        dudoso = db.ProductoT(
            negocio_id=negocio.id, nombre="Pescado del día", tipo="plato", precio_base=0, precio_a_confirmar=True
        )
        session.add(dudoso)
        session.commit()
        ids = {
            "sesion": cuenta.id,
            "participante": participante.id,
            "cliente": cliente.id,
            "otro": otro.id,
            "dudoso": dudoso.id,
        }
        precios = {nombre: (p.id, p.precio_base) for nombre, p in productos.items()}

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        client = TestClient(app)
        client.cookies.set(COOKIE, sign_cookie(ids["cliente"]))
        yield client, engine, ids, precios
    finally:
        del app.dependency_overrides[get_session]
        carrito_service.reset()
        engine.dispose()


def poner(client, ids, producto_id, cantidad):
    return client.patch(
        f"/sesiones/{ids['sesion']}/carrito",
        json={"participante_id": ids["participante"], "producto_id": producto_id, "cantidad": cantidad},
    )


def ver(client, ids):
    return client.get(f"/sesiones/{ids['sesion']}/carrito", params={"participante_id": ids["participante"]})


def test_cart_total_comes_from_backend(ctx):
    client, _, ids, precios = ctx
    (pid, precio), (pid2, precio2) = list(precios.values())[:2]
    assert poner(client, ids, pid, 2).status_code == 200
    respuesta = poner(client, ids, pid2, 1)
    assert respuesta.status_code == 200
    assert respuesta.json()["total_cents"] == 2 * precio + precio2
    leido = ver(client, ids).json()
    assert leido["total_cents"] == 2 * precio + precio2
    assert {i["producto_id"]: i["subtotal_cents"] for i in leido["items"]} == {pid: 2 * precio, pid2: precio2}
    # The client never supplies prices: a forged one is ignored.
    forjado = client.patch(
        f"/sesiones/{ids['sesion']}/carrito",
        json={"participante_id": ids["participante"], "producto_id": pid, "cantidad": 1, "precio_cents": 1},
    )
    assert forjado.json()["total_cents"] == precio + precio2
    assert poner(client, ids, pid, 0).json()["total_cents"] == precio2


def test_enviar_pedido_requires_button(ctx):
    client, engine, ids, precios = ctx
    pid, precio = next(iter(precios.values()))
    poner(client, ids, pid, 3)
    with Session(engine) as session:
        assert session.exec(select(db.PedidoT)).all() == []  # editing the cart never orders
    sin_boton = client.post(f"/sesiones/{ids['sesion']}/carrito/enviar", json={"participante_id": ids["participante"]})
    assert sin_boton.status_code == 201
    pedido = sin_boton.json()
    assert pedido["estado"] in {"PENDIENTE", "ACEPTADO"}
    assert pedido["total_cents"] == 3 * precio
    assert ver(client, ids).json()["items"] == []  # the cart empties after sending
    vacio = client.post(f"/sesiones/{ids['sesion']}/carrito/enviar", json={"participante_id": ids["participante"]})
    assert vacio.status_code == 422


def test_status_updates_live(ctx):
    client, engine, ids, precios = ctx
    pid, _ = next(iter(precios.values()))
    poner(client, ids, pid, 1)
    pedido = client.post(
        f"/sesiones/{ids['sesion']}/carrito/enviar", json={"participante_id": ids["participante"]}
    ).json()
    with Session(engine) as session:
        fila = session.get(db.PedidoT, pedido["id"])
        fila.estado = "EN_PREPARACION"
        session.add(fila)
        session.commit()
    leido = ver(client, ids).json()
    assert [(p["id"], p["estado"]) for p in leido["pedidos"]] == [(pedido["id"], "EN_PREPARACION")]
    with Session(engine) as session:
        fila = session.get(db.PedidoT, pedido["id"])
        fila.estado = "RECHAZADO"
        fila.nota = "Se acabó"
        session.add(fila)
        session.commit()
    rechazado = ver(client, ids).json()["pedidos"][0]
    assert rechazado["estado"] == "RECHAZADO"
    assert rechazado["motivo"] == "Se acabó"


def test_precio_a_confirmar_cannot_be_ordered(ctx):
    client, _, ids, _ = ctx
    respuesta = poner(client, ids, ids["dudoso"], 1)
    assert respuesta.status_code == 422
    assert ver(client, ids).json()["items"] == []


def test_cart_belongs_to_the_verified_participant(ctx):
    client, _, ids, precios = ctx
    pid, _ = next(iter(precios.values()))
    client.cookies.set(COOKIE, sign_cookie(ids["otro"]))
    assert poner(client, ids, pid, 1).status_code == 403
    assert ver(client, ids).status_code == 403
