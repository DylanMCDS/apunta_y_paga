"""Data contract v2 (idea §13, §14). Additive: the v1 enums in `app.schemas` stay as they are
(pinned by test_contract); v2 consumers import the widened enums from here.

Participante states are lowercase on purpose: every stored row and every charge query uses "activo".
"""

import enum
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas import Cents, Fixture, Schema
from app.services.states import InvalidTransition

__all__ = ["InvalidTransition"]


class SesionEstadoV2(str, enum.Enum):
    ABIERTA = "ABIERTA"
    CUENTA_PEDIDA = "CUENTA_PEDIDA"
    COBRANDO = "COBRANDO"
    PARCIAL = "PARCIAL"
    EN_DISPUTA = "EN_DISPUTA"
    PAGADA = "PAGADA"
    CERRADA = "CERRADA"


class CobroEstadoV2(str, enum.Enum):
    CREADO = "CREADO"
    ENVIADO = "ENVIADO"
    PAGADO = "PAGADO"
    RECHAZADO = "RECHAZADO"
    EXPIRADO = "EXPIRADO"
    ERROR = "ERROR"
    CANCELADO = "CANCELADO"
    DEVUELTO = "DEVUELTO"


class MetodoV2(str, enum.Enum):
    codi_push = "codi_push"
    codi_qr = "codi_qr"
    link = "link"
    efectivo = "efectivo"
    terminal = "terminal"


class MovimientoTipoV2(str, enum.Enum):
    cargo = "cargo"
    cobro_creado = "cobro_creado"
    cobro_pagado = "cobro_pagado"
    cobro_fallido = "cobro_fallido"
    propina = "propina"
    reembolso = "reembolso"
    devolucion = "devolucion"
    ajuste = "ajuste"


class PedidoEstado(str, enum.Enum):
    BORRADOR = "BORRADOR"
    PENDIENTE = "PENDIENTE"
    ACEPTADO = "ACEPTADO"
    RECHAZADO = "RECHAZADO"
    MODIFICADO = "MODIFICADO"
    CANCELADO = "CANCELADO"
    EN_PREPARACION = "EN_PREPARACION"
    ENTREGADO = "ENTREGADO"


class ParticipanteEstado(str, enum.Enum):
    PENDIENTE = "pendiente"
    ACTIVO = "activo"
    INACTIVO = "inactivo"
    RECHAZADO = "rechazado"
    REMOVIDO = "removido"


class RolPersonal(str, enum.Enum):
    dueno = "dueño"
    encargado = "encargado"
    operador = "operador"


# Transition tables. SESION_V2 / COBRO_V2 extend app.services.states (same edges plus the new
# states); the EN_DISPUTA and DEVUELTO edges are the v2 reading of idea §14 [to validate].
SESION_V2: dict[str, set[str]] = {
    "ABIERTA": {"CUENTA_PEDIDA"},
    "CUENTA_PEDIDA": {"COBRANDO"},
    "COBRANDO": {"PARCIAL", "PAGADA", "EN_DISPUTA"},
    "PARCIAL": {"PAGADA", "EN_DISPUTA"},
    "EN_DISPUTA": {"COBRANDO", "PARCIAL", "PAGADA"},
    "PAGADA": {"CERRADA"},
    "CERRADA": set(),
}

COBRO_V2: dict[str, set[str]] = {
    "CREADO": {"ENVIADO"},
    "ENVIADO": {"PAGADO", "RECHAZADO", "EXPIRADO", "ERROR", "CANCELADO"},
    "PAGADO": {"DEVUELTO"},
    "RECHAZADO": set(),
    "EXPIRADO": set(),
    "ERROR": set(),
    "CANCELADO": set(),
    "DEVUELTO": set(),
}

PEDIDO: dict[str, set[str]] = {
    "BORRADOR": {"PENDIENTE", "CANCELADO"},
    "PENDIENTE": {"ACEPTADO", "RECHAZADO", "MODIFICADO", "CANCELADO"},
    "MODIFICADO": {"ACEPTADO", "RECHAZADO", "CANCELADO"},
    "ACEPTADO": {"EN_PREPARACION", "CANCELADO"},
    "EN_PREPARACION": {"ENTREGADO", "CANCELADO"},
    "RECHAZADO": set(),
    "CANCELADO": set(),
    "ENTREGADO": set(),
}


def transition_pedido(current: str, new: str) -> str:
    if current not in PEDIDO or new not in PEDIDO[current]:
        raise InvalidTransition(f"pedido: {current} -> {new}")
    return new


# --- fixtures (all `demo_data: true`) ---------------------------------------


class PedidoItem(Schema):
    producto_id: int
    variante_id: int | None = None
    cantidad: int
    modificadores: list[int] = Field(default_factory=list)
    nota: str | None = None


class PedidoFixture(Fixture):
    id: int
    sesion_id: int
    participante_id: int | None = None
    estado: PedidoEstado
    items: list[PedidoItem]
    total_cents: Cents
    creado_en: datetime


class AlertaFixture(Fixture):
    id: int
    negocio_id: int
    sesion_id: int | None = None
    tipo: Literal["llamar_mesero", "pidio_cuenta_sin_pagar"]
    creada_en: datetime
    atendida_en: datetime | None = None


class PersonalFixture(Fixture):
    id: int
    negocio_id: int
    nombre: str
    rol: RolPersonal
    activo: bool = True
