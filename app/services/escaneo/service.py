"""Menu scan: files -> vision model (schema-validated) -> checks -> suggestions -> EN_REVISION.

The LLM reads, code decides: prices are checked numerically, duplicates by normalized name,
and allergens are never suggested (only the owner declares them)."""

import base64
import binascii
import io
import re
import shutil
import tempfile
import threading
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from sqlalchemy import JSON, Column
from sqlmodel import Field as SField
from sqlmodel import Session, SQLModel

from app.services.ai.port import AIError

STORAGE = Path(tempfile.gettempdir()) / "apy_escaneos"
MAX_FILES = 10
MAX_BYTES = 8 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "application/pdf": ".pdf"}
# The vision port (ai/claude.py) labels every image image/jpeg, so PNG/WEBP/PDF are normalized to JPEG pages
# here before they reach it. Content is checked by signature, not by declared MIME.
_SIGNATURES = {
    "image/jpeg": lambda b: b.startswith(b"\xff\xd8\xff"),
    "image/png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
    "application/pdf": lambda b: b.startswith(b"%PDF-"),
}
MIN_PRICE_CENTS = 500  # $5
MAX_PRICE_CENTS = 500_000  # $5,000

PROMPT = (
    "Lee esta foto o página de un menú de restaurante en México y devuelve sus secciones, "
    "productos (nombre, descripción, precio en centavos, variantes, modificadores, horario), "
    "combos y dudas. Si un precio no se lee, deja precio_cents vacío y copia el texto en "
    "precio_texto. No inventes datos ni alérgenos."
)


# --- vision schema (idea §8.1) -------------------------------------------------------------
class VVariante(BaseModel):
    nombre: str
    precio_cents: int | None = None


class VModificador(BaseModel):
    nombre: str
    precio_extra_cents: int = 0


Region = str | list[int] | None  # idea §8.1 gives a [x1, y1, x2, y2] box; a text zone is also accepted


class VProducto(BaseModel):
    nombre: str
    descripcion: str | None = None
    precio_cents: int | None = None
    precio_texto: str | None = None
    variantes: list[VVariante] = Field(default_factory=list)
    modificadores: list[VModificador] = Field(default_factory=list)
    horario_desde: str | None = None
    horario_hasta: str | None = None
    pagina: int | None = None
    region: Region = None
    confianza: float | None = None


class VSeccion(BaseModel):
    nombre: str
    nota: str | None = None
    productos: list[VProducto] = Field(default_factory=list)


class VCombo(BaseModel):
    nombre: str
    precio_cents: int | None = None
    incluye: list[str] = Field(default_factory=list)


class VModDetectado(BaseModel):
    nombre: str
    precio_extra_cents: int = 0
    aplica_a: list[str] = Field(default_factory=list)


class VHorario(BaseModel):
    seccion: str
    desde: str | None = None
    hasta: str | None = None


class VDuda(BaseModel):
    motivo: str = Field(validation_alias=AliasChoices("motivo", "texto"))
    producto: str | None = None
    pagina: int | None = None
    region: Region = None


class VisionMenu(BaseModel):
    """Extra keys the model may add (e.g. alergenos) are dropped here on purpose."""

    model_config = ConfigDict(extra="ignore")
    secciones: list[VSeccion] = Field(default_factory=list)
    combos: list[VCombo] = Field(default_factory=list)
    modificadores_detectados: list[VModDetectado] = Field(default_factory=list)
    horarios: list[VHorario] = Field(default_factory=list)
    dudas: list[VDuda] = Field(default_factory=list)


# --- table ---------------------------------------------------------------------------------
class EscaneoT(SQLModel, table=True):
    __tablename__ = "menu_escaneo"
    id: int | None = SField(default=None, primary_key=True)
    negocio_id: int = SField(index=True)
    personal_id: int | None = None
    estado: str = "PROCESANDO"  # PROCESANDO | EN_REVISION | FALLIDO
    borrador: dict = SField(default_factory=dict, sa_column=Column(JSON))
    dudas: list = SField(default_factory=list, sa_column=Column(JSON))
    error: str | None = None
    creado_en: datetime = SField(default_factory=lambda: datetime.now(UTC))


class EscaneoRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


# --- files ---------------------------------------------------------------------------------
def _decode(archivos: list[dict]) -> list[tuple[str, bytes, str]]:
    if not archivos:
        raise EscaneoRefused(422, "Sube al menos una foto o un PDF del menú")
    if len(archivos) > MAX_FILES:
        raise EscaneoRefused(422, f"Máximo {MAX_FILES} archivos por escaneo")
    out = []
    budget = _RasterBudget()
    for a in archivos:
        ext = ALLOWED_TYPES.get(a.get("tipo", ""))
        if ext is None:
            raise EscaneoRefused(422, "Solo se aceptan fotos (JPG, PNG, WEBP) o PDF")
        try:
            data = base64.b64decode(a.get("contenido_b64", ""), validate=True)
        except (binascii.Error, ValueError):
            raise EscaneoRefused(422, "Archivo ilegible: no es base64 válido") from None
        if not data:
            raise EscaneoRefused(422, "Archivo vacío")
        if len(data) > MAX_BYTES:
            raise EscaneoRefused(413, f"Cada archivo debe pesar menos de {MAX_BYTES // (1024 * 1024)} MB")
        tipo = a["tipo"]
        if not _SIGNATURES[tipo](data):
            raise EscaneoRefused(422, "El archivo no es una foto o PDF válido")
        budget.pages = MAX_FILES - len(out)
        for page in _to_jpeg_pages(tipo, data, budget):
            out.append((a.get("nombre", "menu"), page, ".jpg"))
    if len(out) > MAX_FILES:
        raise EscaneoRefused(422, f"Máximo {MAX_FILES} páginas por escaneo")
    return out


_PDFIUM_LOCK = threading.Lock()
_PDF_SCALE = 2
_MAX_PAGE_SIDE = 6000  # rendered pixels per side
_MAX_PAGE_PIXELS = 16_000_000  # rendered pixels per page (letter at 2x is ~1.9M)
MAX_TOTAL_PIXELS = 40_000_000  # rendered pixels across the whole scan (letter at 2x is ~1.9M)


class _RasterBudget:
    """Scan-wide allowance of rasterized pages/pixels, shared by every PDF of one upload."""

    def __init__(self) -> None:
        self.pages = MAX_FILES
        self.pixels = MAX_TOTAL_PIXELS


_PDF_STREAM = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)


def _pdf_pages(data: bytes, budget: _RasterBudget | None = None) -> list[bytes]:
    """Rasterize every page (text, vector or scanned) to JPEG; capped at MAX_FILES pages.

    PDFium is not thread-safe and the sync route runs in a thread pool: the whole document, page and
    bitmap lifecycle is serialized by one process-wide lock."""
    with _PDFIUM_LOCK:
        return _pdf_pages_locked(data) if budget is None else _pdf_pages_locked(data, budget)


def _pdf_pages_locked(data: bytes, budget: _RasterBudget | None = None) -> list[bytes]:
    budget = budget or _RasterBudget()
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(data)
        try:
            if len(pdf) == 0:
                raise ValueError("empty")
            if len(pdf) > budget.pages:
                raise EscaneoRefused(422, f"Máximo {MAX_FILES} páginas por escaneo")
            # Every page is measured (cheap) before any is rendered: refuse the whole scan, never part of it.
            total = 0
            for page in pdf:
                w, h = page.get_size()
                if not (0 < w * _PDF_SCALE <= _MAX_PAGE_SIDE and 0 < h * _PDF_SCALE <= _MAX_PAGE_SIDE) or (
                    w * h * _PDF_SCALE**2 > _MAX_PAGE_PIXELS
                ):
                    raise EscaneoRefused(422, "Una página del PDF es demasiado grande; exporta el menú en tamaño carta o A4")
                total += w * h * _PDF_SCALE**2
            if total > budget.pixels:
                raise EscaneoRefused(422, "El PDF es demasiado grande en total; sube menos páginas o un tamaño menor")
            budget.pages -= len(pdf)
            budget.pixels -= total
            out = []
            for page in pdf:
                buf = io.BytesIO()
                page.render(scale=_PDF_SCALE).to_pil().convert("RGB").save(buf, "JPEG", quality=90)
                out.append(buf.getvalue())
            return out
        finally:
            pdf.close()
    except EscaneoRefused:
        raise
    except Exception:  # noqa: BLE001
        # Not a well-formed page tree: fall back to the JPEG streams embedded in the file.
        pages = [m for m in _PDF_STREAM.findall(data) if m.startswith(b"\xff\xd8\xff")]
        if not pages:
            raise EscaneoRefused(422, "No pude leer este PDF; revisa que no esté dañado o protegido") from None
        return pages[:MAX_FILES]


def _to_jpeg_pages(tipo: str, data: bytes, budget: _RasterBudget | None = None) -> list[bytes]:
    """The vision port takes JPEG: PNG/WEBP are re-encoded, a PDF is rendered page by page."""
    if tipo == "image/jpeg":
        return [data]
    if tipo == "application/pdf":
        return _pdf_pages(data, budget)
    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as im:
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=90)
    except Exception:  # noqa: BLE001
        raise EscaneoRefused(422, "La imagen está dañada o no se puede leer") from None
    return [buf.getvalue()]


def _dir(escaneo_id: int) -> Path:
    return STORAGE / str(escaneo_id)


def _store(escaneo_id: int, files: list[tuple[str, bytes, str]]) -> None:
    d = _dir(escaneo_id)
    d.mkdir(parents=True, exist_ok=True)
    for i, (_, data, ext) in enumerate(files, 1):
        (d / f"{i:02d}{ext}").write_bytes(data)


def descartar_archivos(escaneo_id: int) -> None:
    """Delete the temporary files; called when the scan is published or discarded."""
    shutil.rmtree(_dir(escaneo_id), ignore_errors=True)


# --- checks and suggestions ----------------------------------------------------------------
def _norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(plain.lower().split())


_BEBIDAS = ("agua", "refresco", "cerveza", "jugo", "cafe", "te ", "limonada", "licuado", "michelada", "mezcal", "tequila", "vino", "horchata", "jamaica")
_POSTRES = ("postre", "pastel", "flan", "helado", "churro", "pay ", "brownie")


def _tipo(nombre: str, seccion: str) -> str:
    text = _norm(f"{nombre} {seccion}") + " "
    if any(k in text for k in _BEBIDAS):
        return "bebida"
    if any(k in text for k in _POSTRES):
        return "postre"
    return "platillo"


def _etiquetas(p: VProducto) -> list[str]:
    text = _norm(f"{p.nombre} {p.descripcion or ''}")
    tags = []
    if any(k in text for k in ("picante", "enchilad", "chile", "habanero")):
        tags.append("picante")
    if any(k in text for k in ("vegetarian", "vegano", "veggie")):
        tags.append("vegetariano")
    return tags


def _por_confirmar(valor) -> dict:
    return {"valor": valor, "estado": "por_confirmar"}


def _sugerencias(p: VProducto, seccion: str) -> dict:
    base = _norm(p.nombre)
    alias = [base] if base != p.nombre else []
    return {
        "tipo": _por_confirmar(_tipo(p.nombre, seccion)),
        "alias": _por_confirmar(alias),
        "etiquetas": _por_confirmar(_etiquetas(p)),
    }  # never "alergenos": only the owner declares them


def _duda(motivo: str, producto: str | None = None, pagina=None, region=None) -> dict:
    return {"motivo": motivo, "producto": producto, "pagina": pagina, "region": region}


def _checks(menu: VisionMenu) -> list[dict]:
    dudas = [d.model_dump() for d in menu.dudas]
    seen: dict[str, str] = {}
    for s in menu.secciones:
        if not s.productos:
            dudas.append(_duda(f"Sección vacía: «{s.nombre}»"))
        for p in s.productos:
            where = {"producto": p.nombre, "pagina": p.pagina, "region": p.region}
            key = _norm(p.nombre)
            if key in seen:
                dudas.append(_duda(f"Nombre duplicado: «{p.nombre}» (también en «{seen[key]}»)", **where))
            else:
                seen[key] = s.nombre
            if p.precio_cents is None:
                if not p.variantes or all(v.precio_cents is None for v in p.variantes):
                    texto = f" (se leyó «{p.precio_texto}»)" if p.precio_texto else ""
                    dudas.append(_duda(f"Falta el precio o no se lee{texto}", **where))
            elif not MIN_PRICE_CENTS <= p.precio_cents <= MAX_PRICE_CENTS:
                dudas.append(_duda(f"Precio fuera de rango: {p.precio_cents / 100:.2f} MXN", **where))
            if p.variantes and p.precio_cents is None:
                dudas.append(_duda("Variante sin precio base: confirma el precio base del producto", **where))
            for v in p.variantes:
                if v.precio_cents is not None and not MIN_PRICE_CENTS <= v.precio_cents <= MAX_PRICE_CENTS:
                    dudas.append(_duda(f"Precio de variante «{v.nombre}» fuera de rango", **where))
    for c in menu.combos:
        where = {"producto": c.nombre}
        if c.precio_cents is None:
            dudas.append(_duda("Falta el precio del combo o no se lee", **where))
        elif not MIN_PRICE_CENTS <= c.precio_cents <= MAX_PRICE_CENTS:
            dudas.append(_duda(f"Precio de combo fuera de rango: {c.precio_cents / 100:.2f} MXN", **where))
    return dudas


def _borrador(menu: VisionMenu) -> dict:
    out = menu.model_dump(exclude={"dudas"})
    for s, raw in zip(menu.secciones, out["secciones"]):
        for p, rp in zip(s.productos, raw["productos"]):
            rp["sugerencias"] = _sugerencias(p, s.nombre)
    return out


def _merge(menus: list[VisionMenu]) -> VisionMenu:
    merged = VisionMenu()
    for m in menus:
        merged.secciones += m.secciones
        merged.combos += m.combos
        merged.modificadores_detectados += m.modificadores_detectados
        merged.horarios += m.horarios
        merged.dudas += m.dudas
    return merged


# --- entry point ---------------------------------------------------------------------------
def crear_escaneo(session: Session, ai, principal, archivos: list[dict]) -> EscaneoT:
    files = _decode(archivos)
    escaneo = EscaneoT(negocio_id=principal.negocio_id, personal_id=principal.personal_id)
    session.add(escaneo)
    session.commit()
    session.refresh(escaneo)

    def fail(status: int, public: str, why: str) -> EscaneoRefused:
        descartar_archivos(escaneo.id)
        escaneo.estado, escaneo.error = "FALLIDO", why
        session.add(escaneo)
        session.commit()
        return EscaneoRefused(status, f"{public} (escaneo {escaneo.id})")

    try:
        _store(escaneo.id, files)
    except OSError as e:
        raise fail(500, "No pudimos guardar las fotos; intenta de nuevo", f"almacenamiento: {type(e).__name__}") from e
    try:
        menus = [
            ai.structured(PROMPT, VisionMenu, session_id=f"escaneo-{escaneo.id}", image=data).value
            for _, data, _ in files
        ]
    except AIError as e:
        raise fail(502, "No pudimos leer el menú; intenta con otra foto", str(e)) from e
    menu = _merge(menus)
    escaneo.dudas = _checks(menu)
    escaneo.borrador = _borrador(menu)
    escaneo.estado = "EN_REVISION"
    session.add(escaneo)
    session.commit()
    session.refresh(escaneo)
    return escaneo
