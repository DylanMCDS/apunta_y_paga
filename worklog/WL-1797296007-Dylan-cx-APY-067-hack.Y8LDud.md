# worklog/WL-1797296007-Dylan-cx-APY-067-hack.Y8LDud.md · APY-067

## Live summary
- Done: Implemented reticle selection, tappable markers, unknown-marker charge guard, downscaled worker scan and crop refinement, and pose export.
- Decision: Preserved the existing five-second fallback and retained tapped markers while visible.
- Why: Existing tests cover fallback and charge behavior. Pose uses the printed 20 cm marker and estimated focal length.
- Failing: Verify in progress. Browser captures and critic pending.
- Commands: git diff --check
- Next: Collect Verify output, commit and push once green, then capture and verify the camera UI.

## History
- 1797296007 | CLAIMED | Dylan-cx | claim; next: write the tests with recorded detections, `uak red APY-067`, then `detection.ts`.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797296024 | CLAIMED | Dylan-cx | checkpoint; next: Read the task brief and required UI guidance, then write the four named tests and a stub. Run bash .uak/bin/uak red APY-067 in this worktree. | Harness: codex | Model: codex-default
- 1797296049 | CLAIMED | Dylan-cx | handoff; next: Read the task brief and required UI guidance, then write the four named tests and a stub. Run bash .uak/bin/uak red APY-067 in this worktree. | Harness: codex | Model: codex-default
- 1797296875 | CLAIMED | Dylan-cx | heartbeat; lease until 1797299575 | Harness: codex | Model: codex-default
- 1797296992 | CLAIMED | Dylan-cx | checkpoint; next: Implement nearest selection including unknown IDs, tappable dimmed markers, Spanish warning with no charge card, worker downscale and full-resolution crop re-detection, and pose export. Run Verify and the camera UI gate. Preserve the tests and stub in the working tree and reuse the recorded red. | Harness: codex | Model: codex-default
- 1797297001 | CLAIMED | Dylan-cx | handoff; next: Implement nearest selection including unknown IDs, tappable dimmed markers, Spanish warning with no charge card, worker downscale and full-resolution crop re-detection, and pose export. Run Verify and the camera UI gate. Preserve the tests and stub in the working tree and reuse the recorded red. | Harness: codex | Model: codex-default
- 1797298497 | CLAIMED | Dylan-cx | checkpoint; next: Collect Verify output, commit and push once green, then capture and verify the camera UI. | Harness: codex | Model: codex-default
