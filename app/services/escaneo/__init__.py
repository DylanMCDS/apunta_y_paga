"""Menu scan (APY-084): photos/PDF -> vision JSON -> checks -> EN_REVISION draft."""

from app.services.escaneo import service  # noqa: F401
from app.services.escaneo.service import (  # noqa: F401
    PROMPT,
    EscaneoRefused,
    EscaneoT,
    crear_escaneo,
    descartar_archivos,
)
