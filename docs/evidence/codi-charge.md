# Evidencia: cobro CoDi real con pey (APY-015)

**Estado: REALIZADO.** Cobro real creado en pey producción con credenciales reales (`PEY_API_KEY` desde `.env`, nunca en el repo), vía `app/services/pey/client.py` (`POST /codi/pn`), y pagado por Dylan desde la app de su banco.

| Campo | Valor |
| --- | --- |
| Fecha y hora (America/Mexico_City) | 2026-12-06 21:20 (creado); pagado ~21:22 |
| Monto (MXN) | 0.10 |
| Método | `codi_push` (Mensaje de Cobro CoDi) |
| Referencia de pey (redactada: solo los últimos 4 caracteres) | `…K8D1` |
| Resultado | Primer intento rechazado por el banco ("operación no disponible"); al reintentar, Dylan completó el pago |
| Captura (ruta en el repo, sin CLABE ni teléfono) | PENDIENTE (`docs/evidence/codi-charge.png`) |

No se guarda CLABE, nombre ni teléfono.
