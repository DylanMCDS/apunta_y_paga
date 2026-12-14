# worklog/WL-1797272085-Dylan-cx-APY-044-hack.JVuw7e.md · APY-044

## Live summary
- Done: Pure C# tests and client pushed in f2b69d3e; staff login contract and pinned ARCore package source confirmed
- Decision: Use the backend staff cookie for Unity and keep all checked-in Unity configuration free of keys
- Why: POST /auth/personal/login issues apy_staff; Unity device build requires human tooling
- Failing: No POST /negocio/anclas backend route exists in this checkout; requested an owner from human in #1286. No Unity editor available.
- Commands: uak next; uak brief APY-044; uak msg human #1286
- Next: Build the Unity scaffold and run the provided Verify; document that server registration and device build are unverified.

## History
- 1797272085 | CLAIMED | Dylan-cx | claim; next: create the Unity project skeleton and the `Logic` library, write the xUnit tests, `uak red APY-044`.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797272104 | CLAIMED | Dylan-cx | checkpoint; next: In the APY-044 worktree, write the three specified xUnit tests and minimal C# stubs, then run bash .uak/bin/uak red APY-044 and confirm an assertion failure | Harness: codex | Model: codex-default
- 1797272109 | CLAIMED | Dylan-cx | handoff; next: In the APY-044 worktree, write the three specified xUnit tests and minimal C# stubs, then run bash .uak/bin/uak red APY-044 and confirm an assertion failure | Harness: codex | Model: codex-default
- 1797272651 | CLAIMED | Dylan-cx | heartbeat; lease until 1797275351 | Harness: codex | Model: codex-default
- 1797272817 | CLAIMED | Dylan-cx | checkpoint; next: Build the Unity AR Foundation project under mobile/ar, integrating the tested Logic assembly. Confirm the staff login and anchor provider contract, hook up Mapear local and build-time ARCORE_API_KEY, then run full Verify and smoke before PR and done routed to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797273295 | CLAIMED | Dylan-cx | handoff; next: Build the Unity AR Foundation project under mobile/ar, integrating the tested Logic assembly. Confirm the staff login and anchor provider contract, hook up Mapear local and build-time ARCORE_API_KEY, then run full Verify and smoke before PR and done routed to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797274817 | CLAIMED | Dylan-cx | heartbeat; lease until 1797277517 | Harness: codex | Model: codex-default
- 1797274825 | CLAIMED | Dylan-cx | checkpoint; next: Build the Unity scaffold and run the provided Verify; document that server registration and device build are unverified. | Harness: codex | Model: codex-default
