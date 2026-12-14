import time
from datetime import UTC, datetime

import pytest
from sqlmodel import Session, create_engine, select

from app import db
from app.services import optimizador
from app.services.seed import seed_database

NOW = datetime(2026, 12, 14, 19, 0, tzinfo=UTC)


@pytest.fixture
def fogon(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'opt.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as session:
        negocio = session.exec(select(db.NegocioT)).first()
        extra = [
            db.ProductoT(negocio_id=negocio.id, nombre="Gringa", tipo="comida", precio_base=4500,
                         destacado_casa=True, etiquetas_confirmadas=["carne"]),
            db.ProductoT(negocio_id=negocio.id, nombre="Quesadilla", tipo="comida", precio_base=2500,
                         etiquetas_confirmadas=["vegetariano"]),
            db.ProductoT(negocio_id=negocio.id, nombre="Flan", tipo="postre", precio_base=3500),
            db.ProductoT(negocio_id=negocio.id, nombre="Agotado", tipo="comida", precio_base=1000,
                         disponible=False),
        ]
        session.add_all(extra)
        session.commit()
        yield session, negocio.id
    engine.dispose()


def run(fogon, **kw):
    session, negocio_id = fogon
    kw.setdefault("presupuesto", 20000)
    return optimizador.optimizar(session, negocio_id, now=NOW, **kw)


def test_every_option_total_fits_budget_after_tip(fogon):
    out = run(fogon, presupuesto=11000, propina_pct=10, ya_pedido=1000, personas=2)
    assert out["presupuesto_util"] == 11000 * 100 // 110 - 1000
    assert len(out["opciones"]) >= 1
    for op in out["opciones"]:
        assert op["total"] <= out["presupuesto_util"]
        assert op["sobrante"] == out["presupuesto_util"] - op["total"]
        assert op["total"] == sum(c["precio_unitario"] * c["cantidad"] for c in op["cargos"])


def test_three_options_are_diverse(fogon):
    out = run(fogon, presupuesto=20000, personas=1)
    assert [o["tipo"] for o in out["opciones"]] == ["mas_pedido", "rinde_mas", "descubrimiento"]
    conjuntos = {frozenset(c["producto_id"] for c in o["cargos"]) for o in out["opciones"]}
    assert len(conjuntos) == 3


def test_group_budget_gives_one_main_per_person(fogon):
    out = run(fogon, presupuesto=30000, personas=[11, 12, 13])
    assert out["opciones"]
    for op in out["opciones"]:
        for persona in (11, 12, 13):
            mains = [c for c in op["cargos"] if c["rol"] == "principal" and c["asignado_a"] == [persona]]
            assert len(mains) == 1


def test_insufficient_budget_offers_cheapest(fogon):
    out = run(fogon, presupuesto=2600, personas=2)
    assert out["insuficiente"] is True
    assert out["opciones"]
    for op in out["opciones"]:
        assert op["total"] > out["presupuesto_util"]
        assert [c["precio_unitario"] for c in op["cargos"]] == [2500, 2500]


def test_sold_out_products_are_never_suggested(fogon):
    session, _ = fogon
    agotado = session.exec(select(db.ProductoT).where(db.ProductoT.nombre == "Agotado")).one()
    out = run(fogon, presupuesto=500, personas=1)
    ids = {c["producto_id"] for o in out["opciones"] for c in o["cargos"]}
    assert out["opciones"]
    assert agotado.id not in ids


def test_preferences_use_confirmed_tags_only(fogon):
    out = run(fogon, presupuesto=20000, preferencias=["vegetariano"], bebida=False)
    nombres = {c["nombre"] for o in out["opciones"] for c in o["cargos"]}
    assert nombres == {"Quesadilla"}


def test_foreign_currency_without_rate_asks_for_pesos(fogon):
    with pytest.raises(optimizador.OptimizadorError) as exc:
        run(fogon, moneda="USD")
    assert "pesos" in exc.value.detail


def test_foreign_currency_uses_configured_rate_and_says_so(fogon):
    session, negocio_id = fogon
    negocio = session.get(db.NegocioT, negocio_id)
    negocio.config_json = {**negocio.config_json, "tipo_cambio": {"USD": 20.0}}
    session.add(negocio)
    session.commit()
    out = run(fogon, presupuesto=1000, moneda="USD")  # 10.00 USD -> 200.00 MXN
    assert out["presupuesto_util"] == 20000
    assert "USD" in out["nota_moneda"]


def test_fast_with_sixty_products_and_logs_choice(fogon):
    session, negocio_id = fogon
    session.add_all(
        db.ProductoT(negocio_id=negocio_id, nombre=f"P{i}", tipo="comida" if i % 3 else "bebida",
                     precio_base=1000 + 37 * i)
        for i in range(56)
    )
    session.commit()
    t0 = time.perf_counter()
    out = run(fogon, presupuesto=60000, personas=4)
    assert time.perf_counter() - t0 < 0.1
    log = session.get(optimizador.SugerenciaLogT, out["log_id"])
    assert log.opciones and log.elegida is None
    optimizador.elegir(session, out["log_id"], "rinde_mas")
    session.refresh(log)
    assert log.elegida == "rinde_mas"


def test_repair_prefers_unbanned_main_and_keeps_options(fogon):
    session, negocio_id = fogon
    for p in session.exec(select(db.ProductoT).where(db.ProductoT.negocio_id == negocio_id)).all():
        p.disponible = False
        session.add(p)
    session.add_all(
        db.ProductoT(negocio_id=negocio_id, nombre=f"M{i}", tipo="comida", precio_base=pr,
                     destacado_casa=i == 4, nuevo_hasta=NOW.replace(year=2027) if i in (2, 3) else None)
        for i, pr in ((1, 10000), (2, 11000), (3, 12000), (4, 30000))
    )
    session.commit()
    out = run(fogon, presupuesto=13000, personas=1, bebida=False)
    assert len(out["opciones"]) == 3
    for op in out["opciones"]:
        assert op["total"] <= out["presupuesto_util"]


def test_duplicate_or_oversized_groups_are_refused(fogon):
    for personas in ([11, 11], list(range(1, 40)), 0):
        with pytest.raises(optimizador.OptimizadorError):
            run(fogon, personas=personas)


def test_log_and_choice_are_bound_to_business_and_session(fogon):
    session, negocio_id = fogon
    with pytest.raises(optimizador.OptimizadorError):
        run(fogon, sesion_id=999999)
    out = run(fogon)
    with pytest.raises(optimizador.OptimizadorError):
        optimizador.elegir(session, out["log_id"], "rinde_mas", negocio_id=negocio_id + 1)
    optimizador.elegir(session, out["log_id"], "rinde_mas", negocio_id=negocio_id)


def _only_mains(session, negocio_id, prices, featured=(), new=()):
    for p in session.exec(select(db.ProductoT).where(db.ProductoT.negocio_id == negocio_id)).all():
        p.disponible = False
        session.add(p)
    mains = [
        db.ProductoT(negocio_id=negocio_id, nombre=f"M{i}", tipo="comida", precio_base=pr,
                     destacado_casa=i in featured, nuevo_hasta=NOW.replace(year=2027) if i in new else None)
        for i, pr in enumerate(prices, 1)
    ]
    session.add_all(mains)
    session.commit()
    return mains


def test_group_repair_keeps_a_distinct_feasible_assignment_per_option(fogon):
    session, negocio_id = fogon
    mains = _only_mains(session, negocio_id, (10000, 10500, 15000, 30000), featured=(1, 4), new=(4,))
    lugar = session.exec(select(db.LugarT).where(db.LugarT.negocio_id == negocio_id)).first()
    sesion = db.SesionT(lugar_id=lugar.id, abierta_en=NOW)
    session.add(sesion)
    session.commit()
    for producto, n in ((mains[0], 9), (mains[1], 10)):
        session.add(db.CargoT(sesion_id=sesion.id, producto_id=producto.id, cantidad=n,
                              precio_unitario_congelado=producto.precio_base))
    session.commit()
    out = run(fogon, presupuesto=24500, personas=2, bebida=False)
    sigs = {frozenset((c["producto_id"], c["asignado_a"][0]) for c in o["cargos"]) for o in out["opciones"]}
    assert len(out["opciones"]) == 3 and len(sigs) == 3
    assert {o["tipo"] for o in out["opciones"]} == {"mas_pedido", "rinde_mas", "descubrimiento"}
    assert all(o["total"] <= out["presupuesto_util"] for o in out["opciones"])


def test_repair_can_drop_an_optional_drink_to_keep_three_options(fogon):
    session, negocio_id = fogon
    mains = _only_mains(session, negocio_id, (10000, 14000), featured=(1,))
    session.add(db.ProductoT(negocio_id=negocio_id, nombre="Agua", tipo="bebida", precio_base=5000))
    session.commit()
    out = run(fogon, presupuesto=15000, personas=1, bebida=True)
    sigs = {frozenset((c["producto_id"], c["asignado_a"][0]) for c in o["cargos"]) for o in out["opciones"]}
    assert len(out["opciones"]) == 3 and len(sigs) == 3
    assert all(o["total"] <= out["presupuesto_util"] for o in out["opciones"])
    assert mains  # fixture products exist


def test_scalar_group_size_is_bounded_before_allocation(fogon):
    for personas in (optimizador.MAX_PERSONAS + 1, 10**9, -3):
        with pytest.raises(optimizador.OptimizadorError):
            run(fogon, personas=personas)


def test_choice_needs_the_capability_returned_with_the_suggestion(fogon):
    session, _ = fogon
    out = run(fogon)
    log = session.get(optimizador.SugerenciaLogT, out["log_id"])
    for bad in (None, "", "adivinado"):
        with pytest.raises(optimizador.OptimizadorError):
            optimizador.elegir_con_token(session, out["log_id"], "rinde_mas", bad)
        session.refresh(log)
        assert log.elegida is None
    optimizador.elegir_con_token(session, out["log_id"], "rinde_mas", out["token"])
    session.refresh(log)
    assert log.elegida == "rinde_mas"
