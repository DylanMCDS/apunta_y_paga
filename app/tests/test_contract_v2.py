"""Contract tests for APY-035 (data contract v2): tables, states, audit trail, fixtures."""

import json
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlmodel import Session, create_engine, select
from sqlmodel.pool import StaticPool

from app import db
from app.fixtures.v2 import FIXTURE_SCHEMAS_V2
from app.schemas import v2
from app.services import auditoria

FIXTURES_V2 = Path(__file__).resolve().parents[1] / "fixtures" / "v2"

NEW_TABLES = {
    "personal",
    "cliente_negocio",
    "seccion_menu",
    "variante",
    "modificador",
    "historial_precio",
    "pedido",
    "pedido_item",
    "alerta",
    "auditoria",
}

NEW_COLUMNS = {
    "cliente": {"nombre_opcional", "acepta_whatsapp"},
    "sesion": {"anfitrion_cliente_id", "cuenta_pedida_en", "pagada_en", "cerrada_en"},
    "participante": {"estado", "aprobado_por"},
    "lugar": {"tipo", "radio", "activo"},
    "producto": {
        "seccion_id", "descripcion", "etiquetas_confirmadas", "etiquetas_sugeridas",
        "alergenos_declarados", "destacado_casa", "nuevo_hasta", "requiere_confirmacion",
        "foto_url", "activo", "horario_desde", "horario_hasta", "precio_a_confirmar",
        "vigente_hasta",
    },
    "cargo": {
        "pedido_id", "variante_id", "modificadores", "creado_por_personal_id",
        "cancelado_en", "motivo_cancelacion",
    },
    "cobro": {"expira_en", "pagado_en", "reemplaza_a_cobro_id", "creado_por_personal_id"},
}


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    db.init_db(eng)
    return eng


def test_new_tables_are_created_by_init_db(engine):
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    assert NEW_TABLES <= tables
    for table, cols in NEW_COLUMNS.items():
        have = {c["name"] for c in insp.get_columns(table)}
        assert cols <= have, (table, cols - have)
    personal = {c["name"] for c in insp.get_columns("personal")}
    assert {"negocio_id", "nombre", "telefono", "rol", "pin_hash", "activo"} <= personal
    cn = {c["name"] for c in insp.get_columns("cliente_negocio")}
    assert {"acepta_historial", "visitas", "ultima_visita", "datos_factura_cifrados"} <= cn


def test_idea_state_machines_include_every_state():
    assert {e.value for e in v2.SesionEstadoV2} >= {
        "ABIERTA", "CUENTA_PEDIDA", "COBRANDO", "PARCIAL", "EN_DISPUTA", "PAGADA", "CERRADA",
    }
    assert "DEVUELTO" in {e.value for e in v2.CobroEstadoV2}
    assert "terminal" in {e.value for e in v2.MetodoV2}
    assert {"devolucion", "ajuste"} <= {e.value for e in v2.MovimientoTipoV2}
    assert [e.value for e in v2.PedidoEstado] == [
        "BORRADOR", "PENDIENTE", "ACEPTADO", "RECHAZADO", "MODIFICADO", "CANCELADO",
        "EN_PREPARACION", "ENTREGADO",
    ]
    assert [e.value for e in v2.ParticipanteEstado] == [
        "pendiente", "activo", "inactivo", "rechazado", "removido",
    ]
    assert [e.value for e in v2.RolPersonal] == ["dueño", "encargado", "operador"]
    # every declared state has a row in its transition table, and targets are known states
    for enum_cls, table in (
        (v2.SesionEstadoV2, v2.SESION_V2),
        (v2.CobroEstadoV2, v2.COBRO_V2),
        (v2.PedidoEstado, v2.PEDIDO),
    ):
        names = {e.value for e in enum_cls}
        assert set(table) == names
        assert all(targets <= names for targets in table.values())
    assert v2.transition_pedido("BORRADOR", "PENDIENTE") == "PENDIENTE"
    assert v2.transition_pedido("PENDIENTE", "ACEPTADO") == "ACEPTADO"
    assert v2.transition_pedido("ACEPTADO", "EN_PREPARACION") == "EN_PREPARACION"
    assert v2.transition_pedido("EN_PREPARACION", "ENTREGADO") == "ENTREGADO"
    with pytest.raises(v2.InvalidTransition):
        v2.transition_pedido("ENTREGADO", "PENDIENTE")
    with pytest.raises(v2.InvalidTransition):
        v2.transition_pedido("BORRADOR", "ENTREGADO")


def test_participante_defaults_to_activo_so_old_rows_still_charge(engine):
    with Session(engine) as s:
        neg = db.NegocioT(nombre="N", giro="restaurante")
        s.add(neg)
        s.commit()
        lug = db.LugarT(negocio_id=neg.id, nombre="Mesa 1", plano_x=0, plano_y=0)
        cli = db.ClienteT(telefono_e164="+525500000000")
        s.add(lug)
        s.add(cli)
        s.commit()
        ses = db.SesionT(lugar_id=lug.id)
        s.add(ses)
        s.commit()
        part = db.ParticipanteT(sesion_id=ses.id, cliente_id=cli.id)
        s.add(part)
        s.commit()
        s.refresh(part)
        assert part.estado == v2.ParticipanteEstado.ACTIVO.value == "activo"
        assert part.aprobado_por is None
        # the existing charge path selects active participants by this exact value
        activos = s.exec(
            select(db.ParticipanteT).where(db.ParticipanteT.estado == "activo")
        ).all()
        assert [p.id for p in activos] == [part.id]


def test_auditoria_is_append_only(engine):
    with Session(engine) as s:
        auditoria.registrar(s, 1, "Dylan", "pedido.aceptar", {"pedido_id": 7})
        auditoria.registrar(s, 1, "sistema", "sesion.cerrar", {})
        s.commit()
        rows = s.exec(select(db.AuditoriaT).order_by(db.AuditoriaT.id)).all()
        assert [r.accion for r in rows] == ["pedido.aceptar", "sesion.cerrar"]
        assert rows[0].actor == "Dylan"
        assert rows[0].detalle == {"pedido_id": 7}
        assert rows[0].creado_en is not None
        rows[0].accion = "otra"
        with pytest.raises(ValueError):
            s.commit()
        s.rollback()
        s.delete(s.exec(select(db.AuditoriaT)).first())
        with pytest.raises(ValueError):
            s.commit()


def _has_float(value) -> bool:
    if isinstance(value, float):
        return True
    if isinstance(value, dict):
        return any(_has_float(v) for v in value.values())
    if isinstance(value, list):
        return any(_has_float(v) for v in value)
    return False


def test_v2_fixtures_validate_against_schemas():
    names = {p.stem for p in FIXTURES_V2.glob("*.json")}
    assert names == set(FIXTURE_SCHEMAS_V2) == {"pedido", "alerta", "personal"}
    for name, schema in FIXTURE_SCHEMAS_V2.items():
        data = json.loads((FIXTURES_V2 / f"{name}.json").read_text())
        assert data["demo_data"] is True, name
        assert not _has_float(data), f"{name}: money must be integer cents"
        schema.model_validate(data)


def test_init_db_adds_v2_columns_to_a_pre_v2_sqlite_file():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    with eng.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE lugar (id INTEGER PRIMARY KEY, negocio_id INTEGER, nombre VARCHAR,"
            " plano_x INTEGER, plano_y INTEGER)"
        )
        conn.exec_driver_sql(
            "CREATE TABLE producto (id INTEGER PRIMARY KEY, negocio_id INTEGER, nombre VARCHAR,"
            " tipo VARCHAR, precio_base INTEGER, alias JSON, disponible BOOLEAN)"
        )
        conn.exec_driver_sql("INSERT INTO lugar VALUES (1, 1, 'Mesa 4', 1, 1)")
        conn.exec_driver_sql("INSERT INTO producto VALUES (1, 1, 'Taco', 'plato', 9200, '[]', 1)")
    db.init_db(eng)
    db.init_db(eng)  # idempotent
    insp = inspect(eng)
    assert NEW_COLUMNS["lugar"] <= {c["name"] for c in insp.get_columns("lugar")}
    assert NEW_COLUMNS["producto"] <= {c["name"] for c in insp.get_columns("producto")}
    with Session(eng) as s:
        lugar = s.get(db.LugarT, 1)
        assert lugar.nombre == "Mesa 4" and lugar.tipo is None and lugar.activo is True
        prod = s.get(db.ProductoT, 1)
        assert prod.activo is True and prod.destacado_casa is False
        assert prod.etiquetas_confirmadas == []
