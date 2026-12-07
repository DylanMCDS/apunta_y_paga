"""State machines for sesion and cobro (IDEA.md §6)."""


class InvalidTransition(Exception):
    pass


SESION = {
    "ABIERTA": {"CUENTA_PEDIDA"},
    "CUENTA_PEDIDA": {"COBRANDO"},
    "COBRANDO": {"PARCIAL", "PAGADA"},
    "PARCIAL": {"PAGADA"},
    "PAGADA": {"CERRADA"},
    "CERRADA": set(),
}

COBRO = {
    "CREADO": {"ENVIADO", "CANCELADO", "ERROR"},
    "ENVIADO": {"PAGADO", "RECHAZADO", "EXPIRADO", "ERROR", "CANCELADO"},
    "PAGADO": set(),
    "RECHAZADO": set(),
    "EXPIRADO": set(),
    "ERROR": set(),
    "CANCELADO": set(),
}


def _go(table: dict[str, set[str]], kind: str, current: str, new: str) -> str:
    if current not in table or new not in table[current]:
        raise InvalidTransition(f"{kind}: {current} -> {new}")
    return new


def transition_sesion(current: str, new: str) -> str:
    return _go(SESION, "sesion", current, new)


def transition_cobro(current: str, new: str) -> str:
    return _go(COBRO, "cobro", current, new)
