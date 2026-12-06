# Shared-file owners

One writer per shared file. Others ask the owner with `uak msg ID --kind request`. Patterns are relative, with no spaces; directories end in `/`.
An owner is not a prerequisite for everyone: consumers work on published contracts and mocks. To transfer ownership, open a PR to main.

| Pattern | Owner task |
|---|---|
| pyproject.toml | APY-001 |
| uv.lock | APY-001 |
| web/package.json | APY-001 |
| web/package-lock.json | APY-001 |
| app/main.py | APY-001 |
| app/config.py | APY-001 |
| .env.example | APY-001 |
| render.yaml | APY-001 |
| Dockerfile | APY-001 |
| .github/workflows/ | APY-001 |
| .uak/PROJECT.md | APY-001 |
| app/schemas/ | APY-002 |
| app/db.py | APY-002 |
| app/fixtures/ | APY-002 |
| app/services/realtime.py | APY-002 |
| web/DESIGN.md | APY-003 |
| web/src/lib/ui/ | APY-003 |
| web/public/design-lock/ | APY-003 |

`web/src/App.tsx` and `web/src/index.css` have no row: APY-001 creates the STACK.md placeholders, then APY-003 (design lock) owns them; `uak plan --check` shows that one WAIT on purpose.
