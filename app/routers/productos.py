from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from app import db
from app.routers.webhooks import get_session
from app.services import auditoria, productos
from app.services.productos import ProductoRefused

router = APIRouter(tags=["productos"])
Db = Annotated[Session, Depends(get_session)]


def staff_id(x_personal_id: Annotated[int | None, Header(alias="X-Personal-Id")] = None) -> int | None:
    """Staff identity seam. Today it trusts a header; the authenticated session of
    APY-047 replaces this one dependency in a follow-up (no auth wiring here)."""
    return x_personal_id


Staff = Annotated[int | None, Depends(staff_id)]


def _refuse(exc: ProductoRefused) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=exc.detail)


class ProductoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str = Field(min_length=1, max_length=120)
    tipo: str = Field(min_length=1, max_length=40)
    precio_base: int = Field(ge=0)
    seccion_id: int | None = None
    descripcion: str | None = None
    alias: list[str] = []
    etiquetas_confirmadas: list[str] = []
    alergenos_declarados: list[str] = []
    destacado_casa: bool = False
    requiere_confirmacion: bool = False
    foto_url: str | None = None
    horario_desde: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    horario_hasta: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    precio_a_confirmar: bool = False
    vigente_hasta: datetime | None = None


class ProductoPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str | None = Field(default=None, min_length=1, max_length=120)
    precio_base: int | None = Field(default=None, ge=0)
    seccion_id: int | None = None
    descripcion: str | None = None
    alias: list[str] | None = None
    etiquetas_confirmadas: list[str] | None = None
    alergenos_declarados: list[str] | None = None
    destacado_casa: bool | None = None
    requiere_confirmacion: bool | None = None
    foto_url: str | None = None
    horario_desde: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    horario_hasta: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    precio_a_confirmar: bool | None = None
    vigente_hasta: datetime | None = None
    activo: bool | None = None
    nuevo_hasta: datetime | None = None


class Disponibilidad(BaseModel):
    disponible: bool


class SeccionIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    orden: int = 0


class SeccionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    orden: int | None = None


class VariantePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    precio_cents: int | None = Field(default=None, ge=0)


class ModificadorPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    precio_extra_cents: int | None = Field(default=None, ge=0)


class VarianteIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    precio_cents: int | None = Field(default=None, ge=0)


class ModificadorIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    precio_extra_cents: int = Field(default=0, ge=0)


def _out(producto: db.ProductoT) -> dict:
    return {
        "id": producto.id, "negocio_id": producto.negocio_id, "nombre": producto.nombre,
        "tipo": producto.tipo, "precio_base": producto.precio_base,
        "disponible": producto.disponible, "activo": producto.activo,
        "destacado_casa": producto.destacado_casa, "seccion_id": producto.seccion_id,
        "precio_a_confirmar": producto.precio_a_confirmar,
        "vigente_hasta": producto.vigente_hasta,
    }


def _owned_editor(session: Session, personal_id: int | None, producto_id: int):
    try:
        producto = productos.get_producto(session, producto_id)
        return producto, productos.require_editor(session, personal_id, producto.negocio_id)
    except ProductoRefused as exc:
        raise _refuse(exc) from exc


@router.get("/negocios/{negocio_id}/menu")
@router.get("/api/negocios/{negocio_id}/menu")
def get_menu(negocio_id: int, session: Db) -> dict:
    if session.get(db.NegocioT, negocio_id) is None:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    return productos.build_menu(session, negocio_id)


@router.post("/negocios/{negocio_id}/productos", status_code=201)
@router.post("/api/negocios/{negocio_id}/productos", status_code=201)
def create_producto(negocio_id: int, body: ProductoIn, session: Db, personal_id: Staff = None) -> dict:
    try:
        personal = productos.require_editor(session, personal_id, negocio_id)
    except ProductoRefused as exc:
        raise _refuse(exc) from exc
    try:
        return _out(productos.create_producto(session, negocio_id, personal, body.model_dump()))
    except ProductoRefused as exc:
        raise _refuse(exc) from exc


@router.patch("/productos/{producto_id}")
@router.patch("/api/productos/{producto_id}")
def patch_producto(producto_id: int, body: ProductoPatch, session: Db, personal_id: Staff = None) -> dict:
    producto, personal = _owned_editor(session, personal_id, producto_id)
    try:
        return _out(productos.edit_producto(session, producto, personal, body.model_dump(exclude_unset=True)))
    except ProductoRefused as exc:
        raise _refuse(exc) from exc


@router.post("/productos/{producto_id}/disponibilidad")
@router.post("/api/productos/{producto_id}/disponibilidad")
async def post_disponibilidad(producto_id: int, body: Disponibilidad, session: Db, personal_id: Staff = None) -> dict:
    # async on purpose: the realtime queues must be fed from the event loop thread.
    producto, personal = _owned_editor(session, personal_id, producto_id)
    producto = productos.set_disponibilidad(session, producto, personal, body.disponible)
    if not body.disponible:
        productos.publish_agotado(producto)
    return _out(producto)


@router.get("/negocios/{negocio_id}/productos")
@router.get("/api/negocios/{negocio_id}/productos")
def list_productos(negocio_id: int, session: Db, personal_id: Staff = None) -> list[dict]:
    try:
        productos.require_editor(session, personal_id, negocio_id)
    except ProductoRefused as exc:
        raise _refuse(exc) from exc
    return productos.build_admin_list(session, negocio_id)


@router.post("/negocios/{negocio_id}/secciones", status_code=201)
@router.post("/api/negocios/{negocio_id}/secciones", status_code=201)
def create_seccion(negocio_id: int, body: SeccionIn, session: Db, personal_id: Staff = None) -> dict:
    try:
        personal = productos.require_editor(session, personal_id, negocio_id)
    except ProductoRefused as exc:
        raise _refuse(exc) from exc
    seccion = db.SeccionMenuT(negocio_id=negocio_id, nombre=body.nombre, orden=body.orden)
    session.add(seccion)
    session.flush()
    auditoria.registrar(session, negocio_id, f"personal:{personal.id}", "seccion.creada", {"seccion_id": seccion.id})
    session.commit()
    return {"id": seccion.id, "nombre": seccion.nombre, "orden": seccion.orden}


@router.delete("/secciones/{seccion_id}", status_code=204)
@router.delete("/api/secciones/{seccion_id}", status_code=204)
def delete_seccion(seccion_id: int, session: Db, personal_id: Staff = None) -> None:
    seccion = session.get(db.SeccionMenuT, seccion_id)
    if seccion is None:
        raise HTTPException(status_code=404, detail="Sección no encontrada")
    try:
        personal = productos.require_editor(session, personal_id, seccion.negocio_id)
    except ProductoRefused as exc:
        raise _refuse(exc) from exc
    for producto in session.exec(
        select(db.ProductoT).where(db.ProductoT.seccion_id == seccion_id)
    ):
        producto.seccion_id = None
        session.add(producto)
    auditoria.registrar(session, seccion.negocio_id, f"personal:{personal.id}", "seccion.borrada", {"seccion_id": seccion_id})
    session.delete(seccion)
    session.commit()


@router.post("/productos/{producto_id}/variantes", status_code=201)
@router.post("/api/productos/{producto_id}/variantes", status_code=201)
def create_variante(producto_id: int, body: VarianteIn, session: Db, personal_id: Staff = None) -> dict:
    producto, personal = _owned_editor(session, personal_id, producto_id)
    variante = db.VarianteT(producto_id=producto_id, nombre=body.nombre, precio_cents=body.precio_cents)
    session.add(variante)
    session.flush()
    auditoria.registrar(session, producto.negocio_id, f"personal:{personal.id}", "variante.creada", {"variante_id": variante.id})
    session.commit()
    return {"id": variante.id, "nombre": variante.nombre, "precio_cents": variante.precio_cents}


@router.post("/productos/{producto_id}/modificadores", status_code=201)
@router.post("/api/productos/{producto_id}/modificadores", status_code=201)
def create_modificador(producto_id: int, body: ModificadorIn, session: Db, personal_id: Staff = None) -> dict:
    producto, personal = _owned_editor(session, personal_id, producto_id)
    mod = db.ModificadorT(producto_id=producto_id, nombre=body.nombre, precio_extra_cents=body.precio_extra_cents)
    session.add(mod)
    session.flush()
    auditoria.registrar(session, producto.negocio_id, f"personal:{personal.id}", "modificador.creado", {"modificador_id": mod.id})
    session.commit()
    return {"id": mod.id, "nombre": mod.nombre, "precio_extra_cents": mod.precio_extra_cents}


def _child_editor(session: Session, model, child_id: int, label: str, personal_id: int | None):
    child = session.get(model, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail=f"{label} no encontrado")
    return child, *_owned_editor(session, personal_id, child.producto_id)


@router.patch("/secciones/{seccion_id}")
@router.patch("/api/secciones/{seccion_id}")
def patch_seccion(seccion_id: int, body: SeccionPatch, session: Db, personal_id: Staff = None) -> dict:
    seccion = session.get(db.SeccionMenuT, seccion_id)
    if seccion is None:
        raise HTTPException(status_code=404, detail="Sección no encontrada")
    try:
        personal = productos.require_editor(session, personal_id, seccion.negocio_id)
    except ProductoRefused as exc:
        raise _refuse(exc) from exc
    changes = body.model_dump(exclude_unset=True)
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="nombre y orden no pueden ser nulos")
    for name, value in changes.items():
        setattr(seccion, name, value)
    session.add(seccion)
    auditoria.registrar(session, seccion.negocio_id, f"personal:{personal.id}", "seccion.editada", {"seccion_id": seccion_id, "cambios": changes})
    session.commit()
    return {"id": seccion.id, "nombre": seccion.nombre, "orden": seccion.orden}


def _patch_child(session: Session, model, child_id: int, label: str, accion: str, body: BaseModel, personal_id: int | None, nullable: tuple[str, ...]) -> dict:
    child, producto, personal = _child_editor(session, model, child_id, label, personal_id)
    changes = body.model_dump(exclude_unset=True)
    if any(value is None and name not in nullable for name, value in changes.items()):
        raise HTTPException(status_code=422, detail="Campo requerido no puede ser nulo")
    for name, value in changes.items():
        setattr(child, name, value)
    session.add(child)
    auditoria.registrar(session, producto.negocio_id, f"personal:{personal.id}", accion, {"id": child_id, "cambios": changes})
    session.commit()
    session.refresh(child)
    return child


def _delete_child(session: Session, model, child_id: int, label: str, accion: str, personal_id: int | None) -> None:
    child, producto, personal = _child_editor(session, model, child_id, label, personal_id)
    auditoria.registrar(session, producto.negocio_id, f"personal:{personal.id}", accion, {"id": child_id})
    session.delete(child)
    session.commit()


@router.patch("/variantes/{variante_id}")
@router.patch("/api/variantes/{variante_id}")
def patch_variante(variante_id: int, body: VariantePatch, session: Db, personal_id: Staff = None) -> dict:
    v = _patch_child(session, db.VarianteT, variante_id, "Variante", "variante.editada", body, personal_id, ("precio_cents",))
    return {"id": v.id, "nombre": v.nombre, "precio_cents": v.precio_cents}


@router.delete("/variantes/{variante_id}", status_code=204)
@router.delete("/api/variantes/{variante_id}", status_code=204)
def delete_variante(variante_id: int, session: Db, personal_id: Staff = None) -> None:
    _delete_child(session, db.VarianteT, variante_id, "Variante", "variante.borrada", personal_id)


@router.patch("/modificadores/{modificador_id}")
@router.patch("/api/modificadores/{modificador_id}")
def patch_modificador(modificador_id: int, body: ModificadorPatch, session: Db, personal_id: Staff = None) -> dict:
    m = _patch_child(session, db.ModificadorT, modificador_id, "Modificador", "modificador.editado", body, personal_id, ())
    return {"id": m.id, "nombre": m.nombre, "precio_extra_cents": m.precio_extra_cents}


@router.delete("/modificadores/{modificador_id}", status_code=204)
@router.delete("/api/modificadores/{modificador_id}", status_code=204)
def delete_modificador(modificador_id: int, session: Db, personal_id: Staff = None) -> None:
    _delete_child(session, db.ModificadorT, modificador_id, "Modificador", "modificador.borrado", personal_id)
