"""APY-066: "Paga con CoDi y obtén X%": discount on CoDi cobros only."""

from decimal import ROUND_FLOOR, Decimal

from sqlmodel import Session

from app import db

CODI = ("codi_push", "codi_qr")
ACTOR = "descuento_codi"


def pct_negocio(session: Session, negocio_id: int) -> float:
    negocio = session.get(db.NegocioT, negocio_id)
    pct = (negocio.config_json or {}).get("descuento_codi_pct", 0) if negocio else 0
    if isinstance(pct, bool) or not isinstance(pct, int | float) or not 0 < pct <= 100:
        return 0.0
    return float(pct)


def aplicar(metodo: str, share: int, pct: float) -> tuple[int, int]:
    """Return (monto to charge, discount) in integer cents; only CoDi methods get it."""
    if metodo not in CODI or pct <= 0 or share <= 0:
        return share, 0
    descuento = int((Decimal(share) * Decimal(str(pct)) / 100).to_integral_value(ROUND_FLOOR))
    descuento = min(descuento, share - 1)  # pey never gets a zero-cent charge: keep 1 cent
    return share - descuento, descuento


def repartir(shares: list[int], pct: float, host: int = 0) -> list[int]:
    """Discount per share (integer cents): floors, and the leftover cents go to the payer at
    index `host` first (then the rest in order) so the total discount is floor(total * pct)."""
    if pct <= 0:
        return [0] * len(shares)
    pct_d = Decimal(str(pct)) / 100
    pisos = [int((Decimal(s) * pct_d).to_integral_value(ROUND_FLOOR)) if s > 0 else 0 for s in shares]
    total = int((Decimal(sum(s for s in shares if s > 0)) * pct_d).to_integral_value(ROUND_FLOOR))
    resto = total - sum(pisos)
    orden = [host, *(i for i in range(len(shares)) if i != host)] if 0 <= host < len(shares) else range(len(shares))
    for i in orden:
        s = shares[i]
        if resto <= 0:
            break
        extra = min(resto, max(s - 1 - pisos[i], 0))
        pisos[i] += extra
        resto -= extra
    return [min(d, s - 1) if s > 0 else 0 for d, s in zip(pisos, shares, strict=True)]


def registrar(session: Session, cobro: db.CobroT, descuento: int) -> None:
    """Ledger `ajuste` for the discount (the cobro's monto is already net). Caller commits."""
    if descuento > 0:
        session.add(db.MovimientoT(cobro_id=cobro.id, tipo="ajuste", monto=descuento, actor=ACTOR))
