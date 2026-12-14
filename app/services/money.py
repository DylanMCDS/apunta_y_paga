"""Money core: integer cents only, no floats, no LLM."""


def split(total: int, tip_pct: int, participants: list[str], host: str) -> dict[str, int]:
    """Split total + tip equally; leftover cents go to the host.

    total is in cents, tip_pct an integer percent. Tip rounds half up.
    """
    if not participants:
        raise ValueError("participants must not be empty")
    if host not in participants:
        raise ValueError("host must be a participant")
    if total < 0 or tip_pct < 0:
        raise ValueError("total and tip_pct must be non-negative")
    tip = (total * tip_pct + 50) // 100
    grand = total + tip
    base, leftover = divmod(grand, len(participants))
    shares = {p: base for p in participants}
    shares[host] += leftover
    return shares


def split_libre(
    total: int, tip_pct: int, participants: list[str], host: str, montos: dict[str, int]
) -> dict[str, int]:
    """Free amounts: `montos` are fixed cents per person; the host pays the rest of total + tip.

    Raises ValueError when an amount is negative, not a participant's, or the fixed amounts
    exceed total + tip (the router answers 422). Cents always sum to total + tip.
    """
    if host not in participants:
        raise ValueError("host must be a participant")
    if total < 0 or tip_pct < 0:
        raise ValueError("total and tip_pct must be non-negative")
    if any(k not in participants for k in montos) or any(v < 0 for v in montos.values()):
        raise ValueError("montos must be non-negative amounts of participants")
    grand = total + (total * tip_pct + 50) // 100
    fixed = {p: montos.get(p, 0) for p in participants if p != host}
    resto = grand - sum(fixed.values()) - montos.get(host, 0)
    if resto < 0:
        raise ValueError("los montos libres superan el total con propina")
    return {**fixed, host: montos.get(host, 0) + resto}
