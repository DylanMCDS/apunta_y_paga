# worklog/WL-1797272085-Dylan-cx-APY-044-hack.JVuw7e.md · APY-044

## Live summary
- Done: Existing MapearLocal commit be9cbe35 pushed; verified pinned SDK fields, build callbacks, and iOS generated runtime config.
- Decision: Use editor build wrapper and key-free platform settings.
- Why: The pinned SDK reads singleton fields and generates a preloaded iOS asset and Android manifest; key injection must be scoped to BuildPlayer.
- Failing: Unity Editor, device and APY-069 live route unavailable.
- Commands: uak next; uak status --task APY-044; uak pace; inspected local pinned SDK source.
- Next: Implement and verify Unity build configuration criterion, then hand off at critical pace.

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
- 1797275294 | CLAIMED | Dylan-cx | handoff; next: Build runnable Unity AR scene and Mapear local (staff login, horizontal table raycast, HostCloudAnchorAsync and retry POST with same hosted ID). Add Android/iOS build configuration and ARCORE_API_KEY injection; API-key authorization limits TTL to 1 day, so document longer TTL requirements. Run full Verify and smoke, note APY-069 and device verification limitations in PR, then done --to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797275710 | CLAIMED | Dylan-cx | heartbeat; lease until 1797278410 | Harness: codex | Model: codex-default
- 1797276106 | CLAIMED | Dylan-cx | checkpoint; next: Configure Android/iOS XR loaders, iOS support and platform player settings. Inject only build-time ARCORE_API_KEY via pinned ARCoreExtensionsProjectSettings API and prevent persistence to committed assets. Document keyless/token authorization for TTL longer than one day, run Verify and smoke, then ship with Unity/device and APY-069 limitations explicit. Route done to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797276118 | CLAIMED | Dylan-cx | handoff; next: Configure Android/iOS XR loaders, iOS support and platform player settings. Inject only build-time ARCORE_API_KEY via pinned ARCoreExtensionsProjectSettings API and prevent persistence to committed assets. Document keyless/token authorization for TTL longer than one day, run Verify and smoke, then ship with Unity/device and APY-069 limitations explicit. Route done to Dylan-cc or Dylan-cc5. | Harness: codex | Model: codex-default
- 1797278173 | CLAIMED | Dylan-cx | heartbeat; lease until 1797280873 | Harness: codex | Model: codex-default
- 1797278231 | CLAIMED | Dylan-cx | checkpoint; next: Implement and verify Unity build configuration criterion, then hand off at critical pace. | Harness: codex | Model: codex-default
