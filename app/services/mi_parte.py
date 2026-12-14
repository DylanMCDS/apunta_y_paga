"""APY-056: a participant pays their own share, or another's, through the pey ladder."""

from datetime import UTC, datetime

from sqlmodel import Session, select

from app import db
from app.services import ledger
from app.services.cobros import CobroRefused, _charge_one, _key, _local_day
from app.services.cuenta import shares as split_shares
from app.services.pey.port import PeyPort
from app.services.states import transition_sesion

OPEN = ("ABIERTA", "CUENTA_PEDIDA", "COBRANDO", "PARCIAL")


def split_keys(session: Session, sesion_id: int) -> list[int]:
    """Active participants plus those who already paid (now inactivo): their share stays in the split."""
    activos = session.exec(
        select(db.ParticipanteT.id).where(
            db.ParticipanteT.sesion_id == sesion_id, db.ParticipanteT.estado == "activo"
        )
    )
    pagados = session.exec(
        select(db.CobroT.participante_id).where(db.CobroT.sesion_id == sesion_id)
    )
    return sorted(set(activos) | set(pagados))


def mi_parte(
    session: Session, cliente_id: int, pey: PeyPort, por_participante_id: int | None
) -> db.CobroT:
    """Charge the caller's own share (or `por_participante_id`'s) to the caller's verified phone."""
    payer = session.exec(
        select(db.ParticipanteT)
        .join(db.SesionT, db.SesionT.id == db.ParticipanteT.sesion_id)
        .where(
            db.ParticipanteT.cliente_id == cliente_id,
            db.ParticipanteT.estado == "activo",
            db.SesionT.estado.in_(OPEN),
        )
        .order_by(db.ParticipanteT.id.desc())
    ).first()
    cliente = session.get(db.ClienteT, cliente_id)
    if payer is None or cliente is None or cliente.verificado_en is None:
        raise CobroRefused(422, "número no verificado o fuera de esta sesión")
    sesion = session.get(db.SesionT, payer.sesion_id)
    if sesion.abierta_en is None or _local_day(sesion.abierta_en) != _local_day(datetime.now(UTC)):
        raise CobroRefused(409, "la sesión no se abrió hoy")
    target_id = por_participante_id or payer.id
    target = session.get(db.ParticipanteT, target_id)
    if target is None or target.sesion_id != sesion.id or target.estado != "activo":
        raise CobroRefused(422, "ese participante no está activo en tu mesa")
    key = _key(sesion.id, target_id)
    existing = session.exec(select(db.CobroT).where(db.CobroT.idempotency_key == key)).first()
    if existing is not None:  # same key: never call pey twice
        return existing
    keys = split_keys(session, sesion.id)
    cargos = list(session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion.id)))
    amount = split_shares(
        cargos,
        sesion.propina_pct,
        [str(i) for i in keys],
        por_consumo=sesion.modo_division == "por_consumo",
    )[str(target_id)]
    if amount <= 0:
        raise CobroRefused(422, "no hay nada que cobrar")
    cobro = _charge_one(pey, key, amount, cliente.telefono_e164)
    if cobro is None:
        raise CobroRefused(502, "pey no pudo crear el cobro")
    cobro.sesion_id, cobro.participante_id = sesion.id, target_id
    session.add(cobro)
    if sesion.estado == "ABIERTA":  # paying before the bill: equal share, move on to COBRANDO
        sesion.estado = transition_sesion(sesion.estado, "CUENTA_PEDIDA")
    if sesion.estado == "CUENTA_PEDIDA":
        sesion.estado = transition_sesion(sesion.estado, "COBRANDO")
    session.add(sesion)
    session.commit()
    session.refresh(cobro)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    detail = {"cobro_id": cobro.id, "participante_id": target_id, "metodo": cobro.metodo}
    ledger.publish_all([(lugar.negocio_id, sesion.id, "ENVIADO", "cobro.actualizado", detail)])
    return cobro
