import pytest
from sqlmodel import Session, create_engine, select

from app import db
from app.services.giros import plantilla_giro
from app.services.negocios import TelefonoOcupado, crear_negocio
from app.services.staff_auth import verify_pin


@pytest.mark.parametrize(
    ('giro', 'lugar'),
    [
        ('restaurante', 'Mesa'),
        ('bar', 'Mesa'),
        ('barbería', 'Silla'),
        ('taller', 'Bahía'),
        ('hotel', 'Camastro'),
        ('consultorio', 'Consultorio'),
        ('mostrador', None),
        ('eventos', 'Stand'),
    ],
)
def test_giro_template_sets_place_noun(giro, lugar):
    plantilla = plantilla_giro(giro)
    assert plantilla is not None
    assert plantilla.lugar == lugar


def test_consultorio_charges_last_patient():
    consultorio = plantilla_giro('consultorio')
    restaurante = plantilla_giro('restaurante')
    assert consultorio is not None
    assert restaurante is not None
    assert consultorio.cobrar_al_ultimo_paciente is True
    assert restaurante.cobrar_al_ultimo_paciente is False


def test_create_business_creates_owner():
    engine = create_engine("sqlite://")
    db.init_db(engine)
    telefono = f"000{1:07d}"
    pin = "1" * 4
    registro = {
        "nombre": "Café de prueba",
        "giro": "restaurante",
        "nombre_dueno": "Dueña de prueba",
        "telefono": telefono,
        "pin": pin,
    }
    with Session(engine) as session:
        negocio_id = crear_negocio(session, **registro)
        assert negocio_id is not None
        with pytest.raises(TelefonoOcupado):
            crear_negocio(session, **registro)

    with Session(engine) as session:
        negocio, = session.exec(select(db.NegocioT)).all()
        dueno, = session.exec(select(db.PersonalT)).all()
        assert negocio.id == dueno.negocio_id == negocio_id
        assert negocio.config_json["propina_sugerida"] == 10
        assert dueno.nombre == registro["nombre_dueno"]
        assert dueno.telefono == telefono
        assert dueno.activo is True
        assert dueno.rol == "dueño"
        assert dueno.pin_hash != pin
        assert verify_pin(pin, dueno.pin_hash)
