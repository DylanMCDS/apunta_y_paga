"""APY-109: owner questions over WhatsApp -> a whitelisted, parameterized query. Fake data only."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.services import consultas
from app.services.ai.port import AIResult

NOON = datetime(2026, 12, 14, 18, 0, tzinfo=UTC)  # Monday 12:00 in Mexico City
DUENO = "+5215500000099"
CLIENTE = "+5215500001001"


class ScriptedAI:
    """Answers `structured` with a fixed mapping (what the LLM would extract)."""

    demo_data = True

    def __init__(self, raw: dict):
        self.raw = raw
        self.prompts: list[str] = []

    def structured(self, prompt, schema, *, session_id, image=None):
        self.prompts.append(prompt)
        return AIResult(schema.model_validate(self.raw), demo_data=True)


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.NegocioT(id=2, nombre="Otro", giro="cafe"))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa 1", plano_x=0, plano_y=0))
        s.add(db.LugarT(id=2, negocio_id=2, nombre="Mesa A", plano_x=0, plano_y=0))
        s.add(db.PersonalT(id=1, negocio_id=1, nombre="Ana", rol="dueño", telefono=DUENO))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=2500))
        s.commit()
        yield s
    engine.dispose()


def pay(s, n, monto, when, lugar=1, propina=0, por=None):
    s.add(db.SesionT(id=n, lugar_id=lugar, estado="PAGADA", abierta_en=when, pagada_en=when))
    s.add(db.ClienteT(id=n, telefono_e164=f"+52155000100{n:02d}"))
    s.commit()
    s.add(db.ParticipanteT(id=n, sesion_id=n, cliente_id=n))
    s.commit()
    s.add(
        db.CobroT(
            id=n, sesion_id=n, participante_id=n, monto=monto, propina=propina, metodo="efectivo",
            estado="PAGADO", idempotency_key=f"k{n}", pagado_en=when, creado_por_personal_id=por,
        )
    )
    s.commit()
    s.add(db.MovimientoT(cobro_id=n, tipo="cobro_pagado", monto=monto + propina, actor="pey"))
    s.commit()


def test_question_maps_to_whitelisted_query(session):
    pay(session, 1, 10000, NOON)
    pay(session, 2, 4000, NOON - timedelta(days=3))
    ai = ScriptedAI({"consulta": "comparar_dias", "fecha": "2026-12-14", "fecha_b": "2026-12-11"})
    texto = consultas.responder(session, ai, DUENO, "¿qué vendí hoy vs el viernes?", NOON)
    assert "$100.00" in texto and "$40.00" in texto
    assert ai.prompts, "the LLM was asked to map the question"
    # a name outside the whitelist is refused by the schema, never executed
    with pytest.raises(ValueError):
        consultas.Consulta.model_validate({"consulta": "DROP TABLE cobro"})
    assert set(consultas.CONSULTAS) == {
        "ventas_rango", "comparar_dias", "propinas_por_persona", "top_productos", "preparar_dia",
    }


def test_query_is_filtered_by_negocio(session):
    pay(session, 1, 10000, NOON, lugar=1)
    pay(session, 2, 99900, NOON, lugar=2)  # another business, same day
    ai = ScriptedAI({"consulta": "ventas_rango", "fecha": "2026-12-14", "fecha_b": "2026-12-14"})
    texto = consultas.responder(session, ai, DUENO, "ventas de hoy", NOON)
    assert "$100.00" in texto
    assert "999.00" not in texto


def test_unsupported_question_lists_supported(session):
    ai = ScriptedAI({"consulta": "no_soportada"})
    texto = consultas.responder(session, ai, DUENO, "¿quién ganará el mundial?", NOON)
    assert "ventas" in texto.lower() and "propinas" in texto.lower() and "preparar" in texto.lower()


def test_customer_number_cannot_ask(session):
    pay(session, 1, 10000, NOON)
    ai = ScriptedAI({"consulta": "ventas_rango", "fecha": "2026-12-14", "fecha_b": "2026-12-14"})
    assert consultas.responder(session, ai, CLIENTE, "ventas de hoy", NOON) is None
    assert ai.prompts == [], "no LLM call and no data for a non-staff number"
