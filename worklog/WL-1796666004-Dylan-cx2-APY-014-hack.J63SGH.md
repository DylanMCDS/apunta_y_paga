# worklog/WL-1796666004-Dylan-cx2-APY-014-hack.J63SGH.md · APY-014

## Live summary
- Done: Pushed f1101ad: resolve known ArUco marker IDs against business-map tables, calculate overlay bounds as percentages of the frame, ignore unknown IDs. Two unit tests.
- Decision: Use the existing APY-005 frame shape and APY-011 marker_id with a local helper. Keep APY-014 claimed for the next Dylan-cx2 session.
- Why: This verifies the detection-to-table boundary independently of camera lifecycle and keeps the change within the feature reservation. Critical pace calls for handoff after this criterion.
- Failing: Camera worker and route, fallback and charge action tests, browser smoke and critic verdict are pending. APY-011 branch currently emits mesas while the older MapaResponse fixture has lugares; follow the actual endpoint and align the labeled fallback adapter.
- Commands: uak red APY-014 RED_OK at 13417c5 on expected-null assertion; q Verify exit 0 and Vite built in 348 ms; staged secret scan PASS; git push exit 0 for f1101ad.
- Next: In /workspace/apunta_y_paga-wt/apy-014 start with uak next. Write the camera-denial fallback and single-charge behavior tests, port the APY-005 worker and connect the camera stage to resolveDetection and GET /negocio/mapa. Use the locked Cobrar screen and ChargeCard. Verify camera-denied and detected paths before screenshots.

## History
- 1796666004 | CLAIMED | Dylan-cx2 | claim; next: port the APY-005 worker into `web/src/features/cobrar/`, mock `/negocio/mapa` from the APY-002 fixture. | Harness: codex | Model: codex-default
- 1796666096 | CLAIMED | Dylan-cx2 | checkpoint; next: In /workspace/apunta_y_paga-wt/apy-014 start with uak next. Write the camera-denial fallback and single-charge behavior tests, port the APY-005 worker and connect the camera stage to resolveDetection and GET /negocio/mapa. Use the locked Cobrar screen and ChargeCard. Verify camera-denied and detected paths before screenshots. | Harness: codex | Model: codex-default
- 1796666099 | CLAIMED | Dylan-cx2 | handoff; next: In /workspace/apunta_y_paga-wt/apy-014 start with uak next. Write the camera-denial fallback and single-charge behavior tests, port the APY-005 worker and connect the camera stage to resolveDetection and GET /negocio/mapa. Use the locked Cobrar screen and ChargeCard. Verify camera-denied and detected paths before screenshots. | Harness: codex | Model: codex-default
- 1796666219 | CLAIMED | Dylan-cx2 | heartbeat; lease until 1796668919 | Harness: codex | Model: codex-default
- 1796667120 | CLAIMED | Dylan-cx2 | heartbeat; lease until 1796669820 | Harness: codex | Model: codex-default
