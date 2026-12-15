"""SQLModel tables for IDEA.md §6. Money is integer cents. `movimiento` is append-only."""

import json
from datetime import UTC, datetime

from sqlalchemy import event, inspect
from sqlmodel import JSON, Column, Field, SQLModel, create_engine

from app.config import get_settings


class NegocioT(SQLModel, table=True):
    __tablename__ = "negocio"
    id: int | None = Field(default=None, primary_key=True)
    nombre: str
    giro: str
    config_json: dict = Field(default_factory=dict, sa_column=Column(JSON))
    pey_key_enc: str | None = None  # encrypted, server-only
    webhook_secret_enc: str | None = None  # encrypted, server-only


class LugarT(SQLModel, table=True):
    __tablename__ = "lugar"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    nombre: str
    plano_x: int
    plano_y: int
    tipo: str | None = None  # mesa | barra | zona ... (APY-060)
    radio: int | None = None
    activo: bool = True


class LetreroT(SQLModel, table=True):
    __tablename__ = "letrero"
    qr_token: str = Field(primary_key=True)
    lugar_id: int = Field(foreign_key="lugar.id", index=True)
    marker_id: int
    revocado_en: datetime | None = None


class ClienteT(SQLModel, table=True):
    __tablename__ = "cliente"
    id: int | None = Field(default=None, primary_key=True)
    telefono_e164: str = Field(unique=True)
    nombre_opcional: str | None = None
    verificado_en: datetime | None = None  # set once the phone passed the OTP (APY-010); APY-015 reads it
    acepta_whatsapp: bool | None = None


class SesionT(SQLModel, table=True):
    __tablename__ = "sesion"
    id: int | None = Field(default=None, primary_key=True)
    lugar_id: int = Field(foreign_key="lugar.id", index=True)
    estado: str = "ABIERTA"
    modo_division: str = "partes_iguales"
    propina_pct: int = 0
    abierta_en: datetime | None = None  # when the table session was opened (UTC, naive); APY-015 same-day check
    anfitrion_cliente_id: int | None = Field(default=None, foreign_key="cliente.id")
    cuenta_pedida_en: datetime | None = None
    pagada_en: datetime | None = None
    cerrada_en: datetime | None = None


class ParticipanteT(SQLModel, table=True):
    __tablename__ = "participante"
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    cliente_id: int = Field(foreign_key="cliente.id")
    # pendiente|activo|inactivo|rechazado|removido; lowercase "activo" is what existing rows and charges use
    estado: str = "activo"
    aprobado_por: int | None = None  # cliente_id of the host who approved (APY-049)


class ProductoT(SQLModel, table=True):
    __tablename__ = "producto"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    nombre: str
    tipo: str
    precio_base: int
    alias: list = Field(default_factory=list, sa_column=Column(JSON))
    disponible: bool = True
    seccion_id: int | None = Field(default=None, foreign_key="seccion_menu.id")
    descripcion: str | None = None
    etiquetas_confirmadas: list = Field(default_factory=list, sa_column=Column(JSON))
    etiquetas_sugeridas: list = Field(default_factory=list, sa_column=Column(JSON))
    alergenos_declarados: list = Field(default_factory=list, sa_column=Column(JSON))
    destacado_casa: bool = False
    nuevo_hasta: datetime | None = None
    requiere_confirmacion: bool = False
    foto_url: str | None = None
    activo: bool = True
    horario_desde: str | None = None  # "HH:MM"
    horario_hasta: str | None = None
    precio_a_confirmar: bool = False
    vigente_hasta: datetime | None = None


class CargoT(SQLModel, table=True):
    __tablename__ = "cargo"
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    producto_id: int = Field(foreign_key="producto.id")
    cantidad: int
    precio_unitario_congelado: int
    asignado_a: list = Field(default_factory=list, sa_column=Column(JSON))
    pedido_id: int | None = Field(default=None, foreign_key="pedido.id")
    variante_id: int | None = Field(default=None, foreign_key="variante.id")
    modificadores: list = Field(default_factory=list, sa_column=Column(JSON))
    creado_por_personal_id: int | None = Field(default=None, foreign_key="personal.id")
    cancelado_en: datetime | None = None
    motivo_cancelacion: str | None = None


class CobroT(SQLModel, table=True):
    __tablename__ = "cobro"
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    participante_id: int = Field(foreign_key="participante.id")
    monto: int
    propina: int = 0
    metodo: str
    estado: str = "CREADO"
    pey_referencia: str | None = Field(default=None, index=True)
    idempotency_key: str = Field(unique=True)
    enviado_en: datetime | None = Field(default_factory=lambda: datetime.now(UTC))  # APY-017 age
    expira_en: datetime | None = None
    pagado_en: datetime | None = None
    reemplaza_a_cobro_id: int | None = Field(default=None, foreign_key="cobro.id")
    creado_por_personal_id: int | None = Field(default=None, foreign_key="personal.id")
    # APY-123: hosted pey link of a link cobro, durable across restarts. exclude=True keeps it out
    # of model_dump(), so no Cobro response leaks it (GET /cobros/{id}/link is the authorized way).
    link_url: str | None = Field(default=None, exclude=True)


class EventoPeyT(SQLModel, table=True):
    __tablename__ = "evento_pey"
    id: int | None = Field(default=None, primary_key=True)
    pey_event_id: str = Field(unique=True, index=True)
    tipo: str
    payload_json: dict = Field(default_factory=dict, sa_column=Column(JSON))
    firma_valida: bool = False


class MovimientoT(SQLModel, table=True):
    __tablename__ = "movimiento"
    id: int | None = Field(default=None, primary_key=True)
    cobro_id: int = Field(foreign_key="cobro.id", index=True)
    tipo: str
    monto: int
    actor: str


class PersonalT(SQLModel, table=True):
    __tablename__ = "personal"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    nombre: str
    telefono: str | None = None
    rol: str = "operador"  # dueño | encargado | operador
    pin_hash: str | None = None  # server-only
    activo: bool = True


class ClienteNegocioT(SQLModel, table=True):
    __tablename__ = "cliente_negocio"
    id: int | None = Field(default=None, primary_key=True)
    cliente_id: int = Field(foreign_key="cliente.id", index=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    acepta_historial: bool = False
    visitas: int = 0
    ultima_visita: datetime | None = None
    datos_factura_cifrados: str | None = None  # encrypted, server-only


class NotificacionT(SQLModel, table=True):
    """APY-074: one ticket sent per cobro (unique cobro_id = idempotent) and its rating."""

    __tablename__ = "notificacion"
    id: int | None = Field(default=None, primary_key=True)
    cobro_id: int = Field(foreign_key="cobro.id", unique=True)
    cliente_id: int = Field(foreign_key="cliente.id", index=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    canal: str = "whatsapp"
    calificada: bool = False
    enviada_en: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ResenaT(SQLModel, table=True):
    """APY-074: a 1-3 star comment, private to the owner."""

    __tablename__ = "resena"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    cliente_id: int = Field(foreign_key="cliente.id")
    estrellas: int
    comentario: str | None = None
    creada_en: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SeccionMenuT(SQLModel, table=True):
    __tablename__ = "seccion_menu"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    nombre: str
    orden: int = 0


class VarianteT(SQLModel, table=True):
    __tablename__ = "variante"
    id: int | None = Field(default=None, primary_key=True)
    producto_id: int = Field(foreign_key="producto.id", index=True)
    nombre: str
    precio_cents: int | None = None  # None = same as producto.precio_base


class ModificadorT(SQLModel, table=True):
    __tablename__ = "modificador"
    id: int | None = Field(default=None, primary_key=True)
    producto_id: int = Field(foreign_key="producto.id", index=True)
    nombre: str
    precio_extra_cents: int = 0


class HistorialPrecioT(SQLModel, table=True):
    __tablename__ = "historial_precio"
    id: int | None = Field(default=None, primary_key=True)
    producto_id: int = Field(foreign_key="producto.id", index=True)
    precio_anterior: int
    precio_nuevo: int
    cambiado_en: datetime = Field(default_factory=lambda: datetime.now(UTC))
    cambiado_por_personal_id: int | None = Field(default=None, foreign_key="personal.id")


class PedidoT(SQLModel, table=True):
    __tablename__ = "pedido"
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    participante_id: int | None = Field(default=None, foreign_key="participante.id")
    estado: str = "BORRADOR"
    nota: str | None = None
    creado_en: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PedidoItemT(SQLModel, table=True):
    __tablename__ = "pedido_item"
    id: int | None = Field(default=None, primary_key=True)
    pedido_id: int = Field(foreign_key="pedido.id", index=True)
    producto_id: int = Field(foreign_key="producto.id")
    variante_id: int | None = Field(default=None, foreign_key="variante.id")
    cantidad: int = 1
    modificadores: list = Field(default_factory=list, sa_column=Column(JSON))
    nota: str | None = None


class AlertaT(SQLModel, table=True):
    __tablename__ = "alerta"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    sesion_id: int | None = Field(default=None, foreign_key="sesion.id")
    tipo: str  # llamar_mesero | pidio_cuenta_sin_pagar ...
    creada_en: datetime = Field(default_factory=lambda: datetime.now(UTC))
    atendida_en: datetime | None = None
    atendida_por_personal_id: int | None = Field(default=None, foreign_key="personal.id")


class AuditoriaT(SQLModel, table=True):
    """Append-only trail of staff and system actions (idea §16.2)."""

    __tablename__ = "auditoria"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(index=True)
    actor: str
    accion: str
    detalle: dict = Field(default_factory=dict, sa_column=Column(JSON))
    creado_en: datetime = Field(default_factory=lambda: datetime.now(UTC))


@event.listens_for(MovimientoT, "before_update")
@event.listens_for(MovimientoT, "before_delete")
def _ledger_is_append_only(*_):
    raise ValueError("movimiento is append-only")


@event.listens_for(AuditoriaT, "before_update")
@event.listens_for(AuditoriaT, "before_delete")
def _auditoria_is_append_only(*_):
    raise ValueError("auditoria is append-only")


def get_engine():
    return create_engine(get_settings().database_url)


def _sql_default(column) -> str:
    """DEFAULT clause so rows that predate a column read as the model default, not NULL."""
    default = column.default
    if default is None:
        # list fields use default_factory (no column default): old rows read as an empty list
        return " DEFAULT '[]'" if isinstance(column.type, JSON) else ""
    value = default.arg(None) if default.is_callable else default.arg
    if isinstance(value, bool):
        return f" DEFAULT {int(value)}"
    if isinstance(value, int | float):
        return f" DEFAULT {value}"
    if isinstance(value, str):
        return " DEFAULT '" + value.replace("'", "''") + "'"
    if isinstance(value, list | dict):
        return " DEFAULT '" + json.dumps(value) + "'"
    return ""


def _add_missing_columns(engine) -> None:
    """create_all never alters a table: add the v2 columns to databases created before them.
    Columns are added nullable (SQLite cannot add NOT NULL without a rewrite); idempotent."""
    insp = inspect(engine)
    existing = set(insp.get_table_names())
    with engine.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            if table.name not in existing:
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for column in table.columns:
                if column.name in have:
                    continue
                ddl = column.type.compile(dialect=engine.dialect)
                conn.exec_driver_sql(
                    f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {ddl}'
                    f"{_sql_default(column)}"
                )


def init_db(engine=None) -> None:
    engine = engine or get_engine()
    SQLModel.metadata.create_all(engine)
    _add_missing_columns(engine)
