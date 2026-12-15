# worklog/WL-1797296007-Dylan-cx-APY-067-hack.Y8LDud.md · APY-067

## Live summary
- Done: Pushed f39bcba5 to origin/feat/apy-067. Camera tests, build, and both design-lint checks passed.
- Decision: Manual marker choice persists while visible. The existing known-marker timeout remains in place. Staff position is estimated in meters relative to the 20 cm printed marker.
- Why: Preserve the manual fallback and expose an approximate position without calibration.
- Failing: No Verify failures. Real browser worker/camera smoke, 1280 and 390 screenshots, critic and PR are pending.
- Commands: bash .uak/bin/q bash -c "npm --prefix web test -- src/features/cobrar && npm --prefix web run build && bash .uak/bin/design-lint" → OK exit=0 6s, DESIGN_LINT_PASS files=33; bash .uak/bin/design-lint --changed → DESIGN_LINT_PASS files=6
- Next: At f39bcba5 use Chromium with a synthetic multi-marker camera frame and business map fixture; verify real worker results and capture reduced-motion 1280.png and 390.png. Run a genuine design-critic, then open PR and uak done routed to a Claude reviewer.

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
