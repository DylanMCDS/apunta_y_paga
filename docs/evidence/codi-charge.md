# Evidencia: cobro CoDi real con pey (APY-015)

**Estado: REALIZADO.** Cobro real creado en pey producción con credenciales reales (`PEY_API_KEY` desde `.env`, nunca en el repo), vía `app/services/pey/client.py` (`POST /codi/pn`), y pagado por Dylan desde la app de su banco.

| Campo | Valor |
| --- | --- |
| Fecha y hora (America/Mexico_City) | 2026-12-06 21:20 (creado); pagado ~21:22 |
| Monto (MXN) | 0.10 |
| Método | `codi_push` (Mensaje de Cobro CoDi) |
| Referencia de pey (redactada: solo los últimos 4 caracteres) | `…K8D1` |
| Resultado | Primer intento rechazado por el banco ("operación no disponible"); al reintentar, Dylan completó el pago |
| Folio CoDi (redactado) | `…9140` |
| Confirmación del banco | "Operación exitosa", 06 dic 2026 21:22, importe $0.10, comisión $0.00 |
| Captura (ruta en el repo, sin CLABE ni teléfono; nombre tapado) | `docs/evidence/codi-charge.png` |

No se guarda CLABE, nombre ni teléfono.
