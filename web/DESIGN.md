# DESIGN · Apunta y Cobra

> Written by `/uak-design-lock` (APY-003) from the direction Dylan picked by looking (R3, 2026-12-07, `.uak/design/rounds/R3/picks.json`).
> Global changes after the lock (theme, palette, type, shell) need a human-approved `uak decision`.

## Direction
- Name: `Paper & ink / Night ledger` (one system, two themes) · Intent: a sober, professional ledger of the venue: the owner sees every table and its money at a glance and charges with one tap.
- The one memorable element: the isometric 3D model of the venue (tables as volumes with stools, low cut-away walls, bar, door), colored by table state. Everything else is calm: paper or night ground, hairlines, mono figures.
- References: `web/public/design-lock/screens/` (the locked screens below); the R2/R3 picks and Dylan's override in `.uak/design/rounds/R3/OVERRIDE.md`. No external product references were given.
- Themes: **claro** = R3 v1 "Paper & ink" (default) and **oscuro** = R3 v2 "Night ledger". Same layout, components and map; only color tokens differ. The OS decides (`prefers-color-scheme`) until the toggle in the NavBar stores a choice (`[data-theme]` on the `html` element, `localStorage` key `aya-tema`).

## Type
- Families: display and body `IBM Plex Sans` · numbers `IBM Plex Mono` (tabular, the ledger)
- Scale (px, ratio ≥ 1.25, 6 steps at most): `12 / 14 / 16 / 20 / 28 / 48`
- Body: `16` px · line height `1.5` · hero display `48` px · tabular figures for numbers: yes (`.tnum`, every amount, count and table figure)

## Space and shape
- Spacing scale (px): `4 / 8 / 12 / 16 / 24 / 32 / 48 / 64` (use 3-4 steps per screen)
- Radius family: `8 / 14 / 22` (`--radius-sm/md/lg`), buttons and chips are pills · elevation: one level (`--shadow`, Tailwind `shadow-card`), hairlines `1px var(--line)`
- Content width `1200` px · side panel `380` px

## Color (tokens in `web/src/index.css`)
| Token | Value (claro / oscuro) | Job |
|---|---|---|
| `--bg` | `#f6f4ef` / `#0e1014` | page (paper / night) |
| `--surface` | `#ffffff` / `#161920` | the one container level |
| `--text` / `--text-2` | `#1b1916`, `#5c584f` / `#ecebe6`, `#a19e97` | body / secondary |
| `--accent` | `#7e14ff` / `#a77bff` | the primary action and the brand moment, nothing else |
| `--accent-ink` | `#ffffff` / `#0e1014` | text on the accent (≥ 4.5:1) |
| `--ok` / `--warn` / `--bad` | `#1d7a53`, `#e9b145`, `#b42318` / `#5ee3ad`, `#f1c04f`, `#ff7b6c` | data states only (ok = pagado, mint at night) |
| `--ok-ink` / `--warn-ink` / `--bad-ink` | `#ffffff`, `#1b1916`, `#ffffff` / `#0e1014` ×3 | text on each state color (≥ 4.5:1) |
Map-only tokens: `--st-libre`, `--st-comiendo`, `--st-cuenta`, `--st-cobrando`, `--st-pagado`, `--wall`, `--floor`, `--sunken`, `--accent-soft`.
Disabled: a disabled primary is a `--sunken` fill with `--text-2` text and a hairline, never the accent at low opacity.

## Shell (owned by the design lock task)
- `AppShell` · `NavBar` (brand mark = the table sign's marker, `segmented` pill for views: Mapa, Cobrar; theme toggle on the right) · `PageHeader` · `PageLayout` (`map`, `detail`, `flow`)
- At 390 wide: the views move to a fixed bottom bar (Mapa, Cobrar); customer pages (`/l/:token`) use the guest shell: brand bar only, no owner views.
- Routing contract: a feature adds `web/src/features/<name>/route.tsx` exporting `route: FeatureRoute` (`{ path, Component, shell }`, see `web/src/lib/ui/router.ts`). `App.tsx` discovers it and a feature at `/negocio`, `/cobrar` or `/l/:token` replaces the locked stand-in. Nobody else edits `App.tsx`.

## Screens: one recipe and one hero each
| Screen | Recipe (skill `product-ui` §2) | Hero |
|---|---|---|
| Owner map `/negocio` (wow, locked: `mapa-*`) | map + panel | the isometric venue with 6 tables colored by state: a three.js stage (`VenueStage`, orthographic iso camera, primitives, soft sway, DPR<=2, 30 fps, paused when hidden; table labels are HTML buttons over the canvas) with the still SVG (`VenueMapStill`) when there is no WebGL or motion is reduced; panel = stats + ChargeCard |
| Cobrar camera `/cobrar` (locked: `cobrar-*`) | map + panel (camera is the stage) | the viewfinder with the detected "Mesa 4" box; panel = ChargeCard |
| Customer table page `/l/:token` (locked: `mesa-*`) | detail | the live bill total in mono, then tip and split |
| Waiter catalog | flow | the product grid with quantity steppers |
| Payment / ticket | detail | the paid amount and "Pagado · CoDi" chip |
| Landing | `landing-story` | the wow as a real screenshot |

Locked captures: `web/public/design-lock/screens/{mapa,cobrar,mesa}[-oscuro]-{1280,390}.png` (reduced motion). Kit: `web/src/lib/ui/` (`Button`, `Surface`, `Chip`, `Stat`, `Legend`, `SectionHeader`, `DemoBadge`, `ChargeCard`, `VenueMap`, sizes `sm`/`md`).

## AI tells we refuse
- A colored side stripe on rows or cards · a card inside a card · a grid of equal boxes
- Purple-blue gradients, glass on every surface, emoji as icons, tracked-out uppercase eyebrows over every heading
- Three equal pricing or feature cards · every label in the same weight · `demo:`, `undefined` or raw IDs on screen
- Glow, neon or gradient haze on the map; the 3D stays primitives with sober state colors
- More than one accent-filled button on a screen (selected options use the ink outline)
- Amounts in a proportional font, or without two decimals and the `$`
