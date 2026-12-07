# worklog/WL-1796602705-Dylan-cx-APY-005-hack.8pHcEH.md · APY-005

## Live summary
- Done: Implemented the Worker, camera preview and ID outline, 10-second meter, print fixture and bench protocol. Verify exit 0, OpenCV reads fixture as ID 4.
- Decision: Use js-aruco2 2.0.0 with ARUCO_4X4_1000, exact matches and a 15 cm trial marker.
- Why: A statically served spike supports offline camera processing and shares the dictionary with the OpenCV sign generator.
- Failing: Draft PR #8, 1a60bb2. Verify and synthetic camera smoke pass. Acceptance remains blocked on measured distance and processed FPS on the team phones; the coding environment exposes neither a team phone nor USB/video devices.
- Commands: bash .uak/bin/uak red APY-005; bash .uak/bin/q Verify; bash .uak/bin/smoke --affected; Playwright Chromium with synthetic Y4M frames
- Next: Push code and open a draft PR. Record physical team-phone runs before uak done.

## History
- 1796602705 | CLAIMED | Dylan-cx | claim; next: build `spikes/aruco/index.html` with js-aruco2 and test it on a phone over HTTPS or localhost. | Harness: unknown | Model: unknown
- 1796602728 | CLAIMED | Dylan-cx | heartbeat; lease until 1796605428 | Harness: codex | Model: codex-default
- 1796602962 | CLAIMED | Dylan-cx | checkpoint; next: Push code and open a draft PR. Record physical team-phone runs before uak done. | Harness: codex | Model: codex-default
- 1796603018 | BLOCKED | Dylan-cx | Draft PR #8, 1a60bb2. Verify and synthetic camera smoke pass. Acceptance remains blocked on measured distance and processed FPS on the team phones; the coding environment exposes neither a team phone nor USB/video devices. | Harness: codex | Model: codex-default
