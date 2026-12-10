# ADR-0010 — Repository layout, languages and dependency pinning

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval. **None of the code directories below exist yet**; they are created by the milestone that first needs them.
- **Date:** 2026-11-11

## Decision

### Languages

- **Host:** Python 3.12, one package, managed with `uv` (lock file committed).
- **Client:** TypeScript, Three.js, Vite; `npm` with a committed lock file.
- **Contracts:** JSON Schema 2020-12 under `specs/`; the host and client both validate against the same files.

### Target layout

```
.
├── CLAUDE.md, AGENTS.md, README.md, START_HERE_FOR_CLAUDE.md
├── .claude/skills/              existing SDD and project skills (unchanged)
├── .sdd/context/                owner decisions, assumptions, project context
├── .sdd/changes/                one workspace per change, with evidence
├── docs/                        product, architecture (ADRs), planning, validation, references
├── specs/                       requirements and JSON Schema contracts (canonical)
├── templates/                   SDD document templates (existing)
├── scripts/                     repository validators (exist today)
│
│   ── created later, by milestone ──────────────────────────────────────────
├── pyproject.toml, uv.lock      M-01
├── host/
│   └── irsp/                    Python package (neutral working name)
│       ├── contracts/           schema loading and validation          M-03
│       ├── robots/microduck/    robot adapter: obs/action, manifest    M-01 → M-03
│       ├── sim/                 fixed-step runtime, perturbations      M-03
│       ├── evaluation/          detectors, journal, replay, reports    M-03
│       ├── scenario/            compiler, bounds, template author      M-06
│       ├── interaction/         proxies, contact mapping               M-05
│       ├── server/              WebSocket + static file server         M-02 → M-04
│       ├── authors/             optional model-backed authors, speech  M-08
│       └── cli.py               `uv run irsp …` entry points
├── client/                      TypeScript WebXR application            M-02 → M-04
│   ├── src/net/                 socket, schema validation, time sync
│   ├── src/frames/              the single X↔W conversion (CONVENTIONS §1.1)
│   ├── src/view/                scene, interpolation, overlays
│   ├── src/xr/                  session, hands, controllers
│   └── src/ui/                  panels, badges, review screens
├── spikes/                      disposable feasibility code; never imported by host/ or client/
│   ├── m01_microduck_cpu/
│   └── m02_xr_link/
├── tests/
│   ├── unit/                    pure functions: transforms, detectors, bounds
│   ├── integration/             headless sim + scripted socket client
│   ├── contract/                code models vs JSON Schema
│   └── device/                  manual on-headset protocols and their record sheets
├── assets/
│   ├── README.md                how to fetch upstream assets; nothing third-party committed by default
│   └── manifests/               RobotModel and PolicyArtifact manifests (committed)
├── suites/                      locked evaluation suites (committed, digested)       M-07 → M-11
└── runs/                        local run directories (git-ignored)
```

### Rules

1. **Spikes are quarantined.** Code in `spikes/` exists to answer a feasibility question and to produce evidence. Product code may not import from it; anything worth keeping is rewritten against a requirement.
2. **Third-party assets are fetched, not committed.** Robot models, meshes and policy files are downloaded by a documented command into a git-ignored directory at a pinned revision, and their digests are checked against committed manifests. Reason: the Microduck meshes are CC BY-NC-SA 4.0 (non-commercial, share-alike) and policy files are large binaries; see ADR-0012 and `RISK-002`.
3. **Pin to what the robot's authors used.** The upstream Microduck project locks `mujoco 3.10.0`, `onnxruntime 1.24.4`, `numpy 2.4.1` on Python 3.12 (read from its lock file). The host starts on those exact versions so that policy behaviour is compared like-for-like. MuJoCo 4.0.0 (released 2026-11-06) is not adopted until the nominal-behaviour suite passes on it; its changelog notes numerical changes for some integrators.
4. **Install only what inference needs.** The upstream training stack (PyTorch with CUDA libraries, Warp, mjlab) is several gigabytes and needs a GPU; it is never installed by the default environment. Training dependencies live in an optional group that is not resolved by default (ADR-0011).
5. **One command per task, the same on every OS:** `uv run irsp <subcommand>` and `npm run <script>`. No shell scripts (ADR-0001).
6. **No secrets, recordings or environment captures in git** (`.gitignore` already covers policies, runs, captures and keys).

### Planned commands (none exists yet)

| Command | Purpose | Milestone |
|---|---|---|
| `python scripts/validate_foundation.py` | Structure and traceability check | exists |
| `uv run --with jsonschema python scripts/validate_contracts.py` | Schema and example check | exists |
| `uv run irsp assets fetch` | Download pinned robot model and policies, verify digests | M-01 |
| `uv run irsp sim check` | Load model, run policy, print real-time factor and a state digest | M-01 |
| `uv run irsp eval run <scenario> --seeds N` | Batch evaluation, writes runs and a report | M-03 |
| `uv run irsp eval replay <run_id>` | Re-execute and compare | M-03 |
| `uv run irsp serve` | Start host server for clients | M-04 |
| `npm run dev` / `npm run build` (in `client/`) | Client development / production build | M-02 |
| `uv run pytest` | Deterministic test suite | M-01 onward |

## Alternatives considered

- **Monorepo with separate Python packages per module:** more ceremony than a project this size needs; module boundaries are kept by directory and import rules.
- **Schemas generated from code models:** makes code the source of truth for contracts. Rejected; the schema is canonical (ADR-0009) and a contract test checks the code against it.
- **Committing upstream assets for convenience:** licence and size problems as above.
