# worklog/WL-1797296007-Dylan-cx-APY-067-hack.Y8LDud.md · APY-067

## Live summary
- Done: Loaded task and camera UI guidance, installed locked web dependencies, and wrote all four named tests plus the pose transform stub. RED_OK at 877d65e: 4 failed, 19 passed on assertions.
- Decision: Used camera-level tests for selection, tapping, and the warning. The pose test covers the camera position in the sign coordinate frame.
- Why: Critical pace. The red checkpoint is recorded and the branch tip stays green for review.
- Failing: Expected red across the four new tests. Implementation, Verify, browser captures and critic are pending.
- Commands: npm --prefix web ci --no-audit --no-fund | bash .uak/bin/uak red APY-067
- Next: Implement nearest selection including unknown IDs, tappable dimmed markers, Spanish warning with no charge card, worker downscale and full-resolution crop re-detection, and pose export. Run Verify and the camera UI gate. Preserve the tests and stub in the working tree and reuse the recorded red.

## History
- 1797296007 | CLAIMED | Dylan-cx | claim; next: write the tests with recorded detections, `uak red APY-067`, then `detection.ts`.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797296024 | CLAIMED | Dylan-cx | checkpoint; next: Read the task brief and required UI guidance, then write the four named tests and a stub. Run bash .uak/bin/uak red APY-067 in this worktree. | Harness: codex | Model: codex-default
- 1797296049 | CLAIMED | Dylan-cx | handoff; next: Read the task brief and required UI guidance, then write the four named tests and a stub. Run bash .uak/bin/uak red APY-067 in this worktree. | Harness: codex | Model: codex-default
- 1797296875 | CLAIMED | Dylan-cx | heartbeat; lease until 1797299575 | Harness: codex | Model: codex-default
- 1797296992 | CLAIMED | Dylan-cx | checkpoint; next: Implement nearest selection including unknown IDs, tappable dimmed markers, Spanish warning with no charge card, worker downscale and full-resolution crop re-detection, and pose export. Run Verify and the camera UI gate. Preserve the tests and stub in the working tree and reuse the recorded red. | Harness: codex | Model: codex-default
- 1797297001 | CLAIMED | Dylan-cx | handoff; next: Implement nearest selection including unknown IDs, tappable dimmed markers, Spanish warning with no charge card, worker downscale and full-resolution crop re-detection, and pose export. Run Verify and the camera UI gate. Preserve the tests and stub in the working tree and reuse the recorded red. | Harness: codex | Model: codex-default
