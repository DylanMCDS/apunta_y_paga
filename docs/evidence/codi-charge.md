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

## Modo demo (APY-029)

Sin `PEY_API_KEY` y con `DEMO_MODE=true`, `get_pey` usa el `FakePey` compartido del proceso. Sus cobros no son CoDi reales: la respuesta de `POST /sesiones/{id}/cobrar` lleva `"demo_data": true`. Con `PEY_API_KEY` definida, el cliente real se usa aunque `DEMO_MODE` esté activo. Sin clave y sin `DEMO_MODE`, la respuesta sigue siendo 503 `pey no configurado`.

El Fake no emite eventos por sí solo. Para simular el pago:

1. Arrancar con `DEMO_MODE=true`, `PEY_API_KEY` vacía y `PEY_WEBHOOK_SECRET=whsec_<base64 de la clave de prueba>` (la clave de prueba no es real y no va al repo).
2. `POST /sesiones/{id}/cobrar`: el Fake responde referencias `fake-1`, `fake-2`, ... (cada una con su monto, p. ej. 101.20).
3. Enviar al webhook `POST /webhooks/pey/{negocio_id}` un evento firmado con Standard Webhooks: cuerpo `{"type": "codi.pn.payment_received", "transactionId": "fake-1", "amount": 101.2, "datePaid": <unix>}`, cabeceras `webhook-id`, `webhook-timestamp` y `webhook-signature: v1,<base64 HMAC-SHA256 de "<webhook-id>.<webhook-timestamp>.<cuerpo>">`. La prueba `test_demo_fake_charge_is_paid_by_signed_webhook` en `app/tests/test_cobros.py` hace este flujo completo.

Las referencias del Fake se reinician al reiniciar el proceso. Estos datos son sintéticos y no sustituyen la evidencia real de arriba.
