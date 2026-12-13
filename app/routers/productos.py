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
Staff = Annotated[int | None, Header(alias="X-Personal-Id")]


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
    return _out(productos.create_producto(session, negocio_id, personal, body.model_dump()))


@router.patch("/productos/{producto_id}")
@router.patch("/api/productos/{producto_id}")
def patch_producto(producto_id: int, body: ProductoPatch, session: Db, personal_id: Staff = None) -> dict:
    producto, personal = _owned_editor(session, personal_id, producto_id)
    return _out(productos.edit_producto(session, producto, personal, body.model_dump(exclude_unset=True)))


@router.post("/productos/{producto_id}/disponibilidad")
@router.post("/api/productos/{producto_id}/disponibilidad")
def post_disponibilidad(producto_id: int, body: Disponibilidad, session: Db, personal_id: Staff = None) -> dict:
    producto, personal = _owned_editor(session, personal_id, producto_id)
    return _out(productos.set_disponibilidad(session, producto, personal, body.disponible))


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
