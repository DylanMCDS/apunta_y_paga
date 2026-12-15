"""APY-066: CoDi discount. Fake data only (demo_data)."""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import db
from app.main import app
from app.services import descuento_codi
from app.tests.test_cobros import env  # noqa: F401 - shared fixture (Mesa 4, Ana and Luis)


def set_pct(engine, pct):
    with Session(engine) as s:
        n = s.get(db.NegocioT, 1)
        n.config_json = {"descuento_codi_pct": pct}
        s.add(n)
        s.commit()


def cobrar():
    return TestClient(app).post("/sesiones/1/cobrar", json=None)


def test_codi_share_gets_discount(env):  # noqa: F811
    engine, fake = env
    set_pct(engine, 10)
    assert cobrar().status_code == 200
    with Session(engine) as s:
        montos = sorted(c.monto for c in s.exec(select(db.CobroT)))
    # 2 x $92.00 + 10% tip = $202.40 -> $101.20 each, minus 10% = $91.08 each
    assert montos == [9108, 9108]
    assert sorted(c.amount_cents for c in fake.charges.values()) == [9108, 9108]


def test_link_share_pays_full(env):  # noqa: F811
    assert descuento_codi.aplicar("link", 10120, 10) == (10120, 0)
    assert descuento_codi.aplicar("efectivo", 10120, 10) == (10120, 0)
    assert descuento_codi.aplicar("codi_push", 10120, 10) == (9108, 1012)
    assert descuento_codi.aplicar("codi_qr", 999, 7.5) == (925, 74)  # integer cents, rounded down
    assert descuento_codi.aplicar("codi_push", 10120, 0) == (10120, 0)


def test_discount_is_recorded_as_ajuste(env):  # noqa: F811
    engine, _ = env
    set_pct(engine, 10)
    assert cobrar().status_code == 200
    with Session(engine) as s:
        ajustes = list(s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "ajuste")))
    assert [a.monto for a in ajustes] == [1012, 1012]
    assert {a.actor for a in ajustes} == {"descuento_codi"}


def test_split_discount_sums_to_floor_of_total_with_host_leftover():
    assert descuento_codi.repartir([101, 101], 50.0) == [51, 50]


def test_split_leftover_goes_to_the_named_host():
    assert descuento_codi.repartir([101, 101], 50.0, host=1) == [50, 51]


def test_full_discount_never_leaves_a_zero_cent_charge():
    assert descuento_codi.repartir([100, 200], 100.0) == [99, 199]
    assert descuento_codi.aplicar("codi_push", 100, 100.0) == (1, 99)
