"""Step 5: one cobro per verified active participant, pey ladder CoDi push -> QR."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlmodel import Session, select, update

from app import db
from app.schemas import CobroEstado, Metodo
from app.services import ledger
from app.services.cuenta import shares as split_shares
from app.services.pey.client import PeyError, PeyUncertain
from app.services.pey.port import ChargeRequest, PeyPort
from app.services.states import transition_cobro, transition_sesion

LADDER = (Metodo.codi_push, Metodo.codi_qr)


class CobroRefused(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


class PeyUnavailable(Exception):
    pass


@dataclass
class Result:
    cobros: list[db.CobroT] = field(default_factory=list)
    fallidos: list[int] = field(default_factory=list)


def _local_day(naive_utc: datetime):
    aware = naive_utc if naive_utc.tzinfo else naive_utc.replace(tzinfo=UTC)
    return aware.astimezone(ZoneInfo("America/Mexico_City")).date()


def _key(sesion_id: int, participante_id: int) -> str:
    return f"sesion-{sesion_id}-participante-{participante_id}"


def charge_session(
    session: Session,
    sesion_id: int,
    pey: PeyPort,
    participante_ids: list[int] | None,
    holder: str = "Otra persona del equipo",  # no staff identity reaches the router yet
) -> Result:
    from app.services import locks

    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise CobroRefused(404, "sesión no encontrada")
    if sesion.estado not in ("CUENTA_PEDIDA", "COBRANDO"):
        raise CobroRefused(409, "la cuenta aún no fue pedida")
    if sesion.abierta_en is None or _local_day(sesion.abierta_en) != _local_day(
        datetime.now(UTC)
    ):
        raise CobroRefused(409, "la sesión no se abrió hoy")
    lugar = session.get(db.LugarT, sesion.lugar_id)

    # Anti-abuse: only active participants of this open session whose phone passed the OTP.
    # Anything else is refused before pey is called.
    activos = {
        p.id: p
        for p, c in session.exec(
            select(db.ParticipanteT, db.ClienteT).where(
                db.ParticipanteT.sesion_id == sesion_id,
                db.ParticipanteT.estado == "activo",
                db.ParticipanteT.cliente_id == db.ClienteT.id,
                db.ClienteT.verificado_en != None,
            )
        )
    }
    if participante_ids is not None:
        if not participante_ids or any(i not in activos for i in participante_ids):
            raise CobroRefused(422, "número no verificado o fuera de esta sesión")
        activos = {i: activos[i] for i in participante_ids}
    if not activos:
        raise CobroRefused(422, "no hay participantes verificados")

    # One staff member charges a table at a time (idea §6.6): two requests reading `existing`
    # together would each create a cobro for the same person.
    key_lock = locks.sesion_key(sesion_id)
    token = locks.cobros.acquire(key_lock, holder)
    if token is None:
        raise CobroRefused(409, f"{locks.cobros.holder(key_lock) or holder} ya está cobrando esta mesa")
    try:
        # Freeze the account before reading it: a correction (APY-055) locks this row and refuses
        # COBRANDO, so shares can no longer go stale between the snapshot and the charges.
        # APY-129: atomic conditional flip (works on SQLite, which ignores FOR UPDATE). If a
        # correction holds the write lock this waits for its commit; once flipped, corrections refuse.
        flipped = (
            session.execute(
                update(db.SesionT)
                .where(db.SesionT.id == sesion_id, db.SesionT.estado == "CUENTA_PEDIDA")
                .values(estado=transition_sesion("CUENTA_PEDIDA", "COBRANDO"))
            ).rowcount
            == 1
        )
        session.commit()
        sesion = session.get(db.SesionT, sesion_id)
        session.refresh(sesion)
        # Shares come from the whole active table so a retry or a subset keeps the same amounts.
        todos = sorted(
            i
            for i in session.exec(
                select(db.ParticipanteT.id).where(
                    db.ParticipanteT.sesion_id == sesion_id,
                    db.ParticipanteT.estado == "activo",
                )
            )
        )
        cargos = list(session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion_id, db.CargoT.cancelado_en == None)))
        shares = split_shares(
            cargos,
            sesion.propina_pct,
            [str(i) for i in todos],
            modo=sesion.modo_division,
        )

        # local import: module-level import lines are outside APY-066 regions
        from app.services import descuento_codi

        result = Result()
        incierto = False
        pct_codi = descuento_codi.pct_negocio(session, lugar.negocio_id)
        pagadores = [pid for pid in activos if shares[str(pid)] > 0]
        host_ids = [
            p for p in pagadores if activos[p].cliente_id == sesion.anfitrion_cliente_id
        ]
        host_idx = pagadores.index(host_ids[0]) if host_ids else 0
        descuentos = dict(
            zip(
                pagadores,
                descuento_codi.repartir([shares[str(p)] for p in pagadores], pct_codi, host_idx),
                strict=True,
            )
        )
        existing = {
            c.idempotency_key: c
            for c in session.exec(select(db.CobroT).where(db.CobroT.sesion_id == sesion_id))
        }
        for pid, part in activos.items():
            key = _key(sesion_id, pid)
            if shares[str(pid)] <= 0:  # por consumo: nothing to charge this person
                continue
            if key in existing:  # same key: never call pey twice
                result.cobros.append(existing[key])
                continue
            cliente = session.get(db.ClienteT, part.cliente_id)
            # APY-066: every rung of the ladder is CoDi, so the CoDi discount applies to it.
            descuento = descuentos.get(pid, 0)
            monto = shares[str(pid)] - descuento
            cobro, uncertain = _charge_one_ex(pey, key, monto, cliente.telefono_e164)
            if cobro is None:
                result.fallidos.append(pid)
                incierto = incierto or uncertain
                continue
            cobro.sesion_id, cobro.participante_id = sesion_id, pid
            session.add(cobro)
            session.flush()
            descuento_codi.registrar(session, cobro, descuento)
            result.cobros.append(cobro)

        if not result.cobros:
            # Nothing was charged and pey surely sent nothing: open to corrections again. After a
            # PeyUncertain the push may exist, so the account stays COBRANDO until reconciled.
            if flipped and not incierto:
                sesion.estado = "CUENTA_PEDIDA"
                session.add(sesion)
                session.commit()
            return result
        session.commit()
        for c in result.cobros:
            session.refresh(c)
        ledger.publish_all(
            [
                (
                    lugar.negocio_id,
                    sesion_id,
                    "ENVIADO",
                    "cobro.actualizado",
                    {
                        "cobro_id": c.id,
                        "participante_id": c.participante_id,
                        "metodo": c.metodo,
                    },
                )
                for c in result.cobros
            ]
        )
        return result
    finally:
        locks.cobros.release(key_lock, token)


def _charge_one(pey: PeyPort, key: str, amount: int, phone: str) -> db.CobroT | None:
    return _charge_one_ex(pey, key, amount, phone)[0]


def _charge_one_ex(
    pey: PeyPort, key: str, amount: int, phone: str
) -> tuple[db.CobroT | None, bool]:
    """Walk the ladder. A timeout is uncertain (pey may have sent it): stop, do not fall back.

    Returns (cobro, uncertain)."""
    for metodo in LADDER:
        try:
            charge = pey.create_charge(
                ChargeRequest(
                    idempotency_key=key,
                    amount_cents=amount,
                    metodo=metodo,
                    phone_e164=phone,
                )
            )
        except PeyUncertain:
            return None, True
        except PeyError:
            continue
        cobro = db.CobroT(
            sesion_id=0,
            participante_id=0,
            monto=amount,
            metodo=charge.metodo.value,
            estado=transition_cobro("CREADO", "ENVIADO"),
            pey_referencia=charge.reference,
            idempotency_key=key,
        )
        return cobro, False
    return None, False


# pey's push expiration defaults to 360 s and we never send a longer one (docs/spikes/pey-codi.md);
# the margin covers clock skew between us and the bank.
PUSH_VALIDITY_S = 360 + 30

# QR payloads by pey reference. pey hands back qrString only when the QR is created and the cobro
# table has no column for it (app/db.py is outside APY-032), so it lives in this process: a retry
# after a restart answers 409 instead of an empty QR or a second payable one.
_qr_payloads: dict[str, str] = {}

REISSUING = "reemitiendo:"  # pey_referencia prefix while one request creates the QR


def forget_qr_payloads() -> None:
    _qr_payloads.clear()


def _push_expired(cobro: db.CobroT) -> bool:
    if cobro.enviado_en is None:
        return False
    sent = cobro.enviado_en if cobro.enviado_en.tzinfo else cobro.enviado_en.replace(tzinfo=UTC)
    return (datetime.now(UTC) - sent).total_seconds() >= PUSH_VALIDITY_S


@dataclass
class Reissued:
    cobro: db.CobroT
    qr_url: str | None


def reissue_as_qr(
    session: Session, sesion_id: int, participante_id: int, pey: PeyPort
) -> Reissued:
    """«No me llegó»: replace a CoDi push with a CoDi QR for the same share.

    Only once the push can no longer be paid (validity passed without PAID, or pey reports it
    EXPIRADO/RECHAZADO), so one share never has two payable instruments. The row keeps its idempotency key and gets the
    QR reference. A second call returns the same QR, no new charge, or 409 if it is gone.
    """
    cobro = session.exec(
        select(db.CobroT).where(
            db.CobroT.sesion_id == sesion_id,
            db.CobroT.participante_id == participante_id,
        )
    ).first()
    if cobro is None:
        raise CobroRefused(404, "no hay cobro para esta persona")
    if cobro.estado != "ENVIADO":
        raise CobroRefused(409, f"el cobro ya está {cobro.estado}")
    if cobro.metodo == Metodo.codi_qr.value:  # already re-issued: same QR, never a second charge
        qr = _qr_payloads.get(cobro.pey_referencia)
        if qr is None:  # pey returns qrString only at creation; a second QR could be paid too
            raise CobroRefused(409, "el QR ya se emitió; pídele al mesero que te lo muestre")
        return Reissued(cobro, qr)
    if cobro.metodo != Metodo.codi_push.value:
        raise CobroRefused(409, "solo un cobro CoDi push se puede reenviar como QR")
    if (cobro.pey_referencia or "").startswith(REISSUING):
        raise CobroRefused(409, "el QR se está generando; espera un momento")
    # Never two payable instruments for one share: pey must say the push can no longer be paid.
    try:
        push_estado = pey.get_charge(cobro.pey_referencia).estado
    except Exception:  # noqa: BLE001 - pey down or unknown reference: cannot confirm
        raise CobroRefused(409, "no se pudo confirmar que el push venció; pídele al mesero")
    if push_estado == CobroEstado.PAGADO:
        raise CobroRefused(409, "el cobro push ya se pagó")
    if push_estado not in (CobroEstado.EXPIRADO, CobroEstado.RECHAZADO) and not _push_expired(cobro):
        raise CobroRefused(409, "el cobro push sigue vigente; revisa tu app o espera a que venza")
    # Claim the row before pey is called: a conditional UPDATE on the push reference lets exactly
    # one concurrent request through (pey's QR creation has no idempotency key).
    push_ref = cobro.pey_referencia
    claimed = session.exec(
        update(db.CobroT)
        .where(
            db.CobroT.id == cobro.id,
            db.CobroT.metodo == Metodo.codi_push.value,
            db.CobroT.pey_referencia == push_ref,
        )
        .values(pey_referencia=f"{REISSUING}{push_ref}")
    )
    session.commit()
    if claimed.rowcount != 1:
        raise CobroRefused(409, "el QR se está generando; espera un momento")
    try:
        charge = pey.create_charge(
            ChargeRequest(
                idempotency_key=f"{cobro.idempotency_key}-qr",
                amount_cents=cobro.monto,
                metodo=Metodo.codi_qr,
            )
        )
    except PeyUncertain:
        # pey may have created the QR: keep the claim so no second QR is made; staff resolves it.
        raise CobroRefused(504, "pey no respondió; pídele al mesero que revise el cobro")
    except PeyError:
        session.exec(
            update(db.CobroT).where(db.CobroT.id == cobro.id).values(pey_referencia=push_ref)
        )
        session.commit()
        raise CobroRefused(502, "pey no pudo crear el QR")
    session.refresh(cobro)
    session.add(
        db.MovimientoT(
            cobro_id=cobro.id, tipo="push_reemplazado_por_qr", monto=cobro.monto, actor="cliente"
        )
    )
    cobro.metodo = Metodo.codi_qr.value
    cobro.pey_referencia = charge.reference
    if charge.qr_url:
        _qr_payloads[charge.reference] = charge.qr_url
    cobro.enviado_en = datetime.now(UTC)
    session.add(cobro)
    session.commit()
    session.refresh(cobro)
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
    return Reissued(cobro, charge.qr_url)
