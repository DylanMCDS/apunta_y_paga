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

## «No me llegó»: reenviar la parte como QR (APY-032)

`POST /sesiones/{id}/cobros/{participante_id}/qr` toma el cobro CoDi push `ENVIADO` de esa persona y crea un cobro CoDi QR por el mismo monto (clave `<clave>-qr`). La fila se reemplaza en su lugar: queda `metodo=codi_qr` con la referencia del QR, y se anota un movimiento `push_reemplazado_por_qr`. Respuesta: `{cobro, qr_url, demo_data}`.

- Una segunda llamada devuelve el mismo QR y no crea otro cobro en pey.
- Un pago tardío del push viejo ya no coincide con ningún cobro y no se registra (`test_late_push_payment_after_reissue_is_not_recorded_twice`).
- Riesgo abierto [Por validar con docs.pey.mx]: no conocemos una llamada de pey para cancelar el push. Si la persona paga el push tarde **y** el QR, el banco cobra dos veces aunque el sistema registre uno; ese dinero se devuelve a mano. Mostrar el QR solo cuando la persona confirma que no le llegó.
- 409 si el cobro ya no está `ENVIADO` (p. ej. `PAGADO`) o no es push; 404 si no hay cobro; 502/504 si pey falla (el push queda intacto).
