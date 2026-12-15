"""Publish a reviewed menu scan (APY-103, idea §8.1 steps 5-6, §14, §16.3).

Open doubts or low-confidence products block publishing. Publishing creates sections, products,
variants, modifiers, schedules and voice/search aliases, audits the action and can be reverted
(products deactivated, never deleted). The LLM never decides here: only the staff does."""

import copy

from sqlmodel import Session, select

from app import db
from app.services import auditoria
from app.services.escaneo import service as svc

LOW_CONFIDENCE = 0.6
PUBLICADO = "PUBLICADO"
REVERTIDO = "REVERTIDO"


def _get(session: Session, escaneo_id: int, negocio_id: int) -> svc.EscaneoT:
    e = session.get(svc.EscaneoT, escaneo_id)
    if e is None or e.negocio_id != negocio_id:
        raise svc.EscaneoRefused(404, "Escaneo no encontrado")
    return e


def _abiertas(e: svc.EscaneoT) -> list[dict]:
    return [d for d in e.dudas if not d.get("resuelta")]


def _productos(borrador: dict):
    for sec in borrador.get("secciones", []):
        for p in sec.get("productos", []):
            yield sec, p


def _sin_confirmar(borrador: dict) -> list[str]:
    return [
        p["nombre"]
        for _, p in _productos(borrador)
        if p.get("confianza") is not None and p["confianza"] < LOW_CONFIDENCE and not p.get("confirmada")
    ]


def _valor(sugerencias: dict, campo: str, default):
    return (sugerencias.get(campo) or {}).get("valor", default)


def publicar(session: Session, escaneo_id: int, negocio_id: int, personal_id: int | None) -> svc.EscaneoT:
    e = _get(session, escaneo_id, negocio_id)
    if e.estado != "EN_REVISION":
        raise svc.EscaneoRefused(409, "Solo se publica un escaneo en revisión")
    abiertas = _abiertas(e)
    if abiertas:
        raise svc.EscaneoRefused(409, f"Quedan {len(abiertas)} dudas por resolver antes de publicar")
    baja = _sin_confirmar(e.borrador)
    if baja:
        raise svc.EscaneoRefused(409, f"Confianza baja, confirma antes de publicar: {', '.join(baja)}")

    horarios = {h["seccion"]: (h.get("desde"), h.get("hasta")) for h in e.borrador.get("horarios", [])}
    seccion_ids: list[int] = []
    producto_ids: list[int] = []
    for orden, sec in enumerate(e.borrador.get("secciones", [])):
        seccion = db.SeccionMenuT(negocio_id=negocio_id, nombre=sec["nombre"], orden=orden)
        session.add(seccion)
        session.flush()
        seccion_ids.append(seccion.id)
        desde_sec, hasta_sec = horarios.get(sec["nombre"], (None, None))
        for p in sec.get("productos", []):
            sug = p.get("sugerencias", {})
            producto = db.ProductoT(
                negocio_id=negocio_id,
                nombre=p["nombre"],
                tipo=_valor(sug, "tipo", "platillo"),
                precio_base=p["precio_cents"],
                alias=_valor(sug, "alias", []),
                etiquetas_sugeridas=_valor(sug, "etiquetas", []),
                descripcion=p.get("descripcion"),
                seccion_id=seccion.id,
                horario_desde=p.get("horario_desde") or desde_sec,
                horario_hasta=p.get("horario_hasta") or hasta_sec,
                activo=True,
            )
            session.add(producto)
            session.flush()
            producto_ids.append(producto.id)
            for v in p.get("variantes", []):
                session.add(db.VarianteT(producto_id=producto.id, nombre=v["nombre"], precio_cents=v.get("precio_cents")))
            for m in p.get("modificadores", []):
                session.add(
                    db.ModificadorT(producto_id=producto.id, nombre=m["nombre"], precio_extra_cents=m.get("precio_extra_cents", 0))
                )

    e.estado = PUBLICADO
    session.add(e)
    auditoria.registrar(
        session, negocio_id, f"personal:{personal_id}", "menu.escaneo.publicado",
        {"escaneo_id": escaneo_id, "producto_ids": producto_ids, "seccion_ids": seccion_ids},
    )
    session.commit()
    session.refresh(e)
    svc.descartar_archivos(escaneo_id)
    return e


def revertir(session: Session, escaneo_id: int, negocio_id: int, personal_id: int | None) -> svc.EscaneoT:
    e = _get(session, escaneo_id, negocio_id)
    if e.estado != PUBLICADO:
        raise svc.EscaneoRefused(409, "Solo se revierte un escaneo publicado")
    rows = session.exec(
        select(db.AuditoriaT).where(
            db.AuditoriaT.negocio_id == negocio_id, db.AuditoriaT.accion == "menu.escaneo.publicado"
        )
    ).all()
    publicacion = [r for r in rows if r.detalle.get("escaneo_id") == escaneo_id][-1].detalle
    for pid in publicacion["producto_ids"]:
        producto = session.get(db.ProductoT, pid)
        if producto is not None:
            producto.activo = False
            session.add(producto)
    e.estado = REVERTIDO
    session.add(e)
    auditoria.registrar(
        session, negocio_id, f"personal:{personal_id}", "menu.escaneo.revertido",
        {"escaneo_id": escaneo_id, "producto_ids": publicacion["producto_ids"]},
    )
    session.commit()
    session.refresh(e)
    return e


def descartar(session: Session, escaneo_id: int, negocio_id: int, personal_id: int | None) -> svc.EscaneoT:
    e = _get(session, escaneo_id, negocio_id)
    if e.estado != "EN_REVISION":
        raise svc.EscaneoRefused(409, "Solo se descarta un escaneo en revisión")
    e.estado = "DESCARTADO"
    session.add(e)
    auditoria.registrar(session, negocio_id, f"personal:{personal_id}", "menu.escaneo.descartado", {"escaneo_id": escaneo_id})
    session.commit()
    session.refresh(e)
    svc.descartar_archivos(escaneo_id)
    return e


def resolver_duda(session: Session, escaneo_id: int, negocio_id: int, indice: int) -> svc.EscaneoT:
    e = _get(session, escaneo_id, negocio_id)
    if e.estado != "EN_REVISION":
        raise svc.EscaneoRefused(409, "Solo se edita un escaneo en revisión")
    if not 0 <= indice < len(e.dudas):
        raise svc.EscaneoRefused(422, "Duda inexistente")
    dudas = copy.deepcopy(e.dudas)
    dudas[indice]["resuelta"] = True
    e.dudas = dudas  # reassign so the JSON column is saved
    session.add(e)
    session.commit()
    session.refresh(e)
    return e
