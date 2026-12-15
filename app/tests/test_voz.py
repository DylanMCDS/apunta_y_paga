import base64

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers.pedidos import get_session
from app.routers.voz import get_ai_port
from app.services.ai.port import AIResult
from app.services.voz import VozIntent, VozItem

AUDIO = b"RIFF-voz-recording-bytes"
DICTADO = "cuatro de pastor, dos de suadero, una horchata y un jarrito"


class FakeVoz:
    """Recorded transcript + recorded LLM answer: no network, no tokens."""

    demo_data = True

    def __init__(self, intent: VozIntent, transcript: str = DICTADO):
        self.intent = intent
        self.transcript = transcript
        self.audio_seen: list[bytes] = []
        self.prompts: list[str] = []

    def transcribe(self, audio: bytes, *, session_id: str) -> AIResult:
        self.audio_seen.append(audio)
        return AIResult(value=self.transcript, demo_data=True)

    def structured(self, prompt, schema, *, session_id, image=None) -> AIResult:
        self.prompts.append(prompt)
        assert image is None
        return AIResult(value=self.intent, demo_data=True)


@pytest.fixture
def ctx(tmp_path):
    from app.services.seed import seed_database

    engine = create_engine(f"sqlite:///{tmp_path / 'voz.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as session:
        negocio = session.exec(select(db.NegocioT)).first()
        mesa = session.exec(select(db.LugarT).where(db.LugarT.nombre == "Mesa 4")).one()
        cuenta = db.SesionT(lugar_id=mesa.id)
        personal = db.PersonalT(negocio_id=negocio.id, nombre="Mesero demo")
        session.add_all([cuenta, personal])
        session.commit()
        productos = {p.nombre: p.id for p in session.exec(select(db.ProductoT))}
        ids = {"sesion": cuenta.id, "personal": personal.id, "negocio": negocio.id}

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        yield TestClient(app), engine, ids, productos, tmp_path
    finally:
        app.dependency_overrides.pop(get_session, None)
        app.dependency_overrides.pop(get_ai_port, None)
        engine.dispose()


def staff(ids):
    return {"X-Personal-Id": str(ids["personal"])}


def use_ai(fake):
    app.dependency_overrides[get_ai_port] = lambda: fake


def test_demo_dictation_gives_184_draft(ctx):
    client, _, ids, p, _ = ctx
    use_ai(
        FakeVoz(
            VozIntent(
                intencion="pedir",
                items=[
                    VozItem(producto_id=p["Taco al pastor"], texto="pastor", cantidad=4),
                    VozItem(producto_id=p["Taco de suadero"], texto="suadero", cantidad=2),
                    VozItem(producto_id=p["Horchata grande"], texto="horchata", cantidad=1),
                    VozItem(producto_id=p["Jarrito"], texto="jarrito", cantidad=1),
                ],
            )
        )
    )
    res = client.post("/comandas/voz", json={"transcripcion": DICTADO}, headers=staff(ids))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["intencion"] == "pedir"
    assert body["total_cents"] == 18400
    assert [(i["producto_id"], i["cantidad"]) for i in body["items"]] == [
        (p["Taco al pastor"], 4),
        (p["Taco de suadero"], 2),
        (p["Horchata grande"], 1),
        (p["Jarrito"], 1),
    ]
    assert body["items"][0]["precio_unitario_cents"] == 2800
    assert body["candidatos"] == []


def test_unknown_word_returns_candidates_not_price(ctx):
    client, _, ids, p, _ = ctx
    use_ai(
        FakeVoz(
            VozIntent(
                intencion="pedir",
                items=[
                    VozItem(producto_id=p["Taco al pastor"], texto="pastor", cantidad=1),
                    VozItem(producto_id=None, texto="taco de suaderoo", cantidad=2),
                    VozItem(producto_id=9999, texto="tlayuda", cantidad=1),
                ],
            ),
            "un pastor y dos tacos de suaderoo y una tlayuda",
        )
    )
    body = client.post(
        "/comandas/voz", json={"transcripcion": "x"}, headers=staff(ids)
    ).json()
    assert [i["producto_id"] for i in body["items"]] == [p["Taco al pastor"]]
    assert body["total_cents"] == 2800  # unknown words add nothing
    textos = {c["texto"]: c for c in body["candidatos"]}
    assert set(textos) == {"taco de suaderoo", "tlayuda"}
    suadero = textos["taco de suaderoo"]
    assert suadero["opciones"][0]["producto_id"] == p["Taco de suadero"]
    for candidato in body["candidatos"]:
        assert "precio" not in str(candidato).lower()
        assert all(set(o) == {"producto_id", "nombre"} for o in candidato["opciones"])


def test_se_acabo_marks_sold_out(ctx):
    client, engine, ids, p, _ = ctx
    use_ai(
        FakeVoz(
            VozIntent(
                intencion="agotado",
                items=[VozItem(producto_id=p["Taco de suadero"], texto="suadero")],
            ),
            "se acabó el suadero",
        )
    )
    res = client.post("/comandas/voz", json={"transcripcion": "x"}, headers=staff(ids))
    assert res.status_code == 200, res.text
    assert res.json()["agotado"] == [{"producto_id": p["Taco de suadero"], "nombre": "Taco de suadero"}]
    with Session(engine) as session:
        assert session.get(db.ProductoT, p["Taco de suadero"]).disponible is False
        assert session.get(db.ProductoT, p["Taco al pastor"]).disponible is True
        accion = session.exec(
            select(db.AuditoriaT).where(db.AuditoriaT.accion == "producto.agotado")
        ).all()
        assert len(accion) == 1


def test_audio_is_not_kept(ctx):
    client, _, ids, p, tmp_path = ctx
    fake = FakeVoz(
        VozIntent(
            intencion="pedir",
            items=[VozItem(producto_id=p["Jarrito"], texto="jarrito", cantidad=1)],
        )
    )
    use_ai(fake)
    audio_b64 = base64.b64encode(AUDIO).decode()
    before = {f.name for f in tmp_path.iterdir()}
    res = client.post("/comandas/voz", json={"audio_b64": audio_b64}, headers=staff(ids))
    assert res.status_code == 200, res.text
    assert fake.audio_seen == [AUDIO]  # it was transcribed...
    assert audio_b64 not in res.text and "audio" not in res.json()
    assert {f.name for f in tmp_path.iterdir()} == before  # ...never written to disk
    assert AUDIO not in (tmp_path / "voz.db").read_bytes()  # ...nor to the database
    assert all(AUDIO.decode() not in prompt for prompt in fake.prompts)  # nor sent to the LLM


def test_voice_requires_staff_and_input(ctx):
    client, _, ids, _, _ = ctx
    use_ai(FakeVoz(VozIntent(intencion="pedir", items=[])))
    assert client.post("/comandas/voz", json={"transcripcion": "hola"}).status_code in (401, 403)
    assert client.post("/comandas/voz", json={}, headers=staff(ids)).status_code == 422
    both = {"transcripcion": "a", "audio_b64": "AAAA"}
    assert client.post("/comandas/voz", json=both, headers=staff(ids)).status_code == 422
