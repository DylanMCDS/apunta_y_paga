# Evidencia: cobro CoDi real con pey (APY-015)

**Estado: PENDIENTE (humano).** No hay credenciales de producción de pey disponibles para los agentes (APY-006), así que **no existe** todavía un cobro real. Nada de este archivo es evidencia hasta que Dylan lo llene. Un cobro simulado o con el Fake no cuenta.

## Qué debe registrar Dylan

| Campo | Valor |
| --- | --- |
| Fecha y hora (America/Mexico_City) | PENDIENTE |
| Monto (MXN) | PENDIENTE |
| Método | PENDIENTE (`codi_push` o `codi_qr`) |
| Referencia de pey (redactada: solo los últimos 4 caracteres) | PENDIENTE |
| Captura (ruta en el repo, sin CLABE ni teléfono) | PENDIENTE (`docs/evidence/codi-charge.png`) |

## Cómo producirla

1. Con `PEY_API_KEY` en `.env` (nunca en el repo), levantar el backend y crear una sesión en `CUENTA_PEDIDA` con un participante activo cuyo teléfono sea el de Dylan.
2. `POST /sesiones/{id}/cobrar` y confirmar que llega el Mensaje de Cobro CoDi al banco.
3. Registrar los campos de la tabla; redactar la referencia y no guardar CLABE, nombre ni teléfono.
