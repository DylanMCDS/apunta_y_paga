import pytest

from app.services.giros import plantilla_giro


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
