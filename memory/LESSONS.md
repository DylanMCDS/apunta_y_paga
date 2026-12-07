# Lessons (uak learn)

Append-only. Format: - N | epoch | agent | task | paths | text. `uak recall` and `uak next` show the ones for your paths.

- 1 | 1796631001 | Dylan-cc | APY-011 | app/routers/negocio.py,app/routers/ws.py,app/services/mapa.py,app/tests/test_mapa.py,web/src/features/mapa/ | StaticFiles(html=True) in app/main.py has no SPA fallback: GET /negocio, /cobrar, /l/<token> deep links 404 on the built app · app/main.py · add a catch-all that serves web/dist/index.html (not APY-011's path; ask the owner of main.py)
