"""APY-050: liberar mesa, auto-close of paid sessions, discard of idle empty ones."""

from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from app import db
from app.services import ledger
from app.services.states import transition_sesion

LIBERAR_TRAS_MIN = 10
DESCARTAR_TRAS_MIN = 30


class SesionRefused(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def _naive(d: datetime | None) -> datetime | None:
    """SQLite hands datetimes back naive (UTC); compare everything naive."""
    return d.astimezone(UTC).replace(tzinfo=None) if d and d.tzinfo else d


def _now(now: datetime | None) -> datetime:
    return _naive(now) or datetime.now(UTC).replace(tzinfo=None)


def _config(session: Session, negocio_id: int, key: str, default: int) -> int:
    negocio = session.get(db.NegocioT, negocio_id)
    value = (negocio.config_json or {}).get(key) if negocio else None
    return value if isinstance(value, int) and value >= 0 else default


def _saldo(session: Session, sesion_id: int) -> int:
    cargos = session.exec(
        select(db.CargoT).where(db.CargoT.sesion_id == sesion_id)
    ).all()
    cobros = session.exec(
        select(db.CobroT).where(
            db.CobroT.sesion_id == sesion_id, db.CobroT.estado == "PAGADO"
        )
    ).all()
    return sum(c.cantidad * c.precio_unitario_congelado for c in cargos) - sum(
        c.monto for c in cobros
    )


def _cerrar(
    session: Session, sesion: db.SesionT, lugar: db.LugarT, now: datetime, motivo: str
) -> tuple:
    sesion.estado = transition_sesion(sesion.estado, "CERRADA")
    sesion.cerrada_en = now.replace(tzinfo=UTC)
    session.add(sesion)
    return (
        lugar.negocio_id,
        sesion.id,
        "CERRADA",
        "mesa_liberada",
        {"lugar_id": lugar.id, "motivo": motivo},
    )


def liberar(session: Session, sesion_id: int, now: datetime | None = None) -> dict:
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise SesionRefused(404, "sesión no encontrada")
    if sesion.estado != "PAGADA":
        raise SesionRefused(409, "la cuenta aún no está pagada")
    if _saldo(session, sesion_id) > 0:
        raise SesionRefused(409, "la cuenta tiene saldo pendiente")
    lugar = session.get(db.LugarT, sesion.lugar_id)
    event = _cerrar(session, sesion, lugar, _now(now), "liberada")
    session.commit()
    ledger.publish_all([event])
    return {"sesion_id": sesion_id, "estado": "CERRADA"}


def _pagada_en(session: Session, sesion: db.SesionT) -> datetime | None:
    if sesion.pagada_en:
        return _naive(sesion.pagada_en)
    ultimo = session.exec(
        select(db.CobroT.pagado_en)
        .where(db.CobroT.sesion_id == sesion.id, db.CobroT.estado == "PAGADO")
        .order_by(db.CobroT.pagado_en.desc())  # type: ignore[union-attr]
    ).first()
    return _naive(ultimo)


def _ultima_actividad(session: Session, sesion: db.SesionT) -> datetime | None:
    """Latest sign of life: opening, bill request, an order or an alert."""
    marcas = [_naive(sesion.abierta_en), _naive(sesion.cuenta_pedida_en)]
    pedido = session.exec(
        select(db.PedidoT.creado_en)
        .where(db.PedidoT.sesion_id == sesion.id)
        .order_by(db.PedidoT.creado_en.desc())  # type: ignore[attr-defined]
    ).first()
    alerta = session.exec(
        select(db.AlertaT.creada_en)
        .where(db.AlertaT.sesion_id == sesion.id)
        .order_by(db.AlertaT.creada_en.desc())  # type: ignore[attr-defined]
    ).first()
    marcas += [_naive(pedido), _naive(alerta)]
    validas = [m for m in marcas if m]
    return max(validas) if validas else None


def _hay_otros_participantes(session: Session, sesion: db.SesionT) -> bool:
    """A join (pending or active) besides the host means someone is there: participants carry
    no timestamp, so a recent join cannot be aged and the session is kept."""
    filas = session.exec(
        select(db.ParticipanteT).where(
            db.ParticipanteT.sesion_id == sesion.id,
            db.ParticipanteT.estado.in_(["pendiente", "activo"]),  # type: ignore[attr-defined]
        )
    ).all()
    if sesion.anfitrion_cliente_id is None:
        return len(filas) > 1
    return any(p.cliente_id != sesion.anfitrion_cliente_id for p in filas)


def barrer(session: Session, now: datetime | None = None) -> dict:
    """Job body: close PAGADA sessions after liberar_tras_min; discard idle empty ABIERTA ones."""
    now_n = _now(now)
    cerradas: list[int] = []
    descartadas: list[int] = []
    events: list[tuple] = []
    sesiones = session.exec(
        select(db.SesionT).where(db.SesionT.estado.in_(["PAGADA", "ABIERTA"]))  # type: ignore[attr-defined]
    ).all()
    for sesion in sesiones:
        lugar = session.get(db.LugarT, sesion.lugar_id)
        if lugar is None:
            continue
        if sesion.estado == "PAGADA":
            desde = _pagada_en(session, sesion)
            tras = _config(
                session, lugar.negocio_id, "liberar_tras_min", LIBERAR_TRAS_MIN
            )
            if (
                desde
                and now_n - desde >= timedelta(minutes=tras)
                and _saldo(session, sesion.id) <= 0
            ):
                events.append(_cerrar(session, sesion, lugar, now_n, "auto"))
                cerradas.append(sesion.id)
        else:
            tras = _config(
                session, lugar.negocio_id, "descartar_tras_min", DESCARTAR_TRAS_MIN
            )
            desde = _ultima_actividad(session, sesion)
            hay_cargos = session.exec(
                select(db.CargoT.id).where(db.CargoT.sesion_id == sesion.id)
            ).first()
            if (
                hay_cargos is None
                and not _hay_otros_participantes(session, sesion)
                and desde
                and now_n - desde >= timedelta(minutes=tras)
            ):
                sesion.estado = (
                    "CERRADA"  # ABIERTA -> CERRADA is a discard, not a payment path
                )
                sesion.cerrada_en = now_n.replace(tzinfo=UTC)
                session.add(sesion)
                events.append(
                    (
                        lugar.negocio_id,
                        sesion.id,
                        "CERRADA",
                        "mesa_liberada",
                        {"lugar_id": lugar.id, "motivo": "descartada"},
                    )
                )
                descartadas.append(sesion.id)
    session.commit()
    ledger.publish_all(events)
    return {"cerradas": cerradas, "descartadas": descartadas}


def cerrar_si_pagada(
    session: Session, lugar_id: int, now: datetime | None = None
) -> bool:
    """Called on a new scan: a PAGADA session on this lugar is closed so a fresh one can open."""
    sesion = session.exec(
        select(db.SesionT).where(
            db.SesionT.lugar_id == lugar_id, db.SesionT.estado == "PAGADA"
        )
    ).first()
    if sesion is None:
        return False
    lugar = session.get(db.LugarT, lugar_id)
    event = _cerrar(session, sesion, lugar, _now(now), "nuevo_escaneo")
    session.commit()
    ledger.publish_all([event])
    return True
