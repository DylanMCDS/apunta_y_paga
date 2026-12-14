"""Ladder step 3: a push that expired or was refused escalates to a hosted pey link."""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlmodel import Session, select, update

from app import db
from app.schemas import CobroEstado, Metodo
from app.services import ledger
from app.services.cobros import PUSH_VALIDITY_S, REISSUING
from app.services.pey.client import PeyError, PeyUncertain
from app.services.pey.port import ChargeRequest
from app.services.pey.webhook import Payment
from app.services.states import transition_cobro

EXPIRA_SEG = PUSH_VALIDITY_S  # pey keeps a push payable until its own expiry: never replace it earlier

# Hosted link URLs by pey reference: the cobro table has no column for it (db.py is not ours).
_links: dict[str, str] = {}

_DEAD = ("EXPIRADO", "ERROR", "RECHAZADO", "CANCELADO")


class EscaleraRefused(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


@dataclass
class Escalated:
    cobro: db.CobroT
    link_url: str | None
    sent_whatsapp: bool


def forget_links() -> None:
    _links.clear()


def link_url(cobro: db.CobroT) -> str | None:
    return _links.get(cobro.pey_referencia or "")


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def escalate(
    session: Session,
    sesion_id: int,
    participante_id: int,
    pey,
    whatsapp=None,
    expira_seg: int = EXPIRA_SEG,
) -> Escalated:
    """Replace the participant's push with a link cobro once the push can no longer be paid.

    Idempotent: a live link cobro is returned as is, so one share never has two payable
    instruments and the customer is not messaged twice."""
    cobros = session.exec(
        select(db.CobroT)
        .where(db.CobroT.sesion_id == sesion_id, db.CobroT.participante_id == participante_id)
        .order_by(db.CobroT.id)
    ).all()
    if not cobros:
        raise EscaleraRefused(404, "no hay cobro para esta persona")
    if any(c.estado == "PAGADO" for c in cobros):
        raise EscaleraRefused(409, "el cobro ya se pagó")
    if any((c.pey_referencia or "").startswith(REISSUING) for c in cobros):
        raise EscaleraRefused(409, "el cobro se está reemitiendo; espera un momento")
    live = [c for c in cobros if c.estado in ("CREADO", "ENVIADO")]
    for c in live:
        if c.metodo == Metodo.link.value:
            return Escalated(c, link_url(c), False)
    push = next((c for c in live if c.metodo == Metodo.codi_push.value), None)
    if push is None:
        raise EscaleraRefused(409, "solo un cobro CoDi push se escala a link")

    try:
        estado = pey.get_charge(push.pey_referencia).estado
    except Exception:  # noqa: BLE001 - pey down: cannot confirm the push is dead
        raise EscaleraRefused(409, "no se pudo confirmar el estado del push")
    if estado == CobroEstado.PAGADO:
        raise EscaleraRefused(409, "el cobro push ya se pagó")
    if estado in (CobroEstado.RECHAZADO, CobroEstado.ERROR):
        nuevo = "ERROR"  # not enrolled in CoDi: no reason to wait
    else:
        age = (datetime.now(UTC) - _aware(push.enviado_en or datetime.now(UTC))).total_seconds()
        if estado != CobroEstado.EXPIRADO and age < expira_seg:
            raise EscaleraRefused(409, "el push sigue vigente; espera a que venza")
        nuevo = "EXPIRADO"

    # Claim the push before pey is called, with the same marker as the QR reissue: only one
    # request (link or QR) creates a replacement instrument for this share.
    push_ref = push.pey_referencia
    claimed = session.exec(
        update(db.CobroT)
        .where(
            db.CobroT.id == push.id,
            db.CobroT.estado == "ENVIADO",
            db.CobroT.pey_referencia == push_ref,
        )
        .values(pey_referencia=f"{REISSUING}{push_ref}")
    )
    session.commit()
    if claimed.rowcount != 1:
        raise EscaleraRefused(409, "el link se está generando; espera un momento")
    try:
        charge = pey.create_charge(
            ChargeRequest(
                idempotency_key=f"{push.idempotency_key}-link",
                amount_cents=push.monto + push.propina,
                metodo=Metodo.link,
            )
        )
    except PeyUncertain:
        raise EscaleraRefused(504, "pey no respondió; pídele al mesero que revise el cobro")
    except PeyError:
        session.exec(
            update(db.CobroT).where(db.CobroT.id == push.id).values(pey_referencia=push_ref)
        )
        session.commit()
        raise EscaleraRefused(502, "pey no pudo crear el link")
    session.refresh(push)
    push.estado = transition_cobro("ENVIADO", nuevo)
    push.pey_referencia = push_ref  # a late payment on the old push still finds its row
    session.add(push)
    cobro = db.CobroT(
        sesion_id=sesion_id,
        participante_id=participante_id,
        monto=push.monto,
        propina=push.propina,
        metodo=Metodo.link.value,
        estado=transition_cobro("CREADO", "ENVIADO"),
        pey_referencia=charge.reference,
        idempotency_key=f"{push.idempotency_key}-link",
        reemplaza_a_cobro_id=push.id,
    )
    session.add(cobro)
    session.add(
        db.MovimientoT(cobro_id=push.id, tipo="push_reemplazado_por_link", monto=push.monto, actor="cliente")
    )
    session.commit()
    session.refresh(cobro)
    if charge.link_url:
        _links[charge.reference] = charge.link_url

    sent = False
    cliente = session.exec(
        select(db.ClienteT)
        .join(db.ParticipanteT, db.ParticipanteT.cliente_id == db.ClienteT.id)
        .where(db.ParticipanteT.id == participante_id)
    ).first()
    if whatsapp is not None and charge.link_url and cliente and cliente.acepta_whatsapp:
        whatsapp.send_message(
            cliente.telefono_e164, f"Paga tu parte de la cuenta aquí: {charge.link_url}"
        )
        sent = True
    sesion = session.get(db.SesionT, sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    ledger.publish_all(
        [
            (
                lugar.negocio_id,
                sesion_id,
                "ENVIADO",
                "cobro.actualizado",
                {"cobro_id": cobro.id, "participante_id": participante_id, "metodo": cobro.metodo},
            )
        ]
    )
    return Escalated(cobro, charge.link_url, sent)


def apply_payment(session: Session, negocio_id: int, payment: Payment) -> list[tuple] | None:
    """ledger.apply_payment plus the link ladder rules (caller commits).

    A late payment on a replaced push settles the live link cobro; a payment on a share that is
    already PAGADO is kept as a `sobrepago` movimiento with an alert event, never dropped."""
    cobro = session.exec(
        select(db.CobroT).where(db.CobroT.pey_referencia == payment.referencia)
    ).first()
    if cobro is None:
        return None
    sesion = session.get(db.SesionT, cobro.sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    if lugar.negocio_id != negocio_id:
        return None
    if payment.amount_cents not in (cobro.monto, cobro.monto + cobro.propina):
        return None
    if cobro.estado == "ENVIADO":
        return ledger.apply_payment(session, negocio_id, payment)
    siblings = session.exec(
        select(db.CobroT).where(
            db.CobroT.sesion_id == cobro.sesion_id,
            db.CobroT.participante_id == cobro.participante_id,
        )
    ).all()
    if cobro.estado in _DEAD:
        live = next((c for c in siblings if c.estado == "ENVIADO"), None)
        if live is not None:  # paid the old instrument: it settles the share
            return ledger.apply_payment(
                session, negocio_id, Payment(live.pey_referencia, payment.amount_cents)
            )
    if not any(c.estado == "PAGADO" for c in siblings):
        return None
    session.add(
        db.MovimientoT(cobro_id=cobro.id, tipo="sobrepago", monto=payment.amount_cents, actor="pey")
    )
    return [
        (
            negocio_id,
            cobro.sesion_id,
            "PAGADO",
            "cobro.actualizado",
            {
                "cobro_id": cobro.id,
                "participante_id": cobro.participante_id,
                "metodo": cobro.metodo,
                "alerta": "sobrepago",
                "monto": payment.amount_cents,
            },
        )
    ]
