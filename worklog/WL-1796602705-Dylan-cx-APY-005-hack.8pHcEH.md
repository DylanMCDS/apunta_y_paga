# worklog/WL-1796602705-Dylan-cx-APY-005-hack.8pHcEH.md · APY-005

## Live summary
- Done: Pushed 1a60bb2 and opened draft PR #8. Chromium synthetic video verified ID 4, overlay, FPS sampling, blank input, simulated denial and camera release; OpenCV read the same print asset as ID 4.
- Decision: Use js-aruco2 2.0.0 with ARUCO_4X4_1000, exact matches and a 15 cm trial marker.
- Why: A static same-origin spike and OpenCV-compatible fixture exercise the complete local detector path.
- Failing: Team phone distance and processed FPS are unmeasured: no physical team phones connected in this environment.
- Commands: uak red APY-005 exit 1; q Verify exit 0; smoke --affected exit 0 (package-only); local synthetic Playwright smoke exit 0; OpenCV ID 4.
- Next: Record team-phone measurements using docs/spikes/aruco.md, update and push PR #8, mark it ready, then run uak done.

## History
- 1796602705 | CLAIMED | Dylan-cx | claim; next: build `spikes/aruco/index.html` with js-aruco2 and test it on a phone over HTTPS or localhost. | Harness: unknown | Model: unknown
- 1796602728 | CLAIMED | Dylan-cx | heartbeat; lease until 1796605428 | Harness: codex | Model: codex-default
- 1796602962 | CLAIMED | Dylan-cx | checkpoint; next: Push code and open a draft PR. Record physical team-phone runs before uak done. | Harness: codex | Model: codex-default
- 1796603018 | BLOCKED | Dylan-cx | Draft PR #8, 1a60bb2. Verify and synthetic camera smoke pass. Acceptance remains blocked on measured distance and processed FPS on the team phones; the coding environment exposes neither a team phone nor USB/video devices. | Harness: codex | Model: codex-default
- 1796603020 | BLOCKED | Dylan-cx | checkpoint; next: Record team-phone measurements using docs/spikes/aruco.md, update and push PR #8, mark it ready, then run uak done. | Harness: codex | Model: codex-default
- 1796604659 | BLOCKED | Dylan-cx | heartbeat; lease until 1796607359 | Harness: codex | Model: codex-default
- 1796606021 | BLOCKED | Dylan-cx | heartbeat; lease until 1796608721 | Harness: codex | Model: codex-default
- 1796606062 | CLAIMED | Dylan-cx | Unblocked by physical measurements from Dylan: one iPhone 15, approximately 4.5 m head-on at >=90% and 29.5 processed FPS. | Harness: codex | Model: codex-default
