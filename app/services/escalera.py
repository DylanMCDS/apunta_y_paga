"""Ladder step 3: a push that expired or was refused escalates to a hosted pey link."""

import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select, update

from app import db
from app.schemas import CobroEstado, Metodo
from app.services import ledger
from app.services.cobros import PUSH_VALIDITY_S, REISSUING
from app.services.descuento_codi import ACTOR
from app.services.pago_manual import codi_discount, reverse_codi_discount
from app.services.pey.client import PeyError, PeyUncertain
from app.services.pey.port import ChargeRequest
from app.services.pey.webhook import Payment
from app.services.states import transition_cobro

EXPIRA_SEG = PUSH_VALIDITY_S  # pey keeps a push payable until its own expiry: never replace it earlier

TIMER_DEFAULT_S, TIMER_MIN_S, TIMER_MAX_S = 120, 90, 180

_DEAD = ("EXPIRADO", "ERROR", "RECHAZADO", "CANCELADO")


class EscaleraRefused(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


@dataclass
class Escalated:
    cobro: db.CobroT
    link_url: str | None
    sent_whatsapp: bool


def timer_seconds() -> int:
    """Seconds a push may stay pending before the sweep looks at it (ESCALERA_TIMER_S, kept in 90-180)."""
    try:
        wanted = int(os.environ.get("ESCALERA_TIMER_S", TIMER_DEFAULT_S))
    except ValueError:
        wanted = TIMER_DEFAULT_S
    return max(TIMER_MIN_S, min(TIMER_MAX_S, wanted))


def escalate_due(session: Session, pey=None, whatsapp=None, pey_for=None) -> list[Escalated]:
    """Escalate every push pending past the timer (or already marked dead by the sweep).

    The timer only acts on a provider-confirmed terminal status (expired, refused, error or
    cancelled): local age alone never issues a link. `pey_for(negocio_id)` resolves the client of
    each business (its own key, else the global one); `pey` is the single client for tests."""
    cutoff = datetime.now(UTC) - timedelta(seconds=timer_seconds())
    pushes = session.exec(
        select(db.CobroT).where(
            db.CobroT.metodo == Metodo.codi_push.value,
            db.CobroT.estado.in_(("ENVIADO",) + _DEAD),
        )
    ).all()
    shares = {
        (c.sesion_id, c.participante_id)
        for c in pushes
        if c.enviado_en is not None and _aware(c.enviado_en) <= cutoff
    }
    linked = {
        (c.sesion_id, c.participante_id)
        for c in session.exec(select(db.CobroT).where(db.CobroT.metodo == Metodo.link.value))
    }  # a share that already has a link is not looked at again
    done: list[Escalated] = []
    for sesion_id, participante_id in sorted(shares - linked):
        client = pey
        if pey_for is not None:
            sesion = session.get(db.SesionT, sesion_id)
            client = pey_for(session.get(db.LugarT, sesion.lugar_id).negocio_id)
        if client is None:
            continue  # no key for this business: nothing can be asked of pey
        try:
            done.append(escalate(session, sesion_id, participante_id, client, whatsapp, confirmed_only=True))
        except EscaleraRefused:
            session.rollback()  # still payable, unconfirmed or already paid: look again next pass
    return done


def forget_links() -> None:
    """Kept for callers that simulated a restart: the URL now lives on the cobro row."""


def link_url(cobro: db.CobroT) -> str | None:
    return cobro.link_url


_ORPHAN = "link_huerfano:"  # + link reference: a link created while its push was being paid
_LATE = "pago_tardio_push"  # marker: a replaced push was paid and settled its link cobro


def _has(session: Session, cobro_id: int, tipo: str) -> bool:
    return (
        session.exec(
            select(db.MovimientoT.id).where(
                db.MovimientoT.cobro_id == cobro_id, db.MovimientoT.tipo == tipo
            )
        ).first()
        is not None
    )


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def escalate(
    session: Session,
    sesion_id: int,
    participante_id: int,
    pey,
    whatsapp=None,
    expira_seg: int = EXPIRA_SEG,
    confirmed_only: bool = False,
) -> Escalated:
    """Replace the participant's push with a link cobro once the push can no longer be paid.

    Idempotent: a live link cobro is returned as is, so one share never has two payable
    instruments and the customer is not messaged twice.

    confirmed_only (the timer): act only on a terminal status reported by pey, never on age, and
    also recover a push the sweep already marked dead when no link was ever created."""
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
    if push is None and confirmed_only and not any(c.metodo == Metodo.link.value for c in cobros):
        push = next(
            (c for c in reversed(cobros) if c.metodo == Metodo.codi_push.value and c.estado in _DEAD), None
        )
    if push is None:
        raise EscaleraRefused(409, "solo un cobro CoDi push se escala a link")

    try:
        estado = pey.get_charge(push.pey_referencia).estado
    except Exception:  # noqa: BLE001 - pey down: cannot confirm the push is dead
        raise EscaleraRefused(409, "no se pudo confirmar el estado del push")
    if estado == CobroEstado.PAGADO:
        raise EscaleraRefused(409, "el cobro push ya se pagó")
    terminal = (CobroEstado.RECHAZADO, CobroEstado.ERROR, CobroEstado.EXPIRADO, CobroEstado.CANCELADO)
    if estado not in terminal:  # never on age alone: a customer can still pay a push pey reports live
        raise EscaleraRefused(409, "pey no confirma que el push haya terminado")
    if confirmed_only and estado in (CobroEstado.RECHAZADO, CobroEstado.ERROR):
        # the timer links only a push pey reports expired or cancelled; a rejected/errored push
        # is left to the customer/waiter flow
        raise EscaleraRefused(409, "pey no reporta el push como vencido ni cancelado")
    if estado == CobroEstado.CANCELADO:
        nuevo = "CANCELADO"
    elif estado in (CobroEstado.RECHAZADO, CobroEstado.ERROR):
        nuevo = "ERROR"  # not enrolled in CoDi: no reason to wait
    else:
        age = (datetime.now(UTC) - _aware(push.enviado_en or datetime.now(UTC))).total_seconds()
        if estado != CobroEstado.EXPIRADO and age < expira_seg:
            raise EscaleraRefused(409, "el push sigue vigente; espera a que venza")
        nuevo = "EXPIRADO"

    # Claim the push before pey is called, with the same marker as the QR reissue: only one
    # request (link or QR) creates a replacement instrument for this share.
    push_ref = push.pey_referencia
    was = push.estado  # ENVIADO, or a dead state the sweep set (timer recovery)
    # APY-134: a link is not CoDi, so the push's CoDi discount does not carry over: full price.
    descuento = codi_discount(session, [push.id])
    claimed = session.exec(
        update(db.CobroT)
        .where(
            db.CobroT.id == push.id,
            db.CobroT.estado == was,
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
                amount_cents=push.monto + descuento + push.propina,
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
    # Retire the push only if our claim still stands: a payment that arrived while the link was
    # being created released it, and then the push is paid and no replacement may exist.
    retired = session.exec(
        update(db.CobroT)
        .where(
            db.CobroT.id == push.id,
            db.CobroT.estado == was,
            db.CobroT.pey_referencia == f"{REISSUING}{push_ref}",
        )
        .values(estado=transition_cobro("ENVIADO", nuevo) if was == "ENVIADO" else was, pey_referencia=push_ref)
    )  # push_ref again: a late payment on the old push still finds its row
    if retired.rowcount != 1:
        session.rollback()
        # pey has no cancel route: keep the live link's reference and URL on the push's ledger so a
        # later payment on it is found by apply_payment and recorded as sobrepago, never lost.
        session.add(
            db.MovimientoT(
                cobro_id=push.id,
                tipo=f"{_ORPHAN}{charge.reference}",
                monto=push.monto,
                actor=charge.link_url or "pey",
            )
        )
        session.commit()
        raise EscaleraRefused(409, "el cobro push se pagó mientras se generaba el link")
    session.refresh(push)
    cobro = db.CobroT(
        sesion_id=sesion_id,
        participante_id=participante_id,
        monto=push.monto + descuento,
        propina=push.propina,
        metodo=Metodo.link.value,
        estado=transition_cobro("CREADO", "ENVIADO"),
        pey_referencia=charge.reference,
        idempotency_key=f"{push.idempotency_key}-link",
        reemplaza_a_cobro_id=push.id,
        link_url=charge.link_url,
    )
    session.add(cobro)
    session.add(
        db.MovimientoT(cobro_id=push.id, tipo="push_reemplazado_por_link", monto=push.monto, actor="cliente")
    )
    reverse_codi_discount(session, push.id, descuento)
    session.commit()
    session.refresh(cobro)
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
    ref = payment.referencia
    cobro = session.exec(
        select(db.CobroT).where(db.CobroT.pey_referencia.in_([ref, f"{REISSUING}{ref}"]))
    ).first()
    orphan = False
    if cobro is None:  # the reference of a link orphaned while its push settled
        mov = session.exec(
            select(db.MovimientoT).where(db.MovimientoT.tipo == f"{_ORPHAN}{ref}")
        ).first()
        cobro = session.get(db.CobroT, mov.cobro_id) if mov is not None else None
        orphan = cobro is not None
    if cobro is None:
        return None
    sesion = session.get(db.SesionT, cobro.sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    if lugar.negocio_id != negocio_id:
        return None
    if payment.amount_cents not in (cobro.monto, cobro.monto + cobro.propina):
        return None
    if orphan:
        pass  # straight to the sobrepago record below
    elif cobro.pey_referencia != ref:  # paid while a replacement was being created
        if cobro.estado != "ENVIADO":
            return None
        session.exec(
            update(db.CobroT)
            .where(db.CobroT.id == cobro.id, db.CobroT.pey_referencia == f"{REISSUING}{ref}")
            .values(pey_referencia=ref)
        )  # the push wins: escalate() sees its claim gone and drops the replacement
        session.flush()
        session.refresh(cobro)
    if cobro.estado == "ENVIADO" and not orphan:
        return ledger.apply_payment(session, negocio_id, payment)
    siblings = session.exec(
        select(db.CobroT).where(
            db.CobroT.sesion_id == cobro.sesion_id,
            db.CobroT.participante_id == cobro.participante_id,
        )
    ).all()
    if orphan:
        pass
    elif cobro.estado == "PAGADO":
        # The same instrument delivered again is a replay; only a link whose share an older
        # push already settled can really be paid a second time.
        if cobro.reemplaza_a_cobro_id is None or not _has(session, cobro.reemplaza_a_cobro_id, _LATE):
            return None
    elif cobro.estado in _DEAD:
        if _has(session, cobro.id, _LATE):  # replay of a late payment already applied
            return None
        live = next((c for c in siblings if c.estado == "ENVIADO"), None)
        if live is not None:  # paid the old instrument: it settles the share
            if (
                live.reemplaza_a_cobro_id == cobro.id
                and live.monto > cobro.monto
                and payment.amount_cents in (cobro.monto, cobro.monto + cobro.propina)
            ):
                # APY-134: the old push was paid through CoDi, so its discount applies after all
                # and the link settles at the push's amount.
                extra = live.monto - cobro.monto
                live.monto = cobro.monto
                session.add(live)
                session.add(db.MovimientoT(cobro_id=live.id, tipo="ajuste", monto=extra, actor=ACTOR))
                session.flush()
            events = ledger.apply_payment(
                session, negocio_id, Payment(live.pey_referencia, payment.amount_cents)
            )
            if events:
                session.add(
                    db.MovimientoT(cobro_id=cobro.id, tipo=_LATE, monto=payment.amount_cents, actor="pey")
                )
            return events
    if not any(c.estado == "PAGADO" for c in siblings):
        return None
    session.exec(
        update(db.CobroT).where(db.CobroT.id == cobro.id).values(estado=cobro.estado)
    )  # row lock: concurrent deliveries of one payment serialize here before the dedupe check
    if _has(session, cobro.id, "sobrepago"):  # the same extra payment delivered again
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
