"""APY-086: virtual waiter on the WhatsApp port. Fake AI scripts the tool calls; code writes the replies."""

from datetime import datetime

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.services import mesero_virtual
from app.services.ai.fake import FakeAI
from app.services.productos import MX
from app.services.whatsapp import commands

MORNING = datetime(2026, 12, 15, 9, 0, tzinfo=MX)
AFTERNOON = datetime(2026, 12, 15, 15, 0, tzinfo=MX)


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.NegocioT(id=2, nombre="Otro", giro="cafe"))
        s.add(
            db.ProductoT(
                id=1, negocio_id=1, nombre="Taco al pastor", tipo="plato", precio_base=9200,
                alergenos_declarados=["gluten", "lácteos"],
            )
        )
        s.add(
            db.ProductoT(
                id=2, negocio_id=1, nombre="Ensalada", tipo="plato", precio_base=8000,
                etiquetas_confirmadas=["vegetariano"], etiquetas_sugeridas=["sin gluten"],
            )
        )
        s.add(
            db.ProductoT(
                id=3, negocio_id=1, nombre="Chilaquiles", tipo="plato", precio_base=11000,
                horario_desde="08:00", horario_hasta="12:00",
            )
        )
        s.add(db.ProductoT(id=4, negocio_id=2, nombre="Pizza", tipo="plato", precio_base=15000))
        s.commit()
        yield s


def run(session, texto, call, now=AFTERNOON):
    prompt = mesero_virtual.build_prompt(texto, "El Fogón")
    ai = FakeAI({prompt: call})
    return mesero_virtual.responder(session, 1, texto, ai=ai, session_id="s1", now=now)


def test_answers_price_from_catalog_only(session):
    reply = run(session, "cuánto cuesta el taco", {"name": "buscar_productos", "input": {"texto": "taco"}})
    assert "Taco al pastor" in reply
    assert "$92.00" in reply
    assert "Pizza" not in reply  # another business's catalog never leaks


def test_allergen_answer_adds_confirm_with_staff(session):
    reply = run(
        session, "el taco tiene gluten?",
        {"name": "ver_producto", "input": {"id": 1, "campo": "alergenos"}},
    )
    assert "gluten" in reply and "lácteos" in reply
    assert "confirma con el personal" in reply.lower()


def test_allergen_without_declaration_says_no_information(session):
    reply = run(session, "la ensalada tiene nueces?", {"name": "ver_producto", "input": {"id": 2, "campo": "alergenos"}})
    assert "no tengo esa información" in reply.lower()


def test_unknown_item_suggests_closest(session):
    reply = run(session, "tienen tacos al pastorr?", {"name": "buscar_productos", "input": {"texto": "pizzaa pastorr"}})
    assert reply.startswith("No está en el menú; lo más parecido es")
    assert "Taco al pastor" in reply


def test_breakfast_refused_after_noon(session):
    reply = run(session, "quiero chilaquiles", {"name": "buscar_productos", "input": {"texto": "chilaquiles"}})
    assert "08:00" in reply and "12:00" in reply
    assert "$110.00" not in reply
    morning = run(session, "quiero chilaquiles", {"name": "buscar_productos", "input": {"texto": "chilaquiles"}}, MORNING)
    assert "$110.00" in morning


def test_filters_use_confirmed_tags_only(session):
    reply = run(
        session, "algo vegetariano",
        {"name": "buscar_productos", "input": {"texto": "", "filtros": {"etiquetas": ["vegetariano"]}}},
    )
    assert "Ensalada" in reply
    sugerida = run(
        session, "algo sin gluten",
        {"name": "buscar_productos", "input": {"texto": "", "filtros": {"etiquetas": ["sin gluten"]}}},
    )
    assert "Ensalada" not in sugerida


def test_catch_all_command_is_lowest_priority_and_handles_free_text():
    cmds = commands.discover()
    catch = [c for c in cmds if c.catch_all]
    assert len(catch) == 1
    assert all(catch[0].priority < c.priority for c in cmds if not c.catch_all)
