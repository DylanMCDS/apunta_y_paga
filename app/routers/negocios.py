from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator
from sqlalchemy import text
from sqlmodel import Session

from app import db
from app.routers.staff_auth import get_session, require_staff
from app.services.alertas import DEFAULTS as ALERTA_DEFAULTS
from app.services.giros import plantilla_giro
from app.services.negocios import TelefonoOcupado, crear_negocio
from app.services.staff_auth import Principal

router = APIRouter()

Owner = Annotated[Principal, Depends(require_staff("dueño"))]
Database = Annotated[Session, Depends(get_session)]
Minutos = Annotated[int, Field(strict=True, gt=0)]


class AltaNegocio(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str
    giro: str
    nombre_dueno: str
    telefono: str
    pin: str


@router.post("/negocios", status_code=201)
@router.post("/api/negocios", status_code=201, include_in_schema=False)
def registrar_negocio(body: AltaNegocio, session: Database) -> dict[str, int]:
    try:
        negocio_id = crear_negocio(session, **body.model_dump())
    except TelefonoOcupado as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"negocio_id": negocio_id}


class Preferencias(BaseModel):
    model_config = ConfigDict(extra="forbid")

    propina_sugerida: int = Field(default=0, strict=True)
    descuento_codi_pct: float = Field(default=0, strict=True, ge=0, le=100)
    cuenta_pedida_min: Minutos = ALERTA_DEFAULTS["cuenta_pedida_min"]
    paginas_cerradas_min: Minutos = ALERTA_DEFAULTS["paginas_cerradas_min"]
    sin_actividad_min: Minutos = ALERTA_DEFAULTS["sin_actividad_min"]
    requiere_aprobacion: bool = Field(default=False, strict=True)
    limite_consumo: Annotated[int, Field(strict=True, ge=0)] | None = None
    mensaje_bienvenida: str | None = None
    wifi_ssid: str | None = None
    wifi_password: str | None = None
    google_review_url: HttpUrl | None = None
    tono_bot: str | None = None

    @field_validator("propina_sugerida")
    @classmethod
    def validar_propina(cls, valor: int) -> int:
        if valor not in (0, 10, 15):
            raise ValueError("La propina sugerida debe ser 0, 10 o 15")
        return valor


def _negocio_propio(session: Session, principal: Principal) -> db.NegocioT:
    negocio = session.get(db.NegocioT, principal.negocio_id)
    if negocio is None:
        raise HTTPException(404, "Negocio no encontrado")
    return negocio


def _preferencias(negocio: db.NegocioT) -> Preferencias:
    config = negocio.config_json or {}
    plantilla = plantilla_giro(negocio.giro)
    valores = {"propina_sugerida": plantilla.propina_sugerida if plantilla else 0}
    valores.update(
        (campo, config[campo])
        for campo in Preferencias.model_fields
        if campo in config and campo not in ALERTA_DEFAULTS
    )
    alertas = config.get("alertas") or {}
    valores.update((campo, alertas[campo]) for campo in ALERTA_DEFAULTS if campo in alertas)
    return Preferencias.model_validate(valores)


@router.get("/negocio/preferencias")
@router.get("/api/negocio/preferencias", include_in_schema=False)
def leer_preferencias(principal: Owner, session: Database) -> Preferencias:
    return _preferencias(_negocio_propio(session, principal))


@router.patch("/negocio/preferencias")
@router.patch("/api/negocio/preferencias", include_in_schema=False)
def cambiar_preferencias(body: Preferencias, principal: Owner, session: Database) -> Preferencias:
    # Take the SQLite write lock before reading so concurrent patches preserve each other's fields.
    session.execute(text("BEGIN IMMEDIATE"))
    negocio = _negocio_propio(session, principal)
    cambios = body.model_dump(mode="json", exclude_unset=True)
    cambios_alertas = {
        campo: cambios.pop(campo) for campo in ALERTA_DEFAULTS if campo in cambios
    }
    config = {**(negocio.config_json or {}), **cambios}
    if cambios_alertas:
        config["alertas"] = {**(config.get("alertas") or {}), **cambios_alertas}
    negocio.config_json = config
    preferencias = _preferencias(negocio)
    session.commit()
    return preferencias
