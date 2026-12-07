# worklog/WL-1796675207-sebastian-2-APY-021-hack.KiagZB.md · APY-021

## Live summary
- Done: landing route + Landing.tsx (hero capture, one line, 3 steps, 2 sourced numbers, ask); screenshots 1280/390 in .uak-shots/APY-021; committed 91d077f, pushed
- Decision: hero = cropped real Cobrar capture (mocked map, fake camera, stub detector); numbers only from IDEA §10 (sunday ~10-15 min, CoDi 21 M)
- Why: landing needs the wow as a real screen; §10 is the only allowed source
- Failing: design-lint red: catalogo/route.tsx:162 text-3xl/lg:text-4xl pushes type sizes past 6 (pre-existing, outside Paths)
- Commands: npm --prefix web run build (green); bash .uak/bin/design-lint (1 finding: App.tsx:1 type sizes, from catalogo)
- Next: open PR to main; hand off to design-critic (not run by me; no uak done)

## History
- 1796675207 | CLAIMED | sebastian-2 | claim; next: run the skill `landing-story` with IDEA.md and the APY-014 screenshot.; lessons shown #2 | Harness: unknown | Model: unknown
- 1796675541 | CLAIMED | sebastian-2 | checkpoint; next: open PR to main; hand off to design-critic (not run by me; no uak done) | Harness: unknown | Model: unknown
