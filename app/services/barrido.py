"""APY-042: nightly sweep of the business day's cobros against pey + retry queue for create_charge."""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from app import db
from app.schemas import CobroEstado
from app.services import escalera, ledger, realtime
from app.services.pey.port import Charge, ChargeRequest, PeyPort
from app.services.pey.webhook import Payment
from app.services.states import InvalidTransition, transition_cobro

log = logging.getLogger(__name__)
TZ = ZoneInfo("America/Mexico_City")
SWEEP_HOUR = 3  # America/Mexico_City: the nightly job runs after the business day closes
BACKOFF_BASE_SECONDS = 60
BACKOFF_MAX_SECONDS = 3600


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def _day_start(now: datetime) -> datetime:
    local = now.astimezone(TZ)
    return local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def _client_for(session: Session, pey, pey_for, negocio_id: int):
    """The client of the owning business (its own key), else the global one; None when neither exists."""
    client = None
    if pey_for is not None:
        try:
            client = pey_for(negocio_id)
        except Exception:  # noqa: BLE001 - one business's key lookup must not abort the sweep
            log.warning("sweep: key lookup failed for negocio %s", negocio_id)
            return None
    return client or pey


def barrer(session: Session, pey: PeyPort | None, now: datetime | None = None, pey_for=None) -> dict:
    """Compare every cobro of the business day (and any still ENVIADO) with pey; fix via the ledger path.

    Idempotent: a fixed cobro leaves ENVIADO, so a second run finds nothing to change.
    Commits per cobro. A cobro pey cannot answer for is counted, never guessed.
    """
    now = now or datetime.now(UTC)
    # the night job runs after midnight, so the business day that just closed is yesterday's:
    # cover yesterday and today (idempotent, a wider window only costs a few get_charge calls)
    start = _day_start(now) - timedelta(days=1)
    cobros = session.exec(
        select(db.CobroT).where(db.CobroT.pey_referencia.is_not(None))
    ).all()
    out: dict = {"revisados": 0, "corregidos": 0, "sin_respuesta": 0, "discrepancias": []}
    for cobro in cobros:
        if cobro.estado != "ENVIADO" and (
            cobro.enviado_en is None or _aware(cobro.enviado_en) < start
        ):
            continue  # settled cobros of earlier days are not part of this sweep
        try:
            sesion_c = session.get(db.SesionT, cobro.sesion_id)
            lugar_c = session.get(db.LugarT, sesion_c.lugar_id) if sesion_c else None
            client = (
                _client_for(session, pey, pey_for, lugar_c.negocio_id) if lugar_c else pey
            )  # no owning business known: the global client
            if client is None:
                raise LookupError("no pey client")
            charge = client.get_charge(cobro.pey_referencia)
        except Exception:  # noqa: BLE001 - pey down, unknown reference or key lookup failed
            log.warning("sweep: get_charge failed for cobro %s", cobro.id)
            out["sin_respuesta"] += 1
            continue
        out["revisados"] += 1
        pey_estado = charge.estado.value
        # a link settled locally by a late push payment can still be really paid: pey says PAGADO too
        late_link = (
            cobro.metodo == "link"
            and cobro.estado == "PAGADO"
            and cobro.reemplaza_a_cobro_id is not None
            and charge.estado == CobroEstado.PAGADO
        )
        if pey_estado == cobro.estado and not late_link:
            continue
        diff = {"cobro_id": cobro.id, "local": cobro.estado, "pey": pey_estado}
        events = None
        if cobro.estado == "ENVIADO" or late_link or (
            charge.estado == CobroEstado.PAGADO and cobro.estado in ("EXPIRADO", "ERROR", "RECHAZADO", "CANCELADO")
        ):  # a replaced push that pey says was paid still settles its share through the ladder
            sesion = session.get(db.SesionT, cobro.sesion_id)
            negocio_id = session.get(db.LugarT, sesion.lugar_id).negocio_id
            if charge.estado == CobroEstado.PAGADO:
                events = escalera.apply_payment(
                    session,
                    negocio_id,
                    Payment(referencia=cobro.pey_referencia, amount_cents=charge.amount_cents),
                )
            elif charge.estado == CobroEstado.EXPIRADO:
                try:
                    cobro.estado = transition_cobro("ENVIADO", "EXPIRADO")
                except InvalidTransition:
                    pass
                else:
                    session.add(cobro)
                    events = [
                        (
                            negocio_id,
                            sesion.id,
                            "EXPIRADO",
                            "cobro.actualizado",
                            {
                                "cobro_id": cobro.id,
                                "participante_id": cobro.participante_id,
                                "metodo": cobro.metodo,
                            },
                        )
                    ]
            if events:
                diff["corregido"] = True
                out["corregidos"] += 1
        session.commit()
        if events:
            ledger.publish_all(events)
        if cobro.estado == "ENVIADO" and charge.estado == CobroEstado.ENVIADO:
            continue
        if late_link and not events:  # nothing new to record
            continue
        out["discrepancias"].append(diff)
    _sweep_orphan_links(session, pey, out, pey_for)
    return out


def _sweep_orphan_links(session: Session, pey: PeyPort | None, out: dict, pey_for=None) -> None:
    """A link created while its push settled has no cobro row, only a ledger marker: if pey says it
    was paid, apply_payment records the sobrepago (idempotent, so repeated sweeps add nothing)."""
    marks = session.exec(
        select(db.MovimientoT).where(db.MovimientoT.tipo.startswith(escalera._ORPHAN))
    ).all()
    for mark in marks:
        ref = mark.tipo[len(escalera._ORPHAN) :]
        cobro = session.get(db.CobroT, mark.cobro_id)
        sesion = session.get(db.SesionT, cobro.sesion_id)
        negocio_id = session.get(db.LugarT, sesion.lugar_id).negocio_id
        # the link was created under the owning business's key: look it up with that key
        client = _client_for(session, pey, pey_for, negocio_id)
        try:
            if client is None:
                raise LookupError("no pey client")
            charge = client.get_charge(ref)
        except Exception:  # noqa: BLE001 - pey down or unknown reference
            out["sin_respuesta"] += 1
            continue
        out["revisados"] += 1
        if charge.estado != CobroEstado.PAGADO:
            continue
        events = escalera.apply_payment(
            session, negocio_id, Payment(referencia=ref, amount_cents=charge.amount_cents)
        )
        session.commit()
        if events:
            out["corregidos"] += 1
            ledger.publish_all(events)


@dataclass
class Pendiente:
    req: ChargeRequest
    negocio_id: int
    sesion_id: int
    intentos: int
    proximo: datetime


class ColaReintentos:
    def __init__(self) -> None:
        self.items: list[Pendiente] = []


COLA = ColaReintentos()


def _espera(intentos: int) -> timedelta:
    return timedelta(seconds=min(BACKOFF_BASE_SECONDS * 2 ** (intentos - 1), BACKOFF_MAX_SECONDS))


def crear_cargo(
    pey: PeyPort,
    req: ChargeRequest,
    negocio_id: int,
    sesion_id: int,
    now: datetime | None = None,
) -> Charge | None:
    """create_charge; on timeout/5xx queue it (same idempotency key) and tell staff pey is down."""
    now = now or datetime.now(UTC)
    try:
        return pey.create_charge(req)
    except Exception:  # noqa: BLE001 - timeout/5xx/uncertain: the idempotency key makes a retry safe
        log.warning("pey create_charge failed; queued %s", req.idempotency_key)
        COLA.items.append(Pendiente(req, negocio_id, sesion_id, 1, now + _espera(1)))
        topic = f"negocio:{negocio_id}"
        realtime.publish(
            topic,
            {
                "tipo": "pey_caido",
                "topic": topic,
                "sesion_id": sesion_id,
                "estado": "PEY_CAIDO",
                "detalle": {"idempotency_key": req.idempotency_key, "alternativa": "efectivo"},
            },
        )
        return None


def reintentar(
    pey: PeyPort, now: datetime | None = None, session: Session | None = None
) -> dict:
    """Retry queued charges whose backoff elapsed; keep (with longer backoff) those that fail again.

    With a session, a created charge's reference is stored on the cobro (same idempotency key)
    so the sweep can reconcile it.
    """
    now = now or datetime.now(UTC)
    out = {"reintentados": 0, "creados": 0, "pendientes": 0}
    for item in list(COLA.items):
        if item.proximo > now:
            continue
        out["reintentados"] += 1
        try:
            charge = pey.create_charge(item.req)
        except Exception:  # noqa: BLE001
            item.intentos += 1
            item.proximo = now + _espera(item.intentos)
            continue
        if session is not None:
            cobro = session.exec(
                select(db.CobroT).where(db.CobroT.idempotency_key == item.req.idempotency_key)
            ).first()
            if cobro is not None and cobro.pey_referencia is None:
                cobro.pey_referencia = charge.reference
                if cobro.estado == "CREADO":  # now live at pey: the sweep/webhook can settle it
                    cobro.estado = transition_cobro("CREADO", "ENVIADO")
                    cobro.enviado_en = now
                session.add(cobro)
                session.commit()
        COLA.items.remove(item)
        out["creados"] += 1
    out["pendientes"] = len(COLA.items)
    return out
