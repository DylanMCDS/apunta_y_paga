import pytest

from app.services.money import split
from app.services.states import (
    InvalidTransition,
    transition_cobro,
    transition_sesion,
)


def test_splits_184_plus_10pct_tip_into_two_of_101_20():
    assert split(18400, 10, ["ana", "luis"], "ana") == {"ana": 10120, "luis": 10120}


def test_leftover_cent_goes_to_host():
    result = split(10001, 0, ["ana", "luis"], "luis")
    assert result == {"ana": 5000, "luis": 5001}
    assert sum(result.values()) == 10001


def test_rejects_cobro_transition_from_pagado_to_enviado():
    with pytest.raises(InvalidTransition):
        transition_cobro("PAGADO", "ENVIADO")
    assert transition_cobro("CREADO", "ENVIADO") == "ENVIADO"


def test_sesion_reaches_pagada_only_after_cobrando():
    with pytest.raises(InvalidTransition):
        transition_sesion("ABIERTA", "PAGADA")
    with pytest.raises(InvalidTransition):
        transition_sesion("CUENTA_PEDIDA", "PAGADA")
    assert transition_sesion("COBRANDO", "PAGADA") == "PAGADA"


def test_cobro_creado_only_goes_to_enviado():
    for bad in ("PAGADO", "ERROR", "CANCELADO", "RECHAZADO", "EXPIRADO"):
        with pytest.raises(InvalidTransition):
            transition_cobro("CREADO", bad)
