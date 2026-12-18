"""APY-096: prepago de bar (negocio.config_json["modo_prepago"]).

Rules (idea §3 v4, §11 bar, §17):
- A pedido or cargo is accepted only when its cobro is PAGADO, or when an open tab covers it.
- A PAGADO deposit cobro opens one tab per sesion. The limit is that cobro's monto, read from the
  ledger; it is never stored as a mutable counter.
- Consumption is the sum of `movimiento_prepago` rows (append-only, tipo "cargo"). Reaching or
  exceeding the limit blocks new cargos and raises one open AlertaT ("limite_tab_prepago").
- Closing the tab refunds what is left of the deposit through devoluciones.refund (a MovimientoT
  "devolucion" on the deposit cobro). Consumption above the deposit is reported as saldo_a_cobrar.

Integration points outside this module (not wired here): cargos/pedidos acceptance should call
`puede_aceptar` and `registrar_cargo_en_tab`; session close should call `cerrar_tab`.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func
from sqlmodel import Field, Session, SQLModel, select

from app import db
from app.services import alertas, auditoria, devoluciones

ALERTA_LIMITE = "limite_tab_prepago"
ACTOR_ALERTA = "prepago"


class PrepagoRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class Decision:
    ok: bool
    estado: str  # aceptable | espera_pago | limite_alcanzado | tab_cerrado
    motivo: str


class TabPrepagoT(SQLModel, table=True):
    __tablename__ = "tab_prepago"
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", unique=True)
    deposito_cobro_id: int = Field(foreign_key="cobro.id", unique=True)
    abierta_en: datetime | None = None
    cerrada_en: datetime | None = None


class MovimientoPrepagoT(SQLModel, table=True):
    """Append-only consumption ledger of a tab. Never updated or deleted."""

    __tablename__ = "movimiento_prepago"
    id: int | None = Field(default=None, primary_key=True)
    tab_id: int = Field(foreign_key="tab_prepago.id", index=True)
    tipo: str  # cargo
    monto: int
    actor: str
    creado_en: datetime | None = None


def modo_prepago_activo(negocio: db.NegocioT) -> bool:
    return (negocio.config_json or {}).get("modo_prepago") is True


def _sesion_del_negocio(session: Session, negocio_id: int, sesion_id: int) -> db.SesionT:
    sesion = session.exec(
        select(db.SesionT)
        .join(db.LugarT, db.LugarT.id == db.SesionT.lugar_id)
        .where(db.SesionT.id == sesion_id, db.LugarT.negocio_id == negocio_id)
    ).one_or_none()
    if sesion is None:
        raise PrepagoRefused(404, "sesión no encontrada")
    return sesion


def _negocio(session: Session, negocio_id: int) -> db.NegocioT:
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is None:
        raise PrepagoRefused(404, "negocio no encontrado")
    return negocio


def _tab(session: Session, sesion_id: int) -> TabPrepagoT | None:
    return session.exec(select(TabPrepagoT).where(TabPrepagoT.sesion_id == sesion_id)).first()


def _consumido(session: Session, tab: TabPrepagoT) -> int:
    return int(
        session.exec(
            select(func.coalesce(func.sum(MovimientoPrepagoT.monto), 0)).where(
                MovimientoPrepagoT.tab_id == tab.id, MovimientoPrepagoT.tipo == "cargo"
            )
        ).one()
    )


def _limite(session: Session, tab: TabPrepagoT) -> int:
    return session.get(db.CobroT, tab.deposito_cobro_id).monto


def _alertar_limite(session: Session, sesion: db.SesionT, now: datetime) -> None:
    """One open alert per tab, however many attempts hit the limit (staff is not flooded)."""
    if alertas._open_alert(session, sesion.id, ALERTA_LIMITE, pending_only=True) is not None:
        return
    lugar = session.get(db.LugarT, sesion.lugar_id)
    alertas._raise(session, sesion, lugar, ALERTA_LIMITE, now, "tab prepago al límite", ACTOR_ALERTA)


def fijar_modo(session: Session, negocio_id: int, activo: bool, actor: str) -> bool:
    negocio = _negocio(session, negocio_id)
    config = dict(negocio.config_json or {})
    config["modo_prepago"] = bool(activo)
    negocio.config_json = config
    session.add(negocio)
    auditoria.registrar(session, negocio_id, actor, "prepago.modo", {"activo": bool(activo)})
    session.commit()
    return bool(activo)


def abrir_tab(
    session: Session, negocio_id: int, sesion_id: int, cobro_id: int, actor: str, now: datetime
) -> TabPrepagoT:
    sesion = _sesion_del_negocio(session, negocio_id, sesion_id)
    if not modo_prepago_activo(_negocio(session, negocio_id)):
        raise PrepagoRefused(409, "modo_prepago desactivado")
    if sesion.estado != "ABIERTA":
        raise PrepagoRefused(409, "la sesión ya no admite tab")
    if _tab(session, sesion_id) is not None:
        raise PrepagoRefused(409, "la sesión ya tiene tab")
    cobro = session.get(db.CobroT, cobro_id)
    if cobro is None or cobro.sesion_id != sesion_id:
        raise PrepagoRefused(404, "depósito no encontrado")
    if cobro.estado != "PAGADO":
        raise PrepagoRefused(409, "el depósito debe estar pagado")
    if cobro.monto <= 0:
        raise PrepagoRefused(422, "el depósito debe ser mayor a cero")
    if session.exec(select(TabPrepagoT).where(TabPrepagoT.deposito_cobro_id == cobro_id)).first():
        raise PrepagoRefused(409, "el depósito ya abrió un tab")
    tab = TabPrepagoT(sesion_id=sesion_id, deposito_cobro_id=cobro_id, abierta_en=now)
    session.add(tab)
    session.flush()
    auditoria.registrar(
        session, negocio_id, actor, "prepago.tab_abierto",
        {"sesion_id": sesion_id, "deposito_cobro_id": cobro_id, "limite": cobro.monto},
    )
    session.commit()
    return tab


def estado_tab(session: Session, negocio_id: int, sesion_id: int) -> dict:
    _sesion_del_negocio(session, negocio_id, sesion_id)
    tab = _tab(session, sesion_id)
    if tab is None:
        raise PrepagoRefused(404, "la sesión no tiene tab")
    limite = _limite(session, tab)
    consumido = _consumido(session, tab)
    return {
        "limite": limite,
        "consumido": consumido,
        "restante": limite - consumido,
        "cerrado": tab.cerrada_en is not None,
    }


def puede_aceptar(
    session: Session, negocio_id: int, sesion_id: int, monto: int, cobro_id: int | None = None
) -> Decision:
    """Read-only gate for a pedido or cargo of `monto` cents. Callers act on the decision."""
    _sesion_del_negocio(session, negocio_id, sesion_id)
    if not modo_prepago_activo(_negocio(session, negocio_id)):
        return Decision(ok=True, estado="aceptable", motivo="sin modo_prepago")
    tab = _tab(session, sesion_id)
    if tab is not None:
        if tab.cerrada_en is not None:
            return Decision(ok=False, estado="tab_cerrado", motivo="el tab ya está cerrado")
        restante = _limite(session, tab) - _consumido(session, tab)
        if monto > restante:
            return Decision(ok=False, estado="limite_alcanzado", motivo=f"quedan {restante} en el tab")
        return Decision(ok=True, estado="aceptable", motivo="cubierto por el depósito")
    if cobro_id is None:
        return Decision(ok=False, estado="espera_pago", motivo="falta el cobro del pedido")
    cobro = session.get(db.CobroT, cobro_id)
    if cobro is None or cobro.sesion_id != sesion_id or cobro.estado != "PAGADO":
        return Decision(ok=False, estado="espera_pago", motivo="el cobro no está pagado")
    if cobro.monto + cobro.propina < monto:
        return Decision(ok=False, estado="espera_pago", motivo="el cobro no cubre el pedido")
    return Decision(ok=True, estado="aceptable", motivo="cobro pagado")


def registrar_cargo_en_tab(
    session: Session, negocio_id: int, sesion_id: int, monto: int, actor: str, now: datetime
) -> int:
    """Append a cargo to the tab; returns the remaining balance in cents. Refused at the limit."""
    if monto <= 0:
        raise PrepagoRefused(422, "el monto debe ser mayor a cero")
    sesion = _sesion_del_negocio(session, negocio_id, sesion_id)
    tab = _tab(session, sesion_id)
    if tab is None:
        raise PrepagoRefused(409, "la sesión no tiene tab")
    if tab.cerrada_en is not None:
        raise PrepagoRefused(409, "el tab ya está cerrado")
    limite = _limite(session, tab)
    consumido = _consumido(session, tab)
    if consumido + monto > limite:
        _alertar_limite(session, sesion, now)
        session.commit()
        raise PrepagoRefused(409, "límite del tab alcanzado")
    session.add(
        MovimientoPrepagoT(tab_id=tab.id, tipo="cargo", monto=monto, actor=actor, creado_en=now)
    )
    restante = limite - consumido - monto
    if restante == 0:
        _alertar_limite(session, sesion, now)
    session.commit()
    return restante


def cerrar_tab(
    session: Session, negocio_id: int, sesion_id: int, personal_id: int, now: datetime
) -> dict:
    """Close the tab; the rest of the deposit is refunded. Consumption above it is saldo_a_cobrar."""
    _sesion_del_negocio(session, negocio_id, sesion_id)
    tab = _tab(session, sesion_id)
    if tab is None:
        raise PrepagoRefused(404, "la sesión no tiene tab")
    if tab.cerrada_en is not None:
        raise PrepagoRefused(409, "el tab ya está cerrado")
    limite = _limite(session, tab)
    consumido = _consumido(session, tab)
    devolucion = max(limite - consumido, 0)
    saldo = max(consumido - limite, 0)
    tab.cerrada_en = now
    session.add(tab)
    if devolucion > 0:
        # refund commits the session (tab closure included) and writes the devolucion movimiento.
        devoluciones.refund(
            session, tab.deposito_cobro_id, devolucion, negocio_id=negocio_id, personal_id=personal_id
        )
    else:
        auditoria.registrar(
            session, negocio_id, f"personal:{personal_id}", "prepago.tab_cerrado", {"sesion_id": sesion_id}
        )
        session.commit()
    return {
        "consumido": consumido,
        "deposito": limite,
        "devolucion": devolucion,
        "saldo_a_cobrar": saldo,
    }
