# pey · acceso a producción (checklist)

Estado: **pendiente de Dylan**. Este documento solo registra si cada paso está hecho (y la fecha). Nunca se escribe aquí una CLABE, llave, token ni secreto.
Reglas del evento: https://hackatonmexico.com/reglas §6.2, §6.3, §8.2, §8.6, §9.4. Portal: https://pey.build

## 1. Integrador (acción humana, Dylan)

| Ítem | Hecho | Fecha | Notas |
|---|---|---|---|
| Integrador nombrado (persona moral o persona física con actividad empresarial) | pendiente | — | Solo el tipo y un nombre corto; sin RFC ni datos bancarios |
| El integrador tiene CLABE propia (confirmado, **no** se registra aquí) | pendiente | — | Sin CLABE en el repo |
| Cuenta creada en https://pey.build | pendiente | — | |
| Solicitud de validación a producción enviada | pendiente | — | |
| Estado de validación de pey | pendiente | — | `en revisión` / `validado` / `rechazado` |

## 2. Credenciales y webhook (acción humana, Dylan)

| Ítem | Hecho | Fecha |
|---|---|---|
| Llave de API creada (sandbox, si existe) | pendiente | — |
| Llave de API de producción creada | pendiente | — |
| URL de webhook registrada: `https://<URL-desplegada>/webhooks/pey/{negocio_id}` | pendiente | — |
| Secreto del webhook obtenido y guardado en `.env` / secretos del host | pendiente | — |
| Rotación de llaves probada (crear nueva, desplegar, revocar la anterior) | pendiente | — |

`<URL-desplegada>` se conoce cuando exista el despliegue. La ruta debe coincidir con la que implemente el backend.

## 3. Regla de secretos

- Las llaves y el secreto del webhook viven **solo** en `.env` (ignorado por git) y en los ajustes de secretos del host.
- Nunca se commitean (este repo es público) ni se usan del lado del cliente (navegador, bundle web).
- Los logs y grabaciones (`spikes/pey/recorded/`) se redactan antes de guardarse.
- No se almacenan los datos del pagador que la documentación de pey marca como no almacenables.
- Si un secreto se pega en un chat o commit: se considera comprometido y se rota de inmediato.

## 4. Compromiso de credenciales

Si una llave o secreto se filtra o se sospecha: (1) revocar y rotar en pey.build, (2) **reportar a pey en un máximo de 24 h** (reglas §8.6/§9.4), (3) anotar aquí fecha y hora del incidente y del reporte, sin el valor del secreto.

| Incidente | Fecha/hora | Reportado a pey (≤ 24 h) |
|---|---|---|
| ninguno registrado | — | — |

## 5. Plan alterno si la validación sigue pendiente a T−50%

T−50% ≈ **2026-12-09** (punto medio entre 2026-12-06 y el plazo del equipo, 2026-12-12 12:00 CDMX); Dylan confirma la fecha exacta.

Si ese día el estado no es `validado`:
1. Dylan registra la decisión con `uak decision` (fecha, estado de pey, plan elegido).
2. Seguir construyendo contra el puerto `pey` y su Fake (datos grabados con `"demo_data": true`).
3. Pedir a pey prioridad de validación por el canal del Portal; anotar la fecha de la petición.
4. Reservar la ventana final para un cobro real si la validación llega; la evidencia real (Mensaje de Cobro + webhook) la aporta Dylan.
5. Sin validación no hay garantía antes del cierre (§8.2): la demo/video debe etiquetar lo simulado como simulado.

Fecha de la decisión de plan alterno: pendiente.
