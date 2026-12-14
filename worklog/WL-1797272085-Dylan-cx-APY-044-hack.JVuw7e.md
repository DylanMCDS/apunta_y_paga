# worklog/WL-1797272085-Dylan-cx-APY-044-hack.JVuw7e.md · APY-044

## Live summary
- Done: Pushed 56e8c057: Unity 2022.3 project version and AR Foundation 5.1.6/ARCore Extensions v1.48.0-arf5 manifest, shared Logic local package, and staff cookie login and anchor registration client with fake HTTP tests.
- Decision: Dylan confirmed in #1292 that APY-069 owns the backend. APY-044 sends lugar_id, cloud_anchor_id, expira_en (UTC ISO 8601) based on the provider acceptance; confirm wire fields in APY-069 (#1298). Legacy Bearer behavior remains covered by the original test; Unity must use StaffAnchorSession.
- Why: Backend POST /auth/personal/login issues apy_staff; fake HTTP proves the client flow while APY-069 is pending.
- Failing: Unity scene/runtime and build-time ARCORE_API_KEY injection remain pending. Unity Editor, mobile device and APY-069 live route are unavailable here.
- Commands: uak red APY-044: 2 new assertion failures, RED_OK; bash .uak/bin/q bash -c Verify: exit 0, 9 tests passed; git diff --check HEAD: exit 0; git push origin feat/apy-044: 56e8c057
- Next: Build runnable Unity AR scene and Mapear local (staff login, horizontal table raycast, HostCloudAnchorAsync and retry POST with same hosted ID). Add Android/iOS build configuration and ARCORE_API_KEY injection; API-key authorization limits TTL to 1 day, so document longer TTL requirements. Run full Verify and smoke, note APY-069 and device verification limitations in PR, then done --to Dylan-cc or Dylan-cc5.

## History
- 1797272085 | CLAIMED | Dylan-cx | claim; next: create the Unity project skeleton and the `Logic` library, write the xUnit tests, `uak red APY-044`.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797272104 | CLAIMED | Dylan-cx | checkpoint; next: In the APY-044 worktree, write the three specified xUnit tests and minimal C# stubs, then run bash .uak/bin/uak red APY-044 and confirm an assertion failure | Harness: codex | Model: codex-default
- 1797272109 | CLAIMED | Dylan-cx | handoff; next: In the APY-044 worktree, write the three specified xUnit tests and minimal C# stubs, then run bash .uak/bin/uak red APY-044 and confirm an assertion failure | Harness: codex | Model: codex-default
- 1797272651 | CLAIMED | Dylan-cx | heartbeat; lease until 1797275351 | Harness: codex | Model: codex-default
- 1797272817 | CLAIMED | Dylan-cx | checkpoint; next: Build the Unity AR Foundation project under mobile/ar, integrating the tested Logic assembly. Confirm the staff login and anchor provider contract, hook up Mapear local and build-time ARCORE_API_KEY, then run full Verify and smoke before PR and done routed to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797273295 | CLAIMED | Dylan-cx | handoff; next: Build the Unity AR Foundation project under mobile/ar, integrating the tested Logic assembly. Confirm the staff login and anchor provider contract, hook up Mapear local and build-time ARCORE_API_KEY, then run full Verify and smoke before PR and done routed to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797274817 | CLAIMED | Dylan-cx | heartbeat; lease until 1797277517 | Harness: codex | Model: codex-default
- 1797274825 | CLAIMED | Dylan-cx | checkpoint; next: Build the Unity scaffold and run the provided Verify; document that server registration and device build are unverified. | Harness: codex | Model: codex-default
- 1797275289 | CLAIMED | Dylan-cx | checkpoint; next: Build runnable Unity AR scene and Mapear local (staff login, horizontal table raycast, HostCloudAnchorAsync and retry POST with same hosted ID). Add Android/iOS build configuration and ARCORE_API_KEY injection; API-key authorization limits TTL to 1 day, so document longer TTL requirements. Run full Verify and smoke, note APY-069 and device verification limitations in PR, then done --to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
