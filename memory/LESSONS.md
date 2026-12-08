# Lessons (uak learn)

Append-only. Format: - N | epoch | agent | task | paths | text. `uak recall` and `uak next` show the ones for your paths.

- 1 | 1796631001 | Dylan-cc | APY-011 | app/routers/negocio.py,app/routers/ws.py,app/services/mapa.py,app/tests/test_mapa.py,web/src/features/mapa/ | StaticFiles(html=True) in app/main.py has no SPA fallback: GET /negocio, /cobrar, /l/<token> deep links 404 on the built app · app/main.py · add a catch-all that serves web/dist/index.html (not APY-011's path; ask the owner of main.py)
- 2 | 1796674798 | fer-1 | APY-026 | * | .uak-shots/ is gitignored: a reviewer never sees the author's critic.txt · reviews of UI tasks · done already gates on SHIP; do not reject for missing shots, capture them yourself if needed
- 3 | 1796700874 | Dylan-cx | APY-010 | app/routers/mesa.py,app/services/mesa.py,app/tests/test_mesa.py,web/src/features/mesa/ | Los cobros emitidos se guardan como ENVIADO · MesaPage.tsx, pestaña Pagar · verifica la instrucción y acción de pago usando el estado devuelto por POST cobrar, no solo CREADO.
- 4 | 1796701359 | David | APY-022 | docs/submission/descripcion.md,docs/submission/instrucciones.md,docs/submission/declaracion.md,docs/submission/video.md,docs/submission/miembros.md,README.md | PeyClient.get_charge still raises NotImplementedError · app/services/pey/client.py:84 · production reconciliation (APY-017) only logs a warning each round; wire GET transaction via uak followup APY-017
- 5 | 1796702573 | Dylan-cx2 | APY-010 | app/services/realtime.py | realtime.publish toca colas de asyncio · app/services/realtime.py · Desde endpoints sync, publicar en el loop con anyio.from_thread.run_sync; probar con un consumidor ya esperando.
- 6 | 1796704815 | Dylan-cx2 | APY-018 | web/src/features/pago/ | Los tests de pago inyectaban el QR o el enlace · ruta de pago · comprobar No me llegó desde la ruta real con la respuesta normal de mi-cobro y sin datos de respaldo en la URL.
