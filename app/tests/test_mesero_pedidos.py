"""APY-104: cart tools + explicit-button order flow of the virtual waiter."""

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.services import pedidos
from app.services.mesero_virtual import carrito
from app.services.whatsapp.fake import FakeWhatsApp

PHONE = "+5215500000001"


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    carrito.limpiar()
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa 1", plano_x=0, plano_y=0))
        s.add(db.ClienteT(id=1, telefono_e164=PHONE))
        s.add(db.SesionT(id=1, lugar_id=1))
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1, estado="activo"))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        s.add(db.ProductoT(id=2, negocio_id=1, nombre="Horchata", tipo="bebida", precio_base=3500))
        s.commit()
        yield s


def _pedidos(session):
    return session.exec(select(db.PedidoT)).all()


def test_order_created_only_on_button_reply(session):
    wa = FakeWhatsApp()
    carrito.agregar(session, 1, 1, 1, 2)
    carrito.enviar_pedido(session, wa, PHONE, 1, 1)
    assert wa.buttons and wa.buttons[-1][2] == ["Enviar pedido", "Cambiar"]
    assert _pedidos(session) == []  # preparing never creates the pedido
    carrito.responder_boton(session, wa, PHONE, 1, 1, "Cambiar")
    assert _pedidos(session) == []
    carrito.responder_boton(session, wa, PHONE, 1, 1, "Enviar pedido")
    creados = _pedidos(session)
    assert len(creados) == 1 and creados[0].estado == "PENDIENTE"
    assert carrito.ver(session, 1, 1)["lineas"] == []  # cart emptied once sent


def test_cart_totals_come_from_backend(session):
    carrito.agregar(session, 1, 1, 1, 2)
    resultado = carrito.agregar(session, 1, 1, 2, 1)
    assert resultado["total_cents"] == 2 * 9200 + 3500
    quitado = carrito.quitar(session, 1, 1, 1, 1)
    assert quitado["total_cents"] == 9200 + 3500
    # the model cannot inject a price: tool data with a price key is ignored
    carrito.ejecutar_tool(session, FakeWhatsApp(), PHONE, 1, 1, "carrito_agregar", {"producto_id": 2, "cantidad": 1, "precio": 1})
    assert carrito.ver(session, 1, 1)["total_cents"] == 9200 + 2 * 3500


def test_rejected_order_notifies_with_alternative(session):
    wa = FakeWhatsApp()
    carrito.agregar(session, 1, 1, 1, 1)
    carrito.enviar_pedido(session, wa, PHONE, 1, 1)
    carrito.responder_boton(session, wa, PHONE, 1, 1, "Enviar pedido")
    pedido = _pedidos(session)[0]
    session.add(db.PersonalT(id=1, negocio_id=1, nombre="Ana", rol="mesero", activo=True))
    session.commit()
    pedidos.cambiar_estado(session, pedido.id, 1, "rechazar")
    carrito.notificar_resultado(session, wa, pedido.id, "rechazar", "Horchata")
    assert wa.sent and wa.sent[-1][0] == PHONE
    assert "Horchata" in wa.sent[-1][1] and "rechaz" in wa.sent[-1][1].lower()


def test_discount_request_changes_nothing(session):
    wa = FakeWhatsApp()
    carrito.agregar(session, 1, 1, 1, 1)
    antes = carrito.ver(session, 1, 1)
    banned = ("descuento", "precio", "cobr", "cargo", "otro")
    assert carrito.TOOL_NAMES and not any(b in n for n in carrito.TOOL_NAMES for b in banned)
    reply = carrito.ejecutar_tool(session, wa, PHONE, 1, 1, "aplicar_descuento", {"pct": 100})
    assert reply  # a safe refusal, not silence
    assert carrito.ver(session, 1, 1) == antes
    assert _pedidos(session) == [] and session.exec(select(db.CargoT)).all() == []
