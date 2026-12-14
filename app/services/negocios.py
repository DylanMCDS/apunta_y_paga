import re

from sqlmodel import Session, select

from app import db
from app.services import staff_auth
from app.services.giros import plantilla_giro


class TelefonoOcupado(ValueError):
    """El teléfono ya identifica a una persona activa en el inicio de sesión."""


def crear_negocio(
    session: Session,
    *,
    nombre: str,
    giro: str,
    nombre_dueno: str,
    telefono: str,
    pin: str,
) -> int:
    nombre = nombre.strip()
    nombre_dueno = nombre_dueno.strip()
    giro = giro.strip().casefold()
    telefono = staff_auth.normalize_phone(telefono)
    plantilla = plantilla_giro(giro)

    if not nombre or not nombre_dueno:
        raise ValueError("Indica el nombre del negocio y de la persona dueña")
    if plantilla is None:
        raise ValueError("El giro del negocio no es válido")
    if len(telefono) != 10 or re.fullmatch(r"[0-9]{4,6}", pin) is None:
        raise ValueError("Indica un teléfono de diez dígitos y un PIN de cuatro a seis dígitos")

    negocio = db.NegocioT(
        nombre=nombre, giro=giro, config_json={"propina_sugerida": plantilla.propina_sugerida}
    )
    pin_hash = staff_auth.hash_pin(pin)
    with session.begin():
        session.add(negocio)
        # Serialize concurrent registrations on the SQLite writer before checking login identity.
        session.flush()
        ocupado = session.exec(
            select(db.PersonalT.id).where(db.PersonalT.telefono == telefono, db.PersonalT.activo)
        ).first()
        if ocupado is not None:
            raise TelefonoOcupado("El teléfono ya está registrado para iniciar sesión")
        negocio_id = negocio.id
        assert negocio_id is not None
        session.add(db.PersonalT(
            negocio_id=negocio_id,
            nombre=nombre_dueno,
            telefono=telefono,
            rol="dueño",
            pin_hash=pin_hash,
        ))
    return negocio_id
