# APY-004 · Integración CoDi con pey

**Prueba en producción:** `not run: waiting for APY-006`. Dylan tiene pendiente habilitar el acceso y registrar la evidencia de un cobro real y su webhook. Quedan sin verificar el comportamiento de los bancos, los límites efectivos de vigencia, la liquidación y la entrega y reentrega de webhooks. El Fake debe usar datos sintéticos con `demo_data: true` hasta contar con una captura redactada.

## Crear y consultar cobros

La especificación OpenAPI 3.1.1 de pey, versión `2026-10-20`, publica `https://api.pey.mx` como único servidor. Las llamadas salen del backend con la clave de pey como Bearer en `Authorization`. Los cuerpos de creación y actualización usan JSON. La guía pública anuncia un entorno de pruebas dedicado como próximo y describe pruebas con bancos reales en producción. Los términos mencionan un ambiente de pruebas, cuya URL y disponibilidad para el equipo siguen sin confirmar. [OpenAPI](https://docs.pey.mx/openapi.json) · [Guía de pruebas](https://docs.pey.mx/docs/tutorials/getting-started/create-an-api-key/#test-in-production) · [Términos del API §3.2](https://pey.mx/legal/terminos-api)

| Método y ruta | Campos requeridos | Campos opcionales | Respuesta exitosa |
| --- | --- | --- | --- |
| `POST /codi/pn` | `amount` numérico en MXN, mayor que 0 y hasta 1 000 000. `phoneNumber` como string de exactamente 10 dígitos. | `concept` string. `expiration` entero en segundos, mínimo y valor predeterminado 360. `numRef`, `bankAccountId`, `metadata`. | `200` con `transactionId` (ULID de pey) y `codiId` (folio Banxico de 20 dígitos). |
| `POST /codi/qr` | `amount` numérico en MXN y mayor o igual a 0. Con 0 el pagador captura el monto. | `concept` string de hasta 40 caracteres. `expiration` entero en segundos, por defecto 0 (sin caducidad), o al menos 360 si se configura una caducidad. `generateImage` booleano, por defecto `false`. `numRef`, `bankAccountId`, `metadata`. | `201` con `id` (IDC de Banxico) y `qrString` para codificar el QR. Si se solicita imagen, incluye `qrImage` (PNG en base64 o `null` si el render falla). |
| `POST /payment-link/create` | `amount` numérico en MXN y mayor que 0. `successUrl` y `backUrl` como URLs HTTPS. | `hasTip` e `isMultiplePayments` booleanos, ambos por defecto `false`. `clientReferenceId` string de hasta 255 caracteres. `metadata`. | `200` con `id` (ULID del link) y `url` del checkout. |
| `POST /payment-link/update` | `paymentLinkId` string y `amount` numérico en MXN y mayor que 0. | — | `200` con `id` y `amount`. Solo cambia el monto de un link propio en `PENDING`. Devuelve `409` si salió de ese estado. |
| `GET /payment-link/{id}` | `id` (ULID del link). | — | `200` con `id`, `status`, `amount`, `successUrl`, `backUrl`, `hasTip`, `paymentMethods`, `dateCreated`, `clientReferenceId`, `metadata`, `isMultiplePayments`, `remainingAmount`, `transactionCount` y `transactions`. |
| `GET /transaction/{id}` | `id` (ULID de la transacción, que el push devuelve como `transactionId`). | — | `200` con `id`, `status`, `amount`, `amountBreakdown`, `currency`, `paymentMethod`, `payableType`, `payableId`, `description`, `applicationFee`, `dateCreated`, `datePaid` y `metadata`. |
| `GET /transaction/codi/qr/{id}` | `id` (IDC del QR). | `nextToken` string en query. | `200` con `items` (hasta 20 transacciones por página, más recientes primero) y `nextToken` string o `null`. Cada item tiene los campos de la transacción de la fila anterior, salvo `payableType` y `payableId`. |

[Referencia OpenAPI](https://docs.pey.mx/openapi.json)

`numRef` es un string de 1 a 7 dígitos y por defecto vale `"0"`. `bankAccountId` es un ULID de pey y exige una cuenta con `codiStatus: ACTIVE`. Si se omite, push y QR usan la cuenta CoDi asociada a la API key. `metadata` admite hasta 50 pares, con claves de hasta 40 caracteres y valores escalares de hasta 500 caracteres. pey devuelve esos valores como strings. [OpenAPI](https://docs.pey.mx/openapi.json)

## Estados, vencimiento y conciliación

- Para push, guarda el `transactionId` como referencia de conciliación. `200` confirma que se creó el mensaje. Solo `PAID` o el evento de pago autenticado confirma el cobro. La API de transacciones publica `PENDING` y `PAID`. El vencimiento es un estado local calculado a partir del envío y `expiration`. Si una creación queda en resultado incierto por un timeout, evita reenviarla automáticamente. La especificación no publica un header de idempotencia para crear el mensaje ni un máximo de vigencia del push. [OpenAPI](https://docs.pey.mx/openapi.json)
- Para QR, guarda el `id` y concilia por el listado de transacciones del QR. El mismo QR admite varios pagos hasta expirar, incluso con monto fijo. Deduplica el asiento por `transactionId` y registra como pagos distintos los ULID distintos que lleguen para el mismo QR. [OpenAPI](https://docs.pey.mx/openapi.json) · [Webhook QR](https://docs.pey.mx/docs/webhooks/codi/qr/)
- Para el link, la consulta devuelve `PENDING`, `PROCESSING`, `PAID` o `PARTIAL`. La guía del webhook publica `pending`, `processing` y `paid` en minúsculas. `PARTIAL` figura en la consulta REST y su representación en el webhook queda sin verificar. Solo `PAID` o `paid` confirma el total. El link puede ofrecer varios métodos y su creación no expone `bankAccountId` ni un selector exclusivo de CoDi. Para acreditar el flujo CoDi, verifica `paymentMethod: CODI` en la transacción. [OpenAPI](https://docs.pey.mx/openapi.json) · [Webhook de link](https://docs.pey.mx/docs/webhooks/payment-link/status-update/)
- El OpenAPI público no ofrece una ruta para cancelar un mensaje o devolver pagos. Para una transferencia CoDi liquidada, el comercio tramita una devolución mediante su institución bancaria y registra la operación manualmente. [OpenAPI](https://docs.pey.mx/openapi.json) · [Términos del API §2.7](https://pey.mx/legal/terminos-api)

## Webhooks de pago

La guía de pey define los cuerpos JSON que llegan directamente al endpoint registrado, con `type` en el nivel superior. `datePaid` es una marca Unix en segundos, `amount` es numérico en MXN y los identificadores son strings. [Introducción a webhooks](https://docs.pey.mx/docs/webhooks/introduction/)

| `type` | Campos junto a `type` | Correlación con el cobro |
| --- | --- | --- |
| `codi.pn.payment_received` | `amount`, `apiKeyId`, `bankAccountId` si se indicó al crear, `concept`, `datePaid`, `metadata`, `numRef`, `transactionId`. | `transactionId` devuelto al crear el push. [Webhook push](https://docs.pey.mx/docs/webhooks/codi/pn/) |
| `codi.qr.payment_received` | Los mismos campos que push más `codiQrId`. | `codiQrId` corresponde al `id` devuelto al crear el QR. [Webhook QR](https://docs.pey.mx/docs/webhooks/codi/qr/) |
| `payment_link.status_updated` | `apiKeyId`, `paymentLinkId`, `status`, `clientReferenceId`, `transactions`. Cada transacción tiene `transactionId`, `paymentMethod`, `datePaid`, `amount`, `amountBreakdown` (`base`, `tip`, `fee`), `applicationFee` y `metadata`. | `paymentLinkId` corresponde al `id` devuelto al crear el link. [Webhook de link](https://docs.pey.mx/docs/webhooks/payment-link/status-update/) · [Objeto de transacción](https://docs.pey.mx/en/docs/types/transaction-object/) |

pey usa Standard Webhooks. Valida `webhook-signature` (formato simétrico `v1,<firma-base64>`) con el secreto del endpoint y los bytes originales del cuerpo antes de parsear JSON. El SDK comprueba el HMAC-SHA256 de `webhook-id.webhook-timestamp.cuerpo` y la frescura del timestamp de entrega. Usa el `webhook-id` autenticado como `pey_event_id` y el ULID de transacción para evitar un doble asiento si el pago también llega por conciliación. Verifica que el evento corresponda al negocio y al cobro antes de aplicar el pago. Responde `2xx` tras confirmar el cambio o reconocer un evento ya procesado. [Verificación de pey](https://docs.pey.mx/docs/webhooks/introduction/) · [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md)

El historial de pey muestra los intentos de entrega y sus respuestas. Standard Webhooks recomienda reintentos con espera exponencial ante fallas y considera `2xx` una entrega exitosa. El calendario, el número máximo de intentos y el timeout específicos de pey quedan sin verificar. [Historial de pey](https://docs.pey.mx/docs/webhooks/introduction/#historial-de-entregas-de-webhooks) · [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md#deliverability-and-reliability)

## Datos del pagador

La referencia describe `metadata.clabe`, `metadata.bankCode`, `metadata.accountType`, `metadata.description`, `metadata.trackingKey` y `metadata.externalMetadata`. Los términos de pey prohíben persistir los campos que su documentación marque como no almacenables. La referencia pública consultada no enumera esos campos como una lista de prohibiciones. [Metadata](https://docs.pey.mx/docs/types/metadata-response/) · [Términos del API §5.5](https://pey.mx/legal/terminos-api)

Para este proyecto, excluye de la base, logs y fixtures el cuerpo crudo, la CLABE y otros metadatos bancarios del pagador, su nombre, teléfono y correo que aparezcan en la evidencia de pago, y los campos libres de `metadata`. El teléfono verificado se usa para enviar el push desde el flujo de consentimiento del producto. Para conciliación y evidencia redactada conserva una lista explícita de campos operativos, como IDs de evento, cobro y transacción, tipo, estado, método, monto y fecha.
