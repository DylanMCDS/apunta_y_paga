from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class PlantillaGiro:
    lugar: str | None
    presupuesto: Literal["grupo", "individual", "turno"]
    propina_sugerida: Literal[0, 10, 15] = 0
    cobrar_al_ultimo_paciente: bool = False
    lugar_alternativo: str | None = None


_PLANTILLAS = {
    "restaurante": PlantillaGiro("Mesa", "grupo", propina_sugerida=10),
    "bar": PlantillaGiro("Mesa", "grupo", propina_sugerida=10),
    "barbería": PlantillaGiro("Silla", "individual", propina_sugerida=10),
    "taller": PlantillaGiro("Bahía", "individual"),
    "hotel": PlantillaGiro("Camastro", "grupo", lugar_alternativo="Habitación"),
    "consultorio": PlantillaGiro("Consultorio", "individual", cobrar_al_ultimo_paciente=True),
    "mostrador": PlantillaGiro(None, "turno"),
    "eventos": PlantillaGiro("Stand", "grupo"),
}


def plantilla_giro(giro: str) -> PlantillaGiro | None:
    nombre = giro.strip().casefold()
    return _PLANTILLAS.get("barbería" if nombre == "barberia" else nombre)
