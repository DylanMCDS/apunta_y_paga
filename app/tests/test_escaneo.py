import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers import escaneos
from app.routers.webhooks import get_session
from app.services import escaneo
from app.services.ai import FakeAI
from app.services.seed import seed_database
from app.services.staff_auth import Principal

JPEG = b"\xff\xd8\xff\xe0fake-jpeg"


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def body(*names):
    return {"archivos": [{"nombre": n, "tipo": "image/jpeg", "contenido_b64": b64(JPEG)} for n in names]}


def scan(secciones=(), combos=(), dudas=()):
    return {"secciones": list(secciones), "combos": list(combos), "dudas": list(dudas)}


def prod(nombre, precio=5000, **extra):
    return {"nombre": nombre, "precio_cents": precio, **extra}


@pytest.fixture
def api(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'escaneo.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as s:
        negocio_id = s.exec(select(db.NegocioT)).first().id
    monkeypatch.setattr(escaneo.service, "STORAGE", tmp_path / "tmp-escaneos")
    state = {"rol": "dueño", "fake": FakeAI()}

    def session():
        with Session(engine) as s:
            yield s

    def principal():
        return Principal(personal_id=1, negocio_id=negocio_id, rol=state["rol"])

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[escaneos.Manager.dependency] = principal
    app.dependency_overrides[escaneos.get_ai_port] = lambda: state["fake"]
    try:
        yield TestClient(app), engine, state, negocio_id
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def run(api, response, names=("menu1.jpg",)):
    client, _, state, _ = api
    state["fake"] = FakeAI({escaneo.PROMPT: response})
    return client.post("/menu/escaneos", json=body(*names))


def test_scan_produces_draft_in_revision(api):
    client, engine, _state, negocio_id = api
    r = run(
        api,
        scan(
            secciones=[{"nombre": "Tacos", "productos": [prod("Taco al pastor", 3500, variantes=[{"nombre": "Orden", "precio_cents": 9000}])]}],
            combos=[{"nombre": "Combo pastor", "precio_cents": 12000, "incluye": ["Taco al pastor"]}],
        ),
    )
    assert r.status_code == 201
    data = r.json()
    assert data["estado"] == "EN_REVISION"
    assert data["borrador"]["secciones"][0]["productos"][0]["nombre"] == "Taco al pastor"
    assert data["borrador"]["combos"][0]["nombre"] == "Combo pastor"
    with Session(engine) as s:
        row = s.get(escaneo.EscaneoT, data["id"])
        assert row.estado == "EN_REVISION" and row.negocio_id == negocio_id
    assert client.get(f"/menu/escaneos/{data['id']}").json()["estado"] == "EN_REVISION"
    stored = list(Path(escaneo.service.STORAGE, str(data["id"])).iterdir())
    assert len(stored) == 1
    escaneo.descartar_archivos(data["id"])
    assert not Path(escaneo.service.STORAGE, str(data["id"])).exists()


def test_scan_rejects_bad_input_and_non_managers(api):
    client, _, _state, _ = api
    bad = {"archivos": [{"nombre": "x.exe", "tipo": "application/x-msdownload", "contenido_b64": b64(b"MZ")}]}
    assert client.post("/menu/escaneos", json=bad).status_code == 422
    assert client.post("/menu/escaneos", json={"archivos": []}).status_code == 422
    big = {"archivos": [{"nombre": "a.jpg", "tipo": "image/jpeg", "contenido_b64": b64(b"0" * (escaneo.service.MAX_BYTES + 1))}]}
    assert client.post("/menu/escaneos", json=big).status_code == 413
    # the real role gate (no override) refuses an anonymous caller
    app.dependency_overrides.pop(escaneos.Manager.dependency)
    assert client.post("/menu/escaneos", json=body("a.jpg")).status_code == 401


def test_illegible_price_becomes_duda(api):
    r = run(
        api,
        scan(
            secciones=[
                {
                    "nombre": "Bebidas",
                    "productos": [
                        prod("Agua de horchata", None, precio_texto="$1?5", pagina=2, region="abajo-izquierda"),
                        prod("Refresco", 99999999),
                        prod("Cerveza", 4500),
                    ],
                }
            ]
        ),
    )
    dudas = r.json()["dudas"]
    horchata = [d for d in dudas if d["producto"] == "Agua de horchata"]
    assert horchata and horchata[0]["pagina"] == 2 and horchata[0]["region"] == "abajo-izquierda"
    assert "precio" in horchata[0]["motivo"].lower()
    assert any(d["producto"] == "Refresco" and "rango" in d["motivo"].lower() for d in dudas)
    assert not any(d["producto"] == "Cerveza" for d in dudas)


def test_duplicate_names_are_flagged(api):
    r = run(
        api,
        scan(
            secciones=[
                {"nombre": "Tacos", "productos": [prod("Taco al Pastor"), prod("taco al pastor ")]},
                {"nombre": "Postres", "productos": []},
                {"nombre": "Platos", "productos": [prod("Arrachera", None, variantes=[{"nombre": "Chica"}])]},
            ]
        ),
    )
    motivos = [d["motivo"].lower() for d in r.json()["dudas"]]
    assert any("duplicado" in m for m in motivos)
    assert any("sección vacía" in m for m in motivos)
    assert any("variante" in m for m in motivos)


def test_allergens_are_never_inferred(api):
    r = run(
        api,
        scan(secciones=[{"nombre": "Entradas", "productos": [prod("Queso fundido", 8900, alergenos=["lácteo", "gluten"])]}]),
    )
    data = r.json()
    p = data["borrador"]["secciones"][0]["productos"][0]
    assert "alergenos" not in p and "alergenos_declarados" not in p
    sug = p["sugerencias"]
    assert sug["tipo"]["estado"] == "por_confirmar" and sug["tipo"]["valor"]
    assert sug["alias"]["estado"] == "por_confirmar"
    assert sug["etiquetas"]["estado"] == "por_confirmar"
    assert not any("alerg" in k for k in sug)
    assert "lácteo" not in str(data["borrador"]) and "gluten" not in str(data["borrador"])


def test_idea_example_keeps_notes_confidence_modifiers_schedules(api):
    r = run(
        api,
        {
            "secciones": [
                {"nombre": "Tacos", "nota": "Incluyen cebolla", "productos": [prod("Gringa", 4500, confianza=0.91, region=[120, 340, 260, 380])]}
            ],
            "modificadores_detectados": [{"nombre": "Extra queso", "precio_extra_cents": 1000, "aplica_a": ["Gringa"]}],
            "horarios": [{"seccion": "Desayunos", "hasta": "12:00"}],
            "combos": [],
            "dudas": [{"texto": "Precio ilegible en 'Campechano'", "pagina": 1, "region": [120, 340, 260, 380]}],
        },
    )
    assert r.status_code == 201
    data = r.json()
    sec = data["borrador"]["secciones"][0]
    assert sec["nota"] == "Incluyen cebolla" and sec["productos"][0]["confianza"] == 0.91
    assert data["borrador"]["modificadores_detectados"][0]["aplica_a"] == ["Gringa"]
    assert data["borrador"]["horarios"][0]["hasta"] == "12:00"
    assert data["dudas"][0]["region"] == [120, 340, 260, 380] and "Campechano" in data["dudas"][0]["motivo"]


def test_combo_without_or_bad_price_becomes_duda(api):
    r = run(
        api,
        scan(combos=[{"nombre": "Combo A", "precio_cents": None, "incluye": []}, {"nombre": "Combo B", "precio_cents": 1, "incluye": []}]),
    )
    dudas = r.json()["dudas"]
    assert any(d["producto"] == "Combo A" and "precio" in d["motivo"].lower() for d in dudas)
    assert any(d["producto"] == "Combo B" and "rango" in d["motivo"].lower() for d in dudas)


def test_content_must_match_declared_type(api):
    client = api[0]
    fake_png = {"archivos": [{"nombre": "a.png", "tipo": "image/png", "contenido_b64": b64(b"not a png at all")}]}
    assert client.post("/menu/escaneos", json=fake_png).status_code == 422
    html = {"archivos": [{"nombre": "a.jpg", "tipo": "image/jpeg", "contenido_b64": b64(b"<html>x</html>")}]}
    assert client.post("/menu/escaneos", json=html).status_code == 422
    real_png = {"archivos": [{"nombre": "a.png", "tipo": "image/png", "contenido_b64": b64(b"\x89PNG\r\n\x1a\nxx")}]}
    assert client.post("/menu/escaneos", json=real_png).status_code == 422  # vision port only labels JPEG


def test_failures_are_terminal_and_clean_up(api, monkeypatch):
    client, engine, state, _ = api
    root = Path(escaneo.service.STORAGE)

    class Boom:
        def structured(self, *a, **k):
            raise escaneo.service.AIError("down")

    state["fake"] = Boom()
    r = client.post("/menu/escaneos", json=body("a.jpg"))
    assert r.status_code == 502 and "escaneo " in r.json()["detail"]
    assert not root.exists() or not list(root.iterdir())
    with Session(engine) as s:
        assert [e.estado for e in s.exec(select(escaneo.EscaneoT)).all()] == ["FALLIDO"]

    def no_write(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(escaneo.service, "_store", no_write)
    r = client.post("/menu/escaneos", json=body("b.jpg"))
    assert r.status_code == 500
    with Session(engine) as s:
        assert {e.estado for e in s.exec(select(escaneo.EscaneoT)).all()} == {"FALLIDO"}


def _real_image(fmt):
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(buf, fmt)
    return buf.getvalue()


def _post(client, nombre, tipo, data):
    return client.post("/menu/escaneos", json={"archivos": [{"nombre": nombre, "tipo": tipo, "contenido_b64": b64(data)}]})


def test_png_and_webp_photos_reach_revision_as_jpeg(api):
    client = api[0]
    for nombre, tipo, fmt in (("a.png", "image/png", "PNG"), ("a.webp", "image/webp", "WEBP")):
        r = _post(client, nombre, tipo, _real_image(fmt))
        assert r.status_code == 201 and r.json()["estado"] == "EN_REVISION", r.text


def test_pdf_with_page_image_reaches_revision(api):
    client = api[0]
    pdf = b"%PDF-1.4\n1 0 obj\n<< /Filter /DCTDecode >>\nstream\n" + _real_image("JPEG") + b"\nendstream\nendobj\n%%EOF"
    r = _post(client, "menu.pdf", "application/pdf", pdf)
    assert r.status_code == 201 and r.json()["estado"] == "EN_REVISION", r.text
    assert _post(client, "x.pdf", "application/pdf", b"%PDF-1.4\nno images").status_code == 422


def _text_pdf(pages=1, box="0 0 612 792"):
    objs = []
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(pages))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode())
    for i in range(pages):
        content = b"BT /F1 24 Tf 50 700 Td (Tacos al pastor 45) Tj ET"
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [{box}] /Contents {4 + 2 * i} 0 R "
            f"/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>".encode()
        )
        objs.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
    out, offs = b"%PDF-1.4\n", []
    for n, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % n + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offs)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)


def test_text_vector_pdf_is_rasterized_to_jpeg_pages(api):
    from app.services.escaneo import service

    pages = service._to_jpeg_pages("application/pdf", _text_pdf(2))
    assert len(pages) == 2 and all(p.startswith(b"\xff\xd8\xff") for p in pages)
    r = _post(api[0], "menu.pdf", "application/pdf", _text_pdf())
    assert r.status_code == 201 and r.json()["estado"] == "EN_REVISION", r.text


def test_oversized_pdf_page_is_refused_before_rendering(api, monkeypatch):
    import pypdfium2 as pdfium

    from app.services.escaneo import service
    from app.services.escaneo.service import EscaneoRefused

    calls = []
    monkeypatch.setattr(pdfium.PdfPage, "render", lambda self, *a, **k: calls.append(1))
    for box in ("0 0 20000 20000", "0 0 200000 10", "0 0 10 200000"):
        with pytest.raises(EscaneoRefused) as exc:
            service._to_jpeg_pages("application/pdf", _text_pdf(box=box))
        assert exc.value.status == 422
    assert calls == []
    r = _post(api[0], "big.pdf", "application/pdf", _text_pdf(box="0 0 20000 20000"))
    assert r.status_code == 422, r.text


def test_refuses_too_many_pages_without_rendering(api, monkeypatch):
    import pypdfium2 as pdfium

    from app.services.escaneo import service
    from app.services.escaneo.service import EscaneoRefused

    calls = []
    monkeypatch.setattr(pdfium.PdfPage, "render", lambda self, *a, **k: calls.append(1))
    with pytest.raises(EscaneoRefused) as exc:
        service._to_jpeg_pages("application/pdf", _text_pdf(service.MAX_FILES + 1))
    assert exc.value.status == 422 and calls == []
    # Pages already taken by earlier files of the same scan count against the limit.
    budget = service._RasterBudget()
    budget.pages = 1
    with pytest.raises(EscaneoRefused):
        service._to_jpeg_pages("application/pdf", _text_pdf(2), budget)
    assert calls == []


def test_refuses_when_total_pixel_budget_exceeded(api, monkeypatch):
    import pypdfium2 as pdfium

    from app.services.escaneo import service
    from app.services.escaneo.service import EscaneoRefused

    calls = []
    monkeypatch.setattr(pdfium.PdfPage, "render", lambda self, *a, **k: calls.append(1))
    one_page = 612 * 792 * service._PDF_SCALE**2
    monkeypatch.setattr(service, "MAX_TOTAL_PIXELS", one_page * 2.5)
    budget = service._RasterBudget()
    with pytest.raises(EscaneoRefused) as exc:  # 3 pages, each fine alone, too many together
        service._to_jpeg_pages("application/pdf", _text_pdf(3), budget)
    assert exc.value.status == 422 and calls == []
    # Several PDFs of one scan share the budget: the second is refused before any page renders.
    monkeypatch.undo()
    monkeypatch.setattr(service, "MAX_TOTAL_PIXELS", one_page * 2.5)
    real = pdfium.PdfPage.render

    def counting(self, *a, **k):
        calls.append(1)
        return real(self, *a, **k)

    monkeypatch.setattr(pdfium.PdfPage, "render", counting)
    budget = service._RasterBudget()
    service._to_jpeg_pages("application/pdf", _text_pdf(2), budget)
    n = len(calls)
    assert n == 2
    with pytest.raises(EscaneoRefused):
        service._to_jpeg_pages("application/pdf", _text_pdf(1), budget)
    assert len(calls) == n


def test_concurrent_pdf_renders_are_serialized(api, monkeypatch):
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    from app.services.escaneo import service

    real = service._pdf_pages_locked
    state = {"now": 0, "max": 0}
    guard = threading.Lock()

    def probe(data):
        with guard:
            state["now"] += 1
            state["max"] = max(state["max"], state["now"])
        time.sleep(0.02)
        try:
            return real(data)
        finally:
            with guard:
                state["now"] -= 1

    monkeypatch.setattr(service, "_pdf_pages_locked", probe)
    pdf = _text_pdf(2)
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: service._to_jpeg_pages("application/pdf", pdf), range(8)))
    assert state["max"] == 1
    assert all(len(r) == 2 and all(p.startswith(b"\xff\xd8\xff") for p in r) for r in results)
