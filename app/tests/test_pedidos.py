import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers.pedidos import get_session
from app.services.mesa import COOKIE, sign_cookie
from app.services.seed import seed_database


@pytest.fixture
def ctx(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'pedidos.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as session:
        negocio = session.exec(select(db.NegocioT)).first()
        negocio.config_json = {**negocio.config_json, "auto_aceptar_bajo": 10000}
        session.add(negocio)
        mesa = session.exec(select(db.LugarT).where(db.LugarT.nombre == "Mesa 4")).one()
        cuenta = db.SesionT(lugar_id=mesa.id)
        cliente = db.ClienteT(telefono_e164="+520000000001")
        personal = db.PersonalT(negocio_id=negocio.id, nombre="Mesero demo")
        session.add_all([cuenta, cliente, personal])
        session.commit()
        participante = db.ParticipanteT(sesion_id=cuenta.id, cliente_id=cliente.id)
        session.add(participante)
        session.commit()
        productos = {p.nombre: p.id for p in session.exec(select(db.ProductoT))}
        ids = {
            "sesion": cuenta.id,
            "participante": participante.id,
            "cliente": cliente.id,
            "personal": personal.id,
            "negocio": negocio.id,
        }

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        client = TestClient(app)
        client.cookies.set(COOKIE, sign_cookie(ids["cliente"]))
        yield client, engine, ids, productos
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()


def staff(ids):
    return {"X-Personal-Id": str(ids["personal"])}


def crear(client, ids, producto, cantidad=1, origen="chat", es_staff=False):
    body = {"origen": origen, "items": [{"producto_id": producto, "cantidad": cantidad}]}
    headers = {}
    if es_staff:
        headers = staff(ids)
    else:
        body["participante_id"] = ids["participante"]
    return client.post(f"/sesiones/{ids['sesion']}/pedidos", json=body, headers=headers)


def test_customer_order_requires_matching_verified_identity(ctx):
    client, _, ids, p = ctx
    body = {
        "origen": "chat",
        "participante_id": ids["participante"],
        "items": [{"producto_id": p["Taco al pastor"], "cantidad": 1}],
    }
    url = f"/sesiones/{ids['sesion']}/pedidos"
    client.cookies.clear()
    assert client.post(url, json=body).status_code == 403
    forged = {"Cookie": f"{COOKIE}={ids['cliente']}.deadbeef"}
    assert client.post(url, json=body, headers=forged).status_code == 403
    other = {"Cookie": f"{COOKIE}={sign_cookie(ids['cliente'] + 99)}"}
    assert client.post(url, json=body, headers=other).status_code == 403
    mine = {"Cookie": f"{COOKIE}={sign_cookie(ids['cliente'])}"}
    assert client.post(url, json=body, headers=mine).status_code == 201


def test_first_chat_order_needs_staff_acceptance(ctx):
    client, _, ids, p = ctx
    r = crear(client, ids, p["Taco al pastor"])
    assert r.status_code == 201
    assert r.json()["estado"] == "PENDIENTE"
    assert r.json()["total_cents"] == 2800
    assert client.get("/pedidos?estado=PENDIENTE").status_code == 403
    pendientes = client.get("/pedidos?estado=PENDIENTE", headers=staff(ids)).json()
    assert [x["id"] for x in pendientes] == [r.json()["id"]]
    pid = r.json()["id"]
    # customers cannot accept
    assert client.post(f"/pedidos/{pid}/aceptar").status_code == 403
    ok = client.post(f"/pedidos/{pid}/aceptar", headers=staff(ids))
    assert ok.status_code == 200
    assert ok.json()["estado"] == "ACEPTADO"


def test_small_follow_up_order_is_auto_accepted(ctx):
    client, _, ids, p = ctx
    first = crear(client, ids, p["Taco al pastor"]).json()
    client.post(f"/pedidos/{first['id']}/aceptar", headers=staff(ids))
    second = crear(client, ids, p["Taco al pastor"])
    assert second.json()["estado"] == "ACEPTADO"
    big = crear(client, ids, p["Taco al pastor"], cantidad=10)  # 28000 > 10000
    assert big.json()["estado"] == "PENDIENTE"


def test_accepted_order_creates_assigned_cargos(ctx):
    client, engine, ids, p = ctx
    r = crear(client, ids, p["Taco al pastor"], cantidad=2).json()
    client.post(f"/pedidos/{r['id']}/aceptar", headers=staff(ids))
    with Session(engine) as session:
        cargo = session.exec(select(db.CargoT)).one()
        assert cargo.pedido_id == r["id"]
        assert cargo.cantidad == 2
        assert cargo.precio_unitario_congelado == 2800
        assert cargo.asignado_a == [ids["participante"]]
    prep = client.post(f"/pedidos/{r['id']}/preparar", headers=staff(ids))
    assert prep.json()["estado"] == "EN_PREPARACION"
    ent = client.post(f"/pedidos/{r['id']}/entregar", headers=staff(ids))
    assert ent.json()["estado"] == "ENTREGADO"


def test_duplicate_staff_order_is_flagged(ctx):
    client, _, ids, p = ctx
    crear(client, ids, p["Taco al pastor"], cantidad=2, origen="chat")
    dup = crear(client, ids, p["Taco al pastor"], cantidad=2, origen="personal", es_staff=True)
    assert dup.status_code == 201
    assert dup.json()["posible_duplicado"] is True
    otro = crear(client, ids, p["Taco al pastor"], cantidad=3, origen="personal", es_staff=True)
    assert otro.json()["posible_duplicado"] is False


def test_order_rate_limit_applies(ctx):
    client, engine, ids, p = ctx
    with Session(engine) as session:
        negocio = session.get(db.NegocioT, ids["negocio"])
        negocio.config_json = {**negocio.config_json, "pedidos_max_por_minuto": 2}
        session.add(negocio)
        session.commit()
    assert crear(client, ids, p["Taco al pastor"]).status_code == 201
    assert crear(client, ids, p["Taco al pastor"], cantidad=2).status_code == 201
    assert crear(client, ids, p["Taco al pastor"], cantidad=3).status_code == 429


def _variante_y_extra(engine, producto_id, otro_producto_id):
    with Session(engine) as session:
        variante = db.VarianteT(producto_id=producto_id, nombre="Grande", precio_cents=3500)
        extra = db.ModificadorT(producto_id=producto_id, nombre="Queso", precio_extra_cents=500)
        ajena = db.VarianteT(producto_id=otro_producto_id, nombre="Ajena", precio_cents=1)
        session.add_all([variante, extra, ajena])
        session.commit()
        return variante.id, extra.id, ajena.id


def _item(producto, **extra):
    return {"producto_id": producto, "cantidad": 1, **extra}


def test_staff_first_order_needs_manual_acceptance(ctx):
    client, _, ids, p = ctx
    r = crear(client, ids, p["Taco al pastor"], origen="personal", es_staff=True)
    assert r.json()["estado"] == "PENDIENTE"


def test_confirmation_product_needs_manual_acceptance_for_staff_too(ctx):
    client, engine, ids, p = ctx
    primero = crear(client, ids, p["Taco al pastor"]).json()
    client.post(f"/pedidos/{primero['id']}/aceptar", headers=staff(ids))
    with Session(engine) as session:
        prod = session.get(db.ProductoT, p["Taco al pastor"])
        prod.requiere_confirmacion = True
        session.add(prod)
        session.commit()
    assert crear(client, ids, p["Taco al pastor"]).json()["estado"] == "PENDIENTE"
    r = crear(client, ids, p["Taco al pastor"], origen="personal", es_staff=True)
    assert r.json()["estado"] == "PENDIENTE"


def test_variant_and_modifier_prices_are_used_and_frozen(ctx):
    client, engine, ids, p = ctx
    otro = next(v for k, v in p.items() if v != p["Taco al pastor"])
    variante, extra, ajena = _variante_y_extra(engine, p["Taco al pastor"], otro)
    body = {
        "origen": "chat",
        "participante_id": ids["participante"],
        "items": [_item(p["Taco al pastor"], variante_id=variante, modificadores=[extra])],
    }
    r = client.post(f"/sesiones/{ids['sesion']}/pedidos", json=body)
    assert r.json()["total_cents"] == 4000
    client.post(f"/pedidos/{r.json()['id']}/aceptar", headers=staff(ids))
    with Session(engine) as session:
        assert session.exec(select(db.CargoT)).one().precio_unitario_congelado == 4000
    body["items"] = [_item(p["Taco al pastor"], variante_id=ajena)]
    assert client.post(f"/sesiones/{ids['sesion']}/pedidos", json=body).status_code == 422
    body["items"] = [_item(p["Taco al pastor"], modificadores=[999])]
    assert client.post(f"/sesiones/{ids['sesion']}/pedidos", json=body).status_code == 422


def test_duplicate_compares_variants(ctx):
    client, engine, ids, p = ctx
    otro = next(v for k, v in p.items() if v != p["Taco al pastor"])
    variante, _, _ = _variante_y_extra(engine, p["Taco al pastor"], otro)
    crear(client, ids, p["Taco al pastor"])
    body = {"origen": "personal", "items": [_item(p["Taco al pastor"], variante_id=variante)]}
    r = client.post(f"/sesiones/{ids['sesion']}/pedidos", json=body, headers=staff(ids))
    assert r.json()["posible_duplicado"] is False


def test_accept_twice_creates_one_cargo_set(ctx):
    client, engine, ids, p = ctx
    r = crear(client, ids, p["Taco al pastor"]).json()
    assert client.post(f"/pedidos/{r['id']}/aceptar", headers=staff(ids)).status_code == 200
    assert client.post(f"/pedidos/{r['id']}/aceptar", headers=staff(ids)).status_code == 409
    with Session(engine) as session:
        assert len(session.exec(select(db.CargoT)).all()) == 1


def test_price_change_recalculates_pending_and_notifies(ctx):
    client, engine, ids, p = ctx
    r = crear(client, ids, p["Taco al pastor"], cantidad=2).json()
    with Session(engine) as session:
        prod = session.get(db.ProductoT, p["Taco al pastor"])
        prod.precio_base = 3000
        session.add(prod)
        session.commit()
    assert client.post("/pedidos/recalcular").status_code == 403
    out = client.post("/pedidos/recalcular", headers=staff(ids)).json()
    assert out == [{"pedido_id": r["id"], "sesion_id": ids["sesion"], "total_cents": 6000}]
