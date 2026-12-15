# worklog/WL-1797296007-Dylan-cx-APY-067-hack.Y8LDud.md · APY-067

## Live summary
- Done: Confirmed f39bcba5 is clean and pushed, built Chromium fixture and reran changed design lint (6 files passed).
- Decision: Use a synthetic 960×720 camera stream and the real worker on /cobrar with a fixture map.
- Why: Exercise downscaling, pose, reticle, tapping and foreign-marker UI in Chromium.
- Failing: First Chromium preview run: importScripts could not load aruco-DGyNiCv6.js on localhost:8771.
- Commands: bash .uak/bin/design-lint --changed; python3 /tmp/apy067_browser.py via with_server.py
- Next: Check whether loopback host or browser routing caused the asset load failure; then capture both viewports, run critic and hand in.

## History
- 1797296007 | CLAIMED | Dylan-cx | claim; next: write the tests with recorded detections, `uak red APY-067`, then `detection.ts`.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797296024 | CLAIMED | Dylan-cx | checkpoint; next: Read the task brief and required UI guidance, then write the four named tests and a stub. Run bash .uak/bin/uak red APY-067 in this worktree. | Harness: codex | Model: codex-default
- 1797296049 | CLAIMED | Dylan-cx | handoff; next: Read the task brief and required UI guidance, then write the four named tests and a stub. Run bash .uak/bin/uak red APY-067 in this worktree. | Harness: codex | Model: codex-default
- 1797296875 | CLAIMED | Dylan-cx | heartbeat; lease until 1797299575 | Harness: codex | Model: codex-default
- 1797296992 | CLAIMED | Dylan-cx | checkpoint; next: Implement nearest selection including unknown IDs, tappable dimmed markers, Spanish warning with no charge card, worker downscale and full-resolution crop re-detection, and pose export. Run Verify and the camera UI gate. Preserve the tests and stub in the working tree and reuse the recorded red. | Harness: codex | Model: codex-default
- 1797297001 | CLAIMED | Dylan-cx | handoff; next: Implement nearest selection including unknown IDs, tappable dimmed markers, Spanish warning with no charge card, worker downscale and full-resolution crop re-detection, and pose export. Run Verify and the camera UI gate. Preserve the tests and stub in the working tree and reuse the recorded red. | Harness: codex | Model: codex-default
- 1797298497 | CLAIMED | Dylan-cx | checkpoint; next: Collect Verify output, commit and push once green, then capture and verify the camera UI. | Harness: codex | Model: codex-default
- 1797298535 | CLAIMED | Dylan-cx | checkpoint; next: At f39bcba5 use Chromium with a synthetic multi-marker camera frame and business map fixture; verify real worker results and capture reduced-motion 1280.png and 390.png. Run a genuine design-critic, then open PR and uak done routed to a Claude reviewer. | Harness: codex | Model: codex-default
- 1797298543 | CLAIMED | Dylan-cx | handoff; next: At f39bcba5 use Chromium with a synthetic multi-marker camera frame and business map fixture; verify real worker results and capture reduced-motion 1280.png and 390.png. Run a genuine design-critic, then open PR and uak done routed to a Claude reviewer. | Harness: codex | Model: codex-default
- 1797299910 | CLAIMED | Dylan-cx | checkpoint; next: Check whether loopback host or browser routing caused the asset load failure; then capture both viewports, run critic and hand in. | Harness: codex | Model: codex-default
- 1797299978 | CLAIMED | Dylan-cx | pending decision APY-067-1797299978; option: Handoff the browser gate with a reproducible fixture and isolate classic worker script loading next; Why: Chromium repeatedly aborts classic-worker importScripts despite local HTTP 200; changing loopback host, local fixture server and Chromium binary did not resolve it. Current pace is critical. | Harness: codex | Model: codex-default
