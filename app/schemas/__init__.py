"""API contract (IDEA.md §6). Money is integer cents everywhere; never float."""

import enum
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Cents = Annotated[int, Field(strict=True)]


class SesionEstado(str, enum.Enum):
    ABIERTA = "ABIERTA"
    CUENTA_PEDIDA = "CUENTA_PEDIDA"
    COBRANDO = "COBRANDO"
    PARCIAL = "PARCIAL"
    PAGADA = "PAGADA"
    CERRADA = "CERRADA"


class CobroEstado(str, enum.Enum):
    CREADO = "CREADO"
    ENVIADO = "ENVIADO"
    PAGADO = "PAGADO"
    RECHAZADO = "RECHAZADO"
    EXPIRADO = "EXPIRADO"
    ERROR = "ERROR"
    CANCELADO = "CANCELADO"


class Metodo(str, enum.Enum):
    codi_push = "codi_push"
    codi_qr = "codi_qr"
    link = "link"
    efectivo = "efectivo"


class ModoDivision(str, enum.Enum):
    partes_iguales = "partes_iguales"
    por_consumo = "por_consumo"
    monto = "monto"


class MovimientoTipo(str, enum.Enum):
    cargo = "cargo"
    cobro_creado = "cobro_creado"
    cobro_pagado = "cobro_pagado"
    cobro_fallido = "cobro_fallido"
    propina = "propina"
    reembolso = "reembolso"


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Fixture(Schema):
    demo_data: Literal[True]


# --- entities (one per IDEA.md §6 row) -------------------------------------


class Negocio(Schema):
    id: int
    nombre: str
    giro: str
    config_json: dict = {}


class Lugar(Schema):
    id: int
    nombre: str
    plano_x: int
    plano_y: int


class Letrero(Schema):
    qr_token: str
    marker_id: int
    lugar_id: int
    revocado_en: datetime | None = None


class Cliente(Schema):
    id: int
    telefono_e164: str
    nombre_opcional: str | None = None


class Participante(Schema):
    id: int
    sesion_id: int
    cliente_id: int
    estado: str


class Producto(Schema):
    id: int
    nombre: str
    tipo: str
    precio_base: Cents
    alias: list[str] = []
    disponible: bool = True


class Cargo(Schema):
    id: int
    sesion_id: int
    producto_id: int
    cantidad: int
    precio_unitario_congelado: Cents
    asignado_a: list[int] = []


class Cobro(Schema):
    id: int
    sesion_id: int
    participante_id: int
    monto: Cents
    propina: Cents
    metodo: Metodo
    estado: CobroEstado
    pey_referencia: str | None = None
    idempotency_key: str
    enviado_en: datetime | None = None  # APY-017: when pey was asked; reconciliation age
    # APY-035 (v2, all optional): expiry, paid time, the cobro this one re-issues, who created it
    expira_en: datetime | None = None
    pagado_en: datetime | None = None
    reemplaza_a_cobro_id: int | None = None
    creado_por_personal_id: int | None = None


class EventoPey(Schema):
    pey_event_id: str
    tipo: str
    payload_json: dict
    firma_valida: bool


class Movimiento(Schema):
    id: int
    cobro_id: int
    tipo: MovimientoTipo
    monto: Cents
    actor: str


class Sesion(Schema):
    id: int
    lugar_id: int
    estado: SesionEstado
    modo_division: ModoDivision
    propina_pct: int


# --- API responses (IDEA.md §4); each fixture adds `demo_data: true` -------


class MapaLugar(Schema):
    lugar_id: int
    nombre: str
    plano_x: int
    plano_y: int
    marker_id: int
    estado: SesionEstado | None = None
    sesion_id: int | None = None
    personas: list[str] = []
    total_cents: Cents = 0
    division: int | None = None


class MapaResponse(Fixture):
    negocio_id: int
    lugares: list[MapaLugar]


class MesaResponse(Fixture):
    """GET /l/{qr_token}: what the customer sees after scanning."""

    negocio: str
    lugar: str
    sesion_id: int
    estado: SesionEstado
    telefono_verificado: bool


class CuentaLinea(Schema):
    producto_id: int
    nombre: str
    cantidad: int
    precio_unitario_cents: Cents
    subtotal_cents: Cents


class CuentaResponse(Fixture):
    sesion_id: int
    estado: SesionEstado
    lineas: list[CuentaLinea]
    subtotal_cents: Cents
    propina_pct: int
    propina_cents: Cents
    total_cents: Cents
    modo_division: ModoDivision
    partes: list["CuentaParte"]


class CuentaParte(Schema):
    participante_id: int
    nombre: str
    monto_cents: Cents
    propina_cents: Cents


class CobroResponse(Fixture):
    """POST /sesiones/{id}/cobrar."""

    sesion_id: int
    estado: SesionEstado
    cobros: list[Cobro]
    qr_url: str | None = None
    link_url: str | None = None


class WebhookEvent(Fixture):
    """Body of POST /webhooks/pey/{negocio_id} (field names [To validate] vs docs.pey.mx)."""

    pey_event_id: str
    tipo: str
    referencia: str
    estado: CobroEstado
    monto_cents: Cents


class WsEvent(Schema):
    tipo: Literal[
        "mesa.actualizada", "cuenta.actualizada", "cobro.actualizado", "sesion.cerrada"
    ]
    topic: str
    sesion_id: int
    estado: str
    detalle: dict = {}


class WsEventsFixture(Fixture):
    eventos: list[WsEvent]
