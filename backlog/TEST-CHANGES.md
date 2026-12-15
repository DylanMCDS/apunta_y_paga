# Existing tests a human allowed to change (uak allow --tests)

Append-only. Format: - ID | epoch | human | reason. Why: a test is a spec; changing one is a human decision.

- APY-041 | 1797253486 | Dylan | APY-047 staff auth returns 401 instead of the temporary 503; PDF fixtures need staff login (msg #1080)
- APY-123 | 1797301715 | Dylan | Dylan approves app/tests/test_barrido.py fixture edit (llaves.get_pey faked None) that follows the #1560 router change
- APY-076 | 1797325668 | Dylan | #1735: Mesa.test.tsx / Mesa.privacidad.test.tsx mocks become URL-aware (participantes slot GET steals call-order replies); no assertion removed
- APY-072 | 1797327966 | Dylan | #1740: route.test.tsx offline banner test outside Paths (amend refused in REVIEW); human merge authorizes this one test file
- APY-087 | 1797340095 | Dylan | #1821: Mapa.test.tsx / Mapa.slots.test.tsx fetch mocks made URL-aware (pedidos panel slot steals ordered replies); no assertion removed; human merge
