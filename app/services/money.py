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
