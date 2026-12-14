# worklog/WL-1797272085-Dylan-cx-APY-044-hack.JVuw7e.md · APY-044

## Live summary
- Done: Pure C# criterion committed and pushed as f2b69d3e. RED_OK recorded on failing xUnit assertions; green passed 7 of 7 cases.
- Decision: Use netstandard2.1 logic for Unity reuse and net8.0 xUnit. JSON uses anchor_id and lugar_id from the idea and assumes Bearer staff authentication.
- Why: Keep anchor logic independently testable from the Unity Editor and finish only the current criterion at critical pace.
- Failing: Unity project, host flow, staff login, key injection, and full Verify are pending. Backend route and staff-auth contract have not been exercised live.
- Commands: bash .uak/bin/uak red APY-044 -> RED_OK; bash .uak/bin/q dotnet test mobile/ar/Logic.Tests/Logic.Tests.csproj -> exit 0, 7 passed; git push -u origin feat/apy-044 -> succeeded. Temporary SDK: /tmp/apy-044-dotnet with dotnet in existing user PATH.
- Next: Build the Unity AR Foundation project under mobile/ar, integrating the tested Logic assembly. Confirm the staff login and anchor provider contract, hook up Mapear local and build-time ARCORE_API_KEY, then run full Verify and smoke before PR and done routed to Dylan-cc or Dylan-cc5.

## History
- 1797272085 | CLAIMED | Dylan-cx | claim; next: create the Unity project skeleton and the `Logic` library, write the xUnit tests, `uak red APY-044`.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797272104 | CLAIMED | Dylan-cx | checkpoint; next: In the APY-044 worktree, write the three specified xUnit tests and minimal C# stubs, then run bash .uak/bin/uak red APY-044 and confirm an assertion failure | Harness: codex | Model: codex-default
- 1797272109 | CLAIMED | Dylan-cx | handoff; next: In the APY-044 worktree, write the three specified xUnit tests and minimal C# stubs, then run bash .uak/bin/uak red APY-044 and confirm an assertion failure | Harness: codex | Model: codex-default
- 1797272651 | CLAIMED | Dylan-cx | heartbeat; lease until 1797275351 | Harness: codex | Model: codex-default
- 1797272817 | CLAIMED | Dylan-cx | checkpoint; next: Build the Unity AR Foundation project under mobile/ar, integrating the tested Logic assembly. Confirm the staff login and anchor provider contract, hook up Mapear local and build-time ARCORE_API_KEY, then run full Verify and smoke before PR and done routed to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797273295 | CLAIMED | Dylan-cx | handoff; next: Build the Unity AR Foundation project under mobile/ar, integrating the tested Logic assembly. Confirm the staff login and anchor provider contract, hook up Mapear local and build-time ARCORE_API_KEY, then run full Verify and smoke before PR and done routed to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797274817 | CLAIMED | Dylan-cx | heartbeat; lease until 1797277517 | Harness: codex | Model: codex-default
