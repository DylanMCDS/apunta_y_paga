from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers.cargos import get_session
from app.services import productos, realtime
from app.services.seed import seed_database

MX = ZoneInfo("America/Mexico_City")
MORNING = datetime(2026, 12, 14, 9, 0, tzinfo=MX)
AFTERNOON = datetime(2026, 12, 14, 13, 0, tzinfo=MX)


@pytest.fixture
def menu(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'menu.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as session:
        negocio_id = session.exec(select(db.NegocioT)).first().id
        dueno = db.PersonalT(negocio_id=negocio_id, nombre="Ana", rol="dueño")
        mesero = db.PersonalT(negocio_id=negocio_id, nombre="Beto", rol="operador")
        mesa = session.exec(select(db.LugarT).where(db.LugarT.nombre == "Mesa 4")).one()
        cuenta = db.SesionT(lugar_id=mesa.id)
        session.add_all([dueno, mesero, cuenta])
        session.commit()
        ids = (negocio_id, dueno.id, mesero.id, cuenta.id)

    clock = {"now": MORNING}
    monkeypatch.setattr(productos, "ahora", lambda: clock["now"])

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        yield TestClient(app), engine, clock, *ids
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()


def staff(personal_id):
    return {"X-Personal-Id": str(personal_id)}


def nuevo(client, negocio_id, dueno, **extra):
    body = {"nombre": "Chilaquiles", "tipo": "comida", "precio_base": 9000, **extra}
    response = client.post(
        f"/negocios/{negocio_id}/productos", json=body, headers=staff(dueno)
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def nombres(client, negocio_id):
    response = client.get(f"/negocios/{negocio_id}/menu")
    assert response.status_code == 200, response.text
    return {
        p["nombre"] for seccion in response.json()["secciones"] for p in seccion["productos"]
    }


def test_price_edit_writes_history_and_keeps_frozen_cargos(menu):
    client, engine, _, negocio_id, dueno, mesero, sesion_id = menu
    producto_id = nuevo(client, negocio_id, dueno)
    order = client.post(
        f"/sesiones/{sesion_id}/cargos",
        json={"lineas": [{"producto_id": producto_id, "cantidad": 2}]},
    )
    assert order.status_code in (200, 201), order.text

    denied = client.patch(
        f"/productos/{producto_id}", json={"precio_base": 12000}, headers=staff(mesero)
    )
    assert denied.status_code == 403
    edit = client.patch(
        f"/productos/{producto_id}",
        json={"precio_base": 12000, "destacado_casa": True},
        headers=staff(dueno),
    )
    assert edit.status_code == 200, edit.text
    assert edit.json()["precio_base"] == 12000

    with Session(engine) as session:
        history = session.exec(
            select(db.HistorialPrecioT).where(db.HistorialPrecioT.producto_id == producto_id)
        ).all()
        assert [
            (h.precio_anterior, h.precio_nuevo, h.cambiado_por_personal_id) for h in history
        ] == [(9000, 12000, dueno)]
        cargos = session.exec(
            select(db.CargoT).where(db.CargoT.producto_id == producto_id)
        ).all()
        assert [c.precio_unitario_congelado for c in cargos] == [9000]
        audited = session.exec(select(db.AuditoriaT)).all()
        assert any(a.accion == "producto.editado" for a in audited)

    client.post(
        f"/sesiones/{sesion_id}/cargos",
        json={"lineas": [{"producto_id": producto_id, "cantidad": 1}]},
    )
    with Session(engine) as session:
        prices = sorted(
            c.precio_unitario_congelado
            for c in session.exec(select(db.CargoT).where(db.CargoT.producto_id == producto_id))
        )
        assert prices == [9000, 12000]


def test_sold_out_disappears_from_menu_immediately(menu):
    client, _, _, negocio_id, dueno, _, _ = menu
    producto_id = nuevo(client, negocio_id, dueno)
    assert "Chilaquiles" in nombres(client, negocio_id)

    subscription = realtime.subscribe(f"negocio:{negocio_id}")
    try:
        response = client.post(
            f"/productos/{producto_id}/disponibilidad",
            json={"disponible": False},
            headers=staff(dueno),
        )
        assert response.status_code == 200, response.text
        event = subscription.queue.get_nowait()
    finally:
        subscription.close()
    assert event["tipo"] == "producto_agotado"
    assert event["detalle"]["producto_id"] == producto_id
    assert "Chilaquiles" not in nombres(client, negocio_id)

    client.post(
        f"/productos/{producto_id}/disponibilidad",
        json={"disponible": True},
        headers=staff(dueno),
    )
    assert "Chilaquiles" in nombres(client, negocio_id)


def test_breakfast_hidden_after_noon(menu):
    client, _, clock, negocio_id, dueno, _, _ = menu
    nuevo(client, negocio_id, dueno, horario_desde="07:00", horario_hasta="12:00")
    clock["now"] = MORNING
    assert "Chilaquiles" in nombres(client, negocio_id)
    clock["now"] = AFTERNOON
    assert "Chilaquiles" not in nombres(client, negocio_id)


def test_menu_of_the_day_expires(menu):
    client, _, clock, negocio_id, dueno, _, _ = menu
    producto_id = nuevo(client, negocio_id, dueno)
    expires = (MORNING + timedelta(hours=6)).isoformat()
    edit = client.patch(
        f"/productos/{producto_id}",
        json={"vigente_hasta": expires, "precio_a_confirmar": True},
        headers=staff(dueno),
    )
    assert edit.status_code == 200, edit.text
    assert "Chilaquiles" in nombres(client, negocio_id)
    clock["now"] = AFTERNOON + timedelta(hours=3)
    assert "Chilaquiles" not in nombres(client, negocio_id)


def test_menu_nests_sections_variants_and_modifiers(menu):
    client, _, _, negocio_id, dueno, _, _ = menu
    seccion = client.post(
        f"/negocios/{negocio_id}/secciones",
        json={"nombre": "Desayunos", "orden": 1},
        headers=staff(dueno),
    )
    assert seccion.status_code == 201, seccion.text
    producto_id = nuevo(client, negocio_id, dueno, seccion_id=seccion.json()["id"])
    variante = client.post(
        f"/productos/{producto_id}/variantes",
        json={"nombre": "Grande", "precio_cents": 11000},
        headers=staff(dueno),
    )
    assert variante.status_code == 201
    modificador = client.post(
        f"/productos/{producto_id}/modificadores",
        json={"nombre": "Huevo", "precio_extra_cents": 1500},
        headers=staff(dueno),
    )
    assert modificador.status_code == 201
    body = client.get(f"/negocios/{negocio_id}/menu").json()
    desayunos = next(s for s in body["secciones"] if s["nombre"] == "Desayunos")
    producto = desayunos["productos"][0]
    assert [v["nombre"] for v in producto["variantes"]] == ["Grande"]
    assert [m["nombre"] for m in producto["modificadores"]] == ["Huevo"]


def test_foreign_section_and_null_required_fields_are_refused(menu):
    client, engine, _, negocio_id, dueno, _, _ = menu
    with Session(engine) as session:
        otro = db.NegocioT(nombre="Otro", giro="cafe")
        session.add(otro)
        session.commit()
        ajena = db.SeccionMenuT(negocio_id=otro.id, nombre="Ajena", orden=0)
        session.add(ajena)
        session.commit()
        ajena_id = ajena.id
    body = {"nombre": "Torta", "tipo": "comida", "precio_base": 5000}
    created = client.post(
        f"/negocios/{negocio_id}/productos", json={**body, "seccion_id": ajena_id}, headers=staff(dueno)
    )
    assert created.status_code == 422
    null_name = client.post(
        f"/negocios/{negocio_id}/productos", json={**body, "nombre": None}, headers=staff(dueno)
    )
    assert null_name.status_code == 422
    producto_id = nuevo(client, negocio_id, dueno)
    for patch in ({"seccion_id": ajena_id}, {"nombre": None}, {"precio_base": None}, {"activo": None}):
        response = client.patch(f"/productos/{producto_id}", json=patch, headers=staff(dueno))
        assert response.status_code == 422, (patch, response.text)


def test_nuevo_hasta_edit_serializes_audit(menu):
    client, engine, _, negocio_id, dueno, _, _ = menu
    producto_id = nuevo(client, negocio_id, dueno)
    until = (MORNING + timedelta(days=7)).isoformat()
    response = client.patch(
        f"/productos/{producto_id}", json={"nuevo_hasta": until}, headers=staff(dueno)
    )
    assert response.status_code == 200, response.text
    with Session(engine) as session:
        edits = [a for a in session.exec(select(db.AuditoriaT)) if a.accion == "producto.editado"]
        assert edits and "nuevo_hasta" in str(edits[-1].detalle)


def test_non_editor_and_other_business_are_denied_on_every_write(menu):
    client, engine, _, negocio_id, dueno, mesero, _ = menu
    producto_id = nuevo(client, negocio_id, dueno)
    seccion_id = client.post(
        f"/negocios/{negocio_id}/secciones", json={"nombre": "S"}, headers=staff(dueno)
    ).json()["id"]
    with Session(engine) as session:
        otro = db.NegocioT(nombre="Otro", giro="cafe")
        session.add(otro)
        session.commit()
        foraneo = db.PersonalT(negocio_id=otro.id, nombre="Zed", rol="dueño")
        session.add(foraneo)
        session.commit()
        foraneo_id = foraneo.id
    for who, code in ((mesero, 403), (foraneo_id, 401), (None, 401)):
        headers = staff(who) if who else {}
        assert client.get(f"/negocios/{negocio_id}/productos", headers=headers).status_code == code
        assert client.patch(f"/secciones/{seccion_id}", json={"nombre": "X"}, headers=headers).status_code == code
        assert client.delete(f"/secciones/{seccion_id}", headers=headers).status_code == code
        assert client.post(f"/productos/{producto_id}/variantes", json={"nombre": "V"}, headers=headers).status_code == code


def test_section_variant_modifier_update_delete_and_admin_list(menu):
    client, _, _, negocio_id, dueno, _, _ = menu
    producto_id = nuevo(client, negocio_id, dueno)
    seccion_id = client.post(
        f"/negocios/{negocio_id}/secciones", json={"nombre": "Viejo"}, headers=staff(dueno)
    ).json()["id"]
    renamed = client.patch(f"/secciones/{seccion_id}", json={"nombre": "Nuevo"}, headers=staff(dueno))
    assert renamed.status_code == 200 and renamed.json()["nombre"] == "Nuevo"
    assert client.patch(f"/secciones/{seccion_id}", json={"nombre": None}, headers=staff(dueno)).status_code == 422

    variante_id = client.post(
        f"/productos/{producto_id}/variantes", json={"nombre": "Chica"}, headers=staff(dueno)
    ).json()["id"]
    modificador_id = client.post(
        f"/productos/{producto_id}/modificadores", json={"nombre": "Queso"}, headers=staff(dueno)
    ).json()["id"]
    v = client.patch(f"/variantes/{variante_id}", json={"nombre": "Grande", "precio_cents": 1}, headers=staff(dueno))
    assert v.status_code == 200 and v.json()["nombre"] == "Grande"
    m = client.patch(f"/modificadores/{modificador_id}", json={"precio_extra_cents": 700}, headers=staff(dueno))
    assert m.status_code == 200 and m.json()["precio_extra_cents"] == 700

    client.post(f"/productos/{producto_id}/disponibilidad", json={"disponible": False}, headers=staff(dueno))
    admin = client.get(f"/negocios/{negocio_id}/productos", headers=staff(dueno))
    assert admin.status_code == 200
    row = next(p for p in admin.json() if p["id"] == producto_id)
    assert row["disponible"] is False and [x["nombre"] for x in row["variantes"]] == ["Grande"]

    assert client.delete(f"/variantes/{variante_id}", headers=staff(dueno)).status_code == 204
    assert client.delete(f"/modificadores/{modificador_id}", headers=staff(dueno)).status_code == 204
    assert client.delete(f"/variantes/{variante_id}", headers=staff(dueno)).status_code == 404
    row = next(p for p in client.get(f"/negocios/{negocio_id}/productos", headers=staff(dueno)).json() if p["id"] == producto_id)
    assert row["variantes"] == [] and row["modificadores"] == []


def test_sold_out_event_reaches_waiting_subscriber(menu):
    import asyncio

    import httpx

    client, _, _, negocio_id, dueno, _, _ = menu
    producto_id = nuevo(client, negocio_id, dueno)

    async def run():
        subscription = realtime.subscribe(f"negocio:{negocio_id}")
        waiter = asyncio.create_task(subscription.get())
        await asyncio.sleep(0)  # the subscriber is already waiting on its queue
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as http:
                response = await http.post(
                    f"/productos/{producto_id}/disponibilidad",
                    json={"disponible": False},
                    headers=staff(dueno),
                )
            assert response.status_code == 200, response.text
            return await asyncio.wait_for(waiter, timeout=2)
        finally:
            subscription.close()

    event = asyncio.run(run())
    assert event["tipo"] == "producto_agotado" and event["detalle"]["producto_id"] == producto_id
