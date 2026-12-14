"""Move a table session to a free table, or merge two table sessions (APY-051).

Only sessions still ordering (ABIERTA, CUENTA_PEDIDA) move or merge: once charges exist
(COBRANDO and later) the bill is frozen per participant and must not change table.
"""

from datetime import UTC, datetime

from sqlmodel import Session, col, select, update

from app import db
from app.services import auditoria, ledger


class MoverRefused(ValueError):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


MOVIBLES = ("ABIERTA", "CUENTA_PEDIDA")


def _sesion_del_negocio(
    session: Session, sesion_id: int, negocio_id: int
) -> db.SesionT:
    sesion = session.exec(
        select(db.SesionT)
        .join(db.LugarT, col(db.LugarT.id) == col(db.SesionT.lugar_id))
        .where(db.SesionT.id == sesion_id, db.LugarT.negocio_id == negocio_id)
        .with_for_update()
    ).one_or_none()
    if sesion is None:
        raise MoverRefused(404, "sesión no encontrada")
    return sesion


def _movible(sesion: db.SesionT) -> None:
    if sesion.estado not in MOVIBLES:
        raise MoverRefused(409, "la sesión ya está cobrando")


def _mapa(negocio_id: int, sesion: db.SesionT, lugar_id: int) -> tuple:
    return (
        negocio_id,
        sesion.id,
        sesion.estado,
        "mesa.actualizada",
        {"lugar_id": lugar_id},
    )


def mover(
    session: Session, sesion_id: int, lugar_id: int, *, negocio_id: int, actor: str
) -> db.SesionT:
    sesion = _sesion_del_negocio(session, sesion_id, negocio_id)
    _movible(sesion)
    destino = session.get(db.LugarT, lugar_id)
    if destino is None or destino.negocio_id != negocio_id or not destino.activo:
        raise MoverRefused(404, "mesa no encontrada")
    if destino.id == sesion.lugar_id:
        raise MoverRefused(409, "la sesión ya está en esa mesa")
    ocupada = session.exec(
        select(db.SesionT.id).where(
            db.SesionT.lugar_id == lugar_id, db.SesionT.estado != "CERRADA"
        )
    ).first()
    if ocupada is not None:
        raise MoverRefused(409, "la mesa está ocupada")

    origen_id = sesion.lugar_id
    sesion.lugar_id = lugar_id
    auditoria.registrar(
        session,
        negocio_id,
        actor,
        "sesion_movida",
        {"sesion_id": sesion.id, "de_lugar_id": origen_id, "a_lugar_id": lugar_id},
    )
    events = [_mapa(negocio_id, sesion, origen_id), _mapa(negocio_id, sesion, lugar_id)]
    session.commit()
    ledger.publish_all(events)
    session.refresh(sesion)
    return sesion


def unir(
    session: Session, sesion_id: int, otra_id: int, *, negocio_id: int, actor: str
) -> db.SesionT:
    """Merge `otra_id` into `sesion_id`: its cargos, orders, alerts and people move; it closes."""
    if sesion_id == otra_id:
        raise MoverRefused(409, "no se puede unir una sesión consigo misma")
    sesion = _sesion_del_negocio(session, sesion_id, negocio_id)
    otra = _sesion_del_negocio(session, otra_id, negocio_id)
    _movible(sesion)
    _movible(otra)

    # People already at the target table keep their participant; the rest move over.
    en_destino = {
        p.cliente_id: p.id
        for p in session.exec(
            select(db.ParticipanteT).where(db.ParticipanteT.sesion_id == sesion.id)
        )
    }
    remap: dict[int, int] = {}
    for p in session.exec(
        select(db.ParticipanteT).where(db.ParticipanteT.sesion_id == otra.id)
    ):
        if p.cliente_id in en_destino:
            remap[p.id] = en_destino[p.cliente_id]
            p.estado = "inactivo"  # stays on the closed session as history
        else:
            p.sesion_id = sesion.id
            en_destino[p.cliente_id] = p.id

    for cargo in session.exec(select(db.CargoT).where(db.CargoT.sesion_id == otra.id)):
        cargo.sesion_id = sesion.id
        cargo.asignado_a = [remap.get(pid, pid) for pid in cargo.asignado_a]
    for pedido in session.exec(
        select(db.PedidoT).where(db.PedidoT.sesion_id == otra.id)
    ):
        pedido.sesion_id = sesion.id
        if pedido.participante_id in remap:
            pedido.participante_id = remap[pedido.participante_id]
    session.exec(
        update(db.AlertaT)
        .where(col(db.AlertaT.sesion_id) == otra.id)
        .values(sesion_id=sesion.id)
    )

    # The sesion state machine only closes paid sessions; a merged one closes empty, with no bill.
    otra.estado = "CERRADA"
    otra.cerrada_en = datetime.now(UTC)
    auditoria.registrar(
        session,
        negocio_id,
        actor,
        "sesiones_unidas",
        {
            "sesion_id": sesion.id,
            "unida_id": otra.id,
            "participantes_fusionados": remap,
        },
    )
    events = [
        _mapa(negocio_id, sesion, sesion.lugar_id),
        _mapa(negocio_id, otra, otra.lugar_id),
    ]
    session.commit()
    ledger.publish_all(events)
    session.refresh(sesion)
    return sesion
