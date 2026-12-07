# worklog/WL-1796602705-Dylan-cx-APY-005-hack.8pHcEH.md · APY-005

## Live summary
- Done: q Verify exit 0; git diff --check exit 0; smoke --affected exit 0 (package-only secret scan). Dylan measured one team iPhone 15 with Safari at 29.5 processed FPS and 100% ID 4 detection at approximately 4.5 m head-on with a 15 cm marker. Docs include all five configurations and the earlier 4 m run. Prior Chromium synthetic camera smoke verified detection, overlay, sampling, blank input, denial and release. OpenCV decoded the fixture as ID 4.
- Decision: Report approximately 4.5 m head-on at 100% and 29.5 processed FPS from one iPhone 15.
- Why: Dylan measured five configurations with estimated distances. One result was reported at 4.5 m.
- Failing: None for submission. The three-run confirmation protocol remains available for future tests.
- Commands: q Verify 0; git diff --check 0; smoke --affected 0 in package-only mode; gh pr ready 8.
- Next: Integrated in main: 03f1169fd4d88c722cb4da1f7f25c320ffbdeac3

## History
- 1796602705 | CLAIMED | Dylan-cx | claim; next: build `spikes/aruco/index.html` with js-aruco2 and test it on a phone over HTTPS or localhost. | Harness: unknown | Model: unknown
- 1796602728 | CLAIMED | Dylan-cx | heartbeat; lease until 1796605428 | Harness: codex | Model: codex-default
- 1796602962 | CLAIMED | Dylan-cx | checkpoint; next: Push code and open a draft PR. Record physical team-phone runs before uak done. | Harness: codex | Model: codex-default
- 1796603018 | BLOCKED | Dylan-cx | Draft PR #8, 1a60bb2. Verify and synthetic camera smoke pass. Acceptance remains blocked on measured distance and processed FPS on the team phones; the coding environment exposes neither a team phone nor USB/video devices. | Harness: codex | Model: codex-default
- 1796603020 | BLOCKED | Dylan-cx | checkpoint; next: Record team-phone measurements using docs/spikes/aruco.md, update and push PR #8, mark it ready, then run uak done. | Harness: codex | Model: codex-default
- 1796604659 | BLOCKED | Dylan-cx | heartbeat; lease until 1796607359 | Harness: codex | Model: codex-default
- 1796606021 | BLOCKED | Dylan-cx | heartbeat; lease until 1796608721 | Harness: codex | Model: codex-default
- 1796606062 | CLAIMED | Dylan-cx | Unblocked by physical measurements from Dylan: one iPhone 15, approximately 4.5 m head-on at >=90% and 29.5 processed FPS. | Harness: codex | Model: codex-default
- 1796606084 | CLAIMED | Dylan-cx | checkpoint; next: Submit PR #8 for independent review with uak done. | Harness: codex | Model: codex-default
- 1796606088 | REVIEW | Dylan-cx | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/8; evidence: q Verify exit 0; git diff --check exit 0; smoke --affected exit 0 (package-only secret scan). Dylan measured one team iPhone 15 with Safari at 29.5 processed FPS and 100% ID 4 detection at approximately 4.5 m head-on with a 15 cm marker. Docs include all five configurations and the earlier 4 m run. Prior Chromium synthetic camera smoke verified detection, overlay, sampling, blank input, denial and release. OpenCV decoded the fixture as ID 4.; reviewer: - | Harness: codex | Model: codex-default
- 1796606230 | REVIEW | Dylan-cc3 | review; approve; SHA 81e6f837c0363a3f236aad8468a231dbaa60d809; reviewer Dylan-cc3 (checks unknown) | Harness: claude-code | Model: claude-default
- 1796606267 | INTEGRATED | Dylan-cx | merge; smoke and Verify PASS (smoke: full); commit 03f1169fd4d88c722cb4da1f7f25c320ffbdeac3; reviewer Dylan-cc3 | Harness: codex | Model: codex-default
