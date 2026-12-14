"""Alerts for the staff (idea §6.4, §17): call the waiter, "se fueron sin pagar" signals and disputes.

Presence (open customer pages), last activity and the clock are in-process state, like the realtime hub:
a restart forgets them, so signals (b) and (c) only count what was seen since the server started.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlmodel import Session, select

from app import db
from app.services import auditoria, realtime

DEFAULTS = {"cuenta_pedida_min": 10, "paginas_cerradas_min": 5, "sin_actividad_min": 20, "limite_consumo": None}
ASKED = ("CUENTA_PEDIDA", "COBRANDO", "PARCIAL")
LIVE = ("ABIERTA", *ASKED)
RESOLUCIONES = ("cobrar", "condonar", "perdida")

_open: dict[int, int] = {}
_closed_at: dict[int, datetime] = {}
_activity: dict[int, datetime] = {}


class AlertaRefused(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def now_utc() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime | None) -> datetime | None:
    return value if value is None or value.tzinfo else value.replace(tzinfo=UTC)


def reset_presence() -> None:
    _open.clear()
    _closed_at.clear()
    _activity.clear()


def touch(sesion_id: int, now: datetime) -> None:
    _activity[sesion_id] = now


def presence_open(sesion_id: int, now: datetime) -> None:
    """A customer page connected to /ws/sesion/{id}."""
    _open[sesion_id] = _open.get(sesion_id, 0) + 1
    _closed_at.pop(sesion_id, None)
    touch(sesion_id, now)


def presence_close(sesion_id: int, now: datetime) -> None:
    _open[sesion_id] = max(_open.get(sesion_id, 0) - 1, 0)
    if _open[sesion_id] == 0:
        _closed_at[sesion_id] = now
    touch(sesion_id, now)


def config_of(negocio: db.NegocioT) -> dict:
    return {**DEFAULTS, **((negocio.config_json or {}).get("alertas") or {})}


def totals(session: Session, sesion: db.SesionT) -> tuple[int, int]:
    """(total with tip, outstanding balance) in cents; paid and ajuste movements reduce the balance."""
    cargos = session.exec(
        select(db.CargoT).where(db.CargoT.sesion_id == sesion.id, db.CargoT.cancelado_en.is_(None))
    )
    base = sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
    total = base + (base * sesion.propina_pct + 50) // 100
    settled = session.exec(
        select(db.MovimientoT.monto)
        .join(db.CobroT, db.CobroT.id == db.MovimientoT.cobro_id)
        .where(db.CobroT.sesion_id == sesion.id, db.MovimientoT.tipo.in_(("cobro_pagado", "ajuste")))
    )
    return total, total - sum(settled)


def _publish(negocio_id: int, alerta: db.AlertaT, estado: str, detalle: dict) -> None:
    topic = f"negocio:{negocio_id}"
    detalle = {"alerta_id": alerta.id, "tipo": alerta.tipo, **detalle}
    realtime.publish(
        topic,
        {"tipo": "alerta", "topic": topic, "sesion_id": alerta.sesion_id, "estado": estado, "detalle": detalle},
    )


def _raise(session: Session, sesion: db.SesionT, lugar: db.LugarT, tipo: str, now: datetime, motivo: str, actor: str):
    alerta = db.AlertaT(negocio_id=lugar.negocio_id, sesion_id=sesion.id, tipo=tipo, creada_en=now)
    session.add(alerta)
    session.flush()
    auditoria.registrar(session, lugar.negocio_id, actor, f"alerta.{tipo}", {"alerta_id": alerta.id, "motivo": motivo})
    session.commit()
    _publish(lugar.negocio_id, alerta, sesion.estado, {"motivo": motivo, "lugar": lugar.nombre})
    return alerta


def _open_alert(session: Session, sesion_id: int, tipo: str | None = None, pending_only: bool = False):
    query = select(db.AlertaT).where(db.AlertaT.sesion_id == sesion_id)
    if tipo:
        query = query.where(db.AlertaT.tipo == tipo)
    if pending_only:
        query = query.where(db.AlertaT.atendida_en.is_(None))
    return session.exec(query).first()


def llamar(session: Session, sesion_id: int, motivo: str, now: datetime) -> db.AlertaT:
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise AlertaRefused(404, "sesión no encontrada")
    if sesion.estado not in (*LIVE, "EN_DISPUTA"):
        raise AlertaRefused(409, "la mesa ya cerró")
    pending = _open_alert(session, sesion_id, "llamar_mesero", pending_only=True)
    if pending is not None:  # already waiting: do not flood the staff
        return pending
    lugar = session.get(db.LugarT, sesion.lugar_id)
    touch(sesion_id, now)
    return _raise(session, sesion, lugar, "llamar_mesero", now, motivo, "cliente")


def scan(session: Session, now: datetime) -> list[db.AlertaT]:
    """The job: raise one alert per signal and session; frozen-clock friendly (`now` is a parameter)."""
    raised: list[db.AlertaT] = []
    sesiones = session.exec(select(db.SesionT).where(db.SesionT.estado.in_(LIVE)))
    for sesion in list(sesiones):
        lugar = session.get(db.LugarT, sesion.lugar_id)
        negocio = session.get(db.NegocioT, lugar.negocio_id)
        cfg = config_of(negocio)
        total, saldo = totals(session, sesion)
        signals: list[tuple[str, str]] = []
        asked_at = _aware(sesion.cuenta_pedida_en)
        if sesion.estado in ASKED and saldo > 0 and asked_at and now - asked_at >= timedelta(minutes=cfg["cuenta_pedida_min"]):
            signals.append(("pidio_cuenta_sin_pagar", f"cuenta pedida hace {cfg['cuenta_pedida_min']} min o más"))
        closed = _closed_at.get(sesion.id)
        if saldo > 0 and closed and now - closed >= timedelta(minutes=cfg["paginas_cerradas_min"]):
            signals.append(("paginas_cerradas_con_saldo", "todos cerraron la página con saldo"))
        last = _activity.get(sesion.id)
        if saldo > 0 and last and now - last >= timedelta(minutes=cfg["sin_actividad_min"]):
            signals.append(("sin_actividad_con_saldo", "sin actividad con saldo"))
        if cfg["limite_consumo"] and total > cfg["limite_consumo"]:
            signals.append(("limite_consumo", "consumo por encima del límite"))
        for tipo, motivo in signals:
            if _open_alert(session, sesion.id, tipo) is None:
                raised.append(_raise(session, sesion, lugar, tipo, now, motivo, "sistema"))
    return raised


def _own(session: Session, negocio_id: int, sesion_id: int) -> tuple[db.SesionT, db.LugarT]:
    sesion = session.get(db.SesionT, sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id) if sesion else None
    if sesion is None or lugar is None or lugar.negocio_id != negocio_id:
        raise AlertaRefused(404, "sesión no encontrada")
    return sesion, lugar


def pendientes(session: Session, negocio_id: int) -> list[db.AlertaT]:
    query = select(db.AlertaT).where(db.AlertaT.negocio_id == negocio_id, db.AlertaT.atendida_en.is_(None))
    return list(session.exec(query.order_by(db.AlertaT.id)))


def atender(session: Session, negocio_id: int, alerta_id: int, now: datetime) -> db.AlertaT:
    alerta = session.get(db.AlertaT, alerta_id)
    if alerta is None or alerta.negocio_id != negocio_id:
        raise AlertaRefused(404, "alerta no encontrada")
    if alerta.atendida_en is None:
        alerta.atendida_en = now
        session.add(alerta)
        auditoria.registrar(session, negocio_id, f"staff:{negocio_id}", "alerta.atender", {"alerta_id": alerta.id})
        session.commit()
    return alerta


def disputar(session: Session, negocio_id: int, sesion_id: int, motivo: str, actor: str) -> db.SesionT:
    sesion, lugar = _own(session, negocio_id, sesion_id)
    if sesion.estado not in LIVE and sesion.estado != "PAGADA":
        raise AlertaRefused(409, "la sesión no se puede disputar")
    previo = sesion.estado
    sesion.estado = "EN_DISPUTA"
    session.add(sesion)
    auditoria.registrar(session, negocio_id, actor, "sesion.disputa", {"sesion_id": sesion_id, "motivo": motivo, "previo": previo})
    session.commit()
    topic = f"negocio:{lugar.negocio_id}"
    realtime.publish(
        topic,
        {"tipo": "mesa.actualizada", "topic": topic, "sesion_id": sesion_id, "estado": "EN_DISPUTA", "detalle": {"lugar_id": lugar.id}},
    )
    return sesion


def _anchor_cobro(session: Session, sesion: db.SesionT) -> db.CobroT:
    """A movimiento always hangs from a cobro: use the latest one or a zero, cancelled placeholder."""
    cobro = session.exec(select(db.CobroT).where(db.CobroT.sesion_id == sesion.id).order_by(db.CobroT.id.desc())).first()
    if cobro is not None:
        return cobro
    participante = session.exec(select(db.ParticipanteT).where(db.ParticipanteT.sesion_id == sesion.id)).first()
    if participante is None:
        raise AlertaRefused(409, "la sesión no tiene participantes para anclar el ajuste")
    cobro = db.CobroT(
        sesion_id=sesion.id, participante_id=participante.id, monto=0, metodo="ajuste", estado="CANCELADO",
        idempotency_key=f"ajuste-{sesion.id}-{uuid.uuid4().hex}",
    )
    session.add(cobro)
    session.flush()
    return cobro


def resolver(session: Session, negocio_id: int, sesion_id: int, resolucion: str, actor: str, now: datetime) -> db.SesionT:
    sesion, lugar = _own(session, negocio_id, sesion_id)
    if resolucion not in RESOLUCIONES:
        raise AlertaRefused(422, "resolución inválida")
    if sesion.estado != "EN_DISPUTA":
        raise AlertaRefused(409, "la sesión no está en disputa")
    detalle: dict = {"sesion_id": sesion_id}
    if resolucion != "cobrar":
        in_flight = session.exec(
            select(db.CobroT.id).where(db.CobroT.sesion_id == sesion_id, db.CobroT.estado.in_(("CREADO", "ENVIADO")))
        ).first()
        if in_flight is not None:  # a payment could still settle after the adjustment and overpay
            raise AlertaRefused(409, "hay un cobro en curso; espera a que termine")
        # Atomic claim: of two concurrent resolutions only the one that flips the state writes the ajuste.
        claimed = session.connection().execute(
            update(db.SesionT).where(db.SesionT.id == sesion_id, db.SesionT.estado == "EN_DISPUTA").values(estado="PAGADA")
        )
        if claimed.rowcount != 1:
            session.rollback()
            raise AlertaRefused(409, "la sesión ya fue resuelta")
        session.refresh(sesion)
    if resolucion == "cobrar":
        row = session.exec(
            select(db.AuditoriaT)
            .where(db.AuditoriaT.negocio_id == negocio_id, db.AuditoriaT.accion == "sesion.disputa")
            .order_by(db.AuditoriaT.id.desc())
        )
        previo = next((a.detalle.get("previo") for a in row if a.detalle.get("sesion_id") == sesion_id), None)
        sesion.estado = previo if previo in (*LIVE, "PAGADA") else "CUENTA_PEDIDA"
    else:
        _, saldo = totals(session, sesion)
        if saldo > 0:
            anchor = _anchor_cobro(session, sesion)
            session.add(db.MovimientoT(cobro_id=anchor.id, tipo="ajuste", monto=saldo, actor=actor))
        detalle |= {"monto": max(saldo, 0)}
        sesion.estado = "PAGADA"
        sesion.pagada_en = now
    session.add(sesion)
    auditoria.registrar(session, negocio_id, actor, f"sesion.resolver.{resolucion}", detalle)
    session.commit()
    topic = f"negocio:{lugar.negocio_id}"
    realtime.publish(
        topic,
        {"tipo": "mesa.actualizada", "topic": topic, "sesion_id": sesion_id, "estado": sesion.estado, "detalle": {"lugar_id": lugar.id}},
    )
    return sesion
