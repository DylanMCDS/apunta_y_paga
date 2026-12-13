# PROJECT · Apunta y Cobra — Hackatón México 2026 (sprint mode)

> Filled in by `/uak-setup` with the human at minute 0. uak reads the flat fields of the last block from
> the remote `main`, so a stale worktree can never change permissions.

## Event
| Field | Value |
|---|---|
| Event / challenge | Hackatón México 2026 (pey · AI Builders México · SpaceXAI; SEDECO CDMX aliado) · cobros CoDi con la API de pey · https://hackatonmexico.com · rules https://hackatonmexico.com/reglas (v. 4 nov 2026) · portal https://pey.build · product (working name): Apunta y Cobra |
| Start | 2026-12-06 17:40 America/Mexico_City (team start; the official Periodo de Construcción began 2026-11-14) |
| Official deadline | Team deadline (set by Dylan): 2026-12-12 12:00 America/Mexico_City. Official: Postulación closes 2026-12-10 23:59 and Entregas close 2026-12-12 23:59 Hora Oficial (CDMX), Portal timestamp only, no late entries (rules §5, §10, §18) · platforms: Portal https://pey.build · repo github.com/DylanMCDS/apunta_y_paga (public) |
| Freeze | Tue 2026-12-15 20:00 America/Mexico_City (`Freeze-Epoch: 1797386400`, moved by Dylan on 2026-12-13; originally set by `uak clock`) · design lock Sun 18:40 · first claim by Sun 19:40 · plan-B video Wed 14:50 |
| Clean rehearsal / plan B | Sat 2026-12-12 10:00 America/Mexico_City |
| Internal submission | Sat 2026-12-12 11:00 America/Mexico_City (the Portal still accepts until 23:59, but the team deadline is 12:00) |
| Humans | Dylan (GitHub DylanMCDS), Fernando (FerVarg24), David (devmoraless), Sebastian (Seebaastiaan) · submission owner: Dylan (DylanMCDS) (starts at T−8 h) |
| Agents | Dylan-cc, Dylan-cc2, Dylan-cc3, Dylan-cc4, Dylan-cc5 (Dylan, Claude Code), Dylan-cx, Dylan-cx2 (Dylan, Codex); Fernando, David, Sebastian (each teammate's agent uses their own name; tool not yet stated). Dylan runs 7 agents on one machine (Max-Worktree-Agents 8). On 2026-12-06 he reassigned ready wave-2 tasks APY-002, APY-003, APY-005 and APY-009 to his agents; Fernando, David and Sebastian keep their other tasks |
| Machines | each person's own laptop (details not provided) · ports already taken: none known (doctor: common ports free) |

## Official rubric (weights sum to 100)
| ID | Criterion | Weight | Evidence in the demo |
|---|---|---:|---|
| C1 | Uso de CoDi y del API de pey: el cobro CoDi es parte real y bien resuelta de la experiencia (funciona, claro para quien paga, aprovecha sin comisión / instantáneo / QR / push / enlace) | 30 | see IDEA.md §8 |
| C2 | Impacto y relevancia: a quién le sirve y cuánto (valor para clientes y viabilidad en un proyecto comercial) | 25 | see IDEA.md §8 |
| C3 | Ejecución técnica: calidad, solidez y seguridad de lo construido en el Periodo de Construcción, en proporción al equipo y al tiempo | 15 | see IDEA.md §8 |
| C4 | Experiencia y diseño: qué tan fácil, claro y agradable es usarlo, incluido el momento de pagar | 15 | see IDEA.md §8 |
| C5 | Originalidad: qué tan nueva es la idea o su ejecución frente a lo que ya existe en México | 15 | see IDEA.md §8 |

Source: https://hackatonmexico.com/reglas §11 (each criterion scored 1–10, weighted average; tie-break: C1, then C2). Categories and prizes live in a separate "Documento de Premios" (bounties published by 2026-11-30) that I could not find published; it may add category criteria.

## Event rules
| Topic | Confirmed rule | Source |
|---|---|---|
| AI use / prior code | AI tools allowed without restriction or declaration. Prior code/components allowed if declared in the Entrega (what existed vs. what was built). The CoDi/pey integration and the substantial part must be built between 2026-11-14 and the close of Entregas. | https://hackatonmexico.com/reglas §9 |
| Data and licenses | Third-party libs/models/APIs allowed under their licences. pey Credentials never in public repos or client-side code (this repo is public); do not store data the pey docs mark as non-storable; report credential compromise to pey within 24 h. | https://hackatonmexico.com/reglas §8.6, §9.4 |
| Pitch and video limits | Demo video ≤ 3 min, public or by link, showing the whole CoDi charge flow from the Mensaje de Cobro to the project reacting to the result · description ≤ 500 words (must say how it uses the pey API) · test instructions ≤ 1000 words · Spanish or English. | https://hackatonmexico.com/reglas §10 |
| Repository requirements and disqualification rules | Repo link is optional (public, or private with read access for the Portal account). Required: Demo Pública reachable without invitation (test credentials if login), declaration of prior/third-party components, final member list matching the Portal. Postulación by 2026-12-10 23:59 with every member registered and linked; team max 5; one Entrega per project; name must not include "pey" or "CoDi". Disqualifiers: undeclared prior work, fake data/multiple accounts, plagiarism, substituting the project, forbidden content (§7). Incomplete Entrega or non-working demo/video at close = not delivered. | https://hackatonmexico.com/reglas §4–§7, §9, §10 |
| Sponsor requirements, if required by the official rules | The project must generate at least one real CoDi Mensaje de Cobro (QR, push or link) through the pey API and react to its result (e.g. status webhooks); decorative or simulated integration does not qualify. Must run in pey's production environment, which requires an integrator who is a persona moral or persona física con actividad empresarial with their own CLABE, validated by pey (no guarantee before the close). | https://hackatonmexico.com/reglas §6.2, §6.3, §8.2 |

## Plan B
- A video of the whole flow at `<path: not decided>` (v1 at T−50%, final at T−2 h). Use it if the network, the microphone or the pey/CoDi production API fails. The rules require the demo video to show a real CoDi charge anyway.

## Executable config
A human sets `yes`. A missing field means `no`.

```text
Mode: sprint
Backlog-Proposed-Epoch: 0
Backlog-Approved: yes
Autonomy: yes
Auto-Merge: yes
Review-Mode: claims
Plan-Channel: claims
Freeze-Epoch: 1797386400
Lease-Seconds: 2700
Review-Lease-Seconds: 14400
Events-Per-Session: 100
Checkpoint-Percent: 60
Merge-Lease-Seconds: 1800
Merge-Wait-Seconds: 180
Merge-Adopt-Seconds: 300
Max-Parallel-Subagents: 4
Opus-Subagents-Per-Session: 2
Pace: auto
Subagent-Hard-Cap: 6
Strong-Hard-Cap: 3
Subagents-Per-Session: 40
Subagents-Per-Machine: 8
Subagent-Burst-Per-Minute: 6
Max-Worktree-Agents: 8
Blackbox: on
Live-URL: -
Additive-Paths: -
UI-Paths: web/src/
Test-First: yes
```
Start-Epoch: 1796600400
Deadline-Epoch: 1797098400
