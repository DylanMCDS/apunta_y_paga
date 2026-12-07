"""SQLModel tables for IDEA.md §6. Money is integer cents. `movimiento` is append-only."""

from datetime import UTC, datetime

from sqlalchemy import event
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


class SesionT(SQLModel, table=True):
    __tablename__ = "sesion"
    id: int | None = Field(default=None, primary_key=True)
    lugar_id: int = Field(foreign_key="lugar.id", index=True)
    estado: str = "ABIERTA"
    modo_division: str = "partes_iguales"
    propina_pct: int = 0
    abierta_en: datetime | None = None  # when the table session was opened (UTC, naive); APY-015 same-day check


class ParticipanteT(SQLModel, table=True):
    __tablename__ = "participante"
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    cliente_id: int = Field(foreign_key="cliente.id")
    estado: str = "activo"


class ProductoT(SQLModel, table=True):
    __tablename__ = "producto"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    nombre: str
    tipo: str
    precio_base: int
    alias: list = Field(default_factory=list, sa_column=Column(JSON))
    disponible: bool = True


class CargoT(SQLModel, table=True):
    __tablename__ = "cargo"
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    producto_id: int = Field(foreign_key="producto.id")
    cantidad: int
    precio_unitario_congelado: int
    asignado_a: list = Field(default_factory=list, sa_column=Column(JSON))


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


@event.listens_for(MovimientoT, "before_update")
@event.listens_for(MovimientoT, "before_delete")
def _ledger_is_append_only(*_):
    raise ValueError("movimiento is append-only")


def get_engine():
    return create_engine(get_settings().database_url)


def init_db(engine=None) -> None:
    SQLModel.metadata.create_all(engine or get_engine())
