"""APY-017: ask pey about stale ENVIADO cobros and apply the result like a webhook."""

import logging
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from app import db
from app.schemas import CobroEstado
from app.services import ledger
from app.services.pey.port import PeyPort
from app.services.pey.webhook import Payment
from app.services.states import InvalidTransition, transition_cobro

log = logging.getLogger(__name__)
MIN_AGE_SECONDS = 120  # N: a younger cobro still has its webhook on the way


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def reconcile(
    session: Session,
    pey: PeyPort,
    min_age_seconds: int = MIN_AGE_SECONDS,
    scope_negocio_id: int | None = None,
) -> dict[str, int]:
    """Settle ENVIADO cobros older than N seconds from pey's own view. Commits per cobro."""
    cutoff = datetime.now(UTC) - timedelta(seconds=min_age_seconds)
    stmt = select(db.CobroT).where(
        db.CobroT.estado == "ENVIADO", db.CobroT.pey_referencia.is_not(None)
    )
    if scope_negocio_id is not None:
        stmt = (
            stmt.join(db.SesionT, db.SesionT.id == db.CobroT.sesion_id)
            .join(db.LugarT, db.LugarT.id == db.SesionT.lugar_id)
            .where(db.LugarT.negocio_id == scope_negocio_id)
        )
    cobros = session.exec(stmt).all()
    result = {"revisados": 0, "pagados": 0, "expirados": 0}
    for cobro in cobros:
        if cobro.enviado_en is not None and _aware(cobro.enviado_en) > cutoff:
            continue
        try:
            charge = pey.get_charge(cobro.pey_referencia)
        except Exception:  # noqa: BLE001 - pey down or unknown reference: retry next round
            log.warning("get_charge failed for cobro %s", cobro.id)
            continue
        result["revisados"] += 1
        sesion = session.get(db.SesionT, cobro.sesion_id)
        negocio_id = session.get(db.LugarT, sesion.lugar_id).negocio_id
        events = None
        if charge.estado == CobroEstado.PAGADO:
            events = ledger.apply_payment(
                session,
                negocio_id,
                Payment(
                    referencia=cobro.pey_referencia, amount_cents=charge.amount_cents
                ),
            )
            result["pagados"] += bool(events)
        elif charge.estado == CobroEstado.EXPIRADO:
            try:
                cobro.estado = transition_cobro("ENVIADO", "EXPIRADO")
            except InvalidTransition:
                continue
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
            result["expirados"] += 1
        session.commit()
        if events:
            ledger.publish_all(events)
    return result
