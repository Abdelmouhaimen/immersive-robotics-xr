# CLAUDE.md — project AI development instructions

**Read `PLAN.md` first, then `START_HERE_FOR_CLAUDE.md` for the original brief.** This repository contains a planning and specification foundation. It does **not** contain a working Quest/Microduck product. Do not claim it does.

## Authority order for product work

1. User-confirmed decisions: `.sdd/context/DECISIONS.md`.
2. Current task and explicit new owner directions.
3. Approved normative specs (`specs/<module>/requirements.md` — all currently `PROPOSED`).
4. Architecture decisions (`docs/architecture/adr/`), interface/data contracts (`specs/**/*.schema.json`), conventions (`docs/architecture/CONVENTIONS.md`).
5. Product vision/capability inventory (full vision, not commitment to current milestone).
6. Agent recommendations and external examples (unapproved until reviewed).

If conflict exists, surface it. The assistant may recommend architecture and milestones; it may not silently reverse confirmed decisions or the first-demo priorities.

## Hard rules

- **Platform (DEC-017, 2026-11-11):** development is currently on the owner's **Linux PC without a GPU**. Every required path must run CPU-only on Linux. This amends the earlier Windows-only rule; the conflict is recorded in `DECISIONS.md`.
- **Keep Windows working (DEC-018, interpretation awaiting owner confirmation):** native Windows remains a later target, verified in milestone M-10. On Windows, no WSL. Therefore: **OS-neutral commands only** — `uv run …` and `npm run …`; no Bash, PowerShell or batch scripts in required paths; no POSIX-only Python modules; `pathlib` paths. See ADR-0001.
- **No GPU-required path** for the core experience. Remote services: **OpenAI** (LLM, vision) and **Deepgram** (speech-to-text, text-to-speech) are owner-approved (DEC-020); keys live in the git-ignored `.env` — never print, log or commit them, and do not read `.env` yourself (it is permission-blocked). Any other remote service still needs explicit approval. Keep the offline template author as a fallback.
- **Disk on the development host:** 55 GB free on 2026-11-27 (it was 5.7 GiB on 2026-11-11). Still check free space before installing large toolchains.
- Runtime: **host PC + Quest 3 client (WebXR in Quest Browser, ADR-0002)**, first robot **simulated Microduck**.
- **Genuine MuJoCo dynamics and real robot policy inference** before claiming evaluation. Don't substitute falls/forces with animation.
- **RL PPO training is a future milestone** (M-17/M-18, needs a GPU); never disguise checkpoint swapping or recorded playback as learning. Until then the product says training is not available.
- Hand/controller input is **pose tracking**, not measured contact force. Forces from pushes are model-based estimates: state the contact mapping and its version (ADR-0005).
- Every generated scenario is **schema-validated** and bounded before execution; out-of-bounds values are **rejected, not clamped**; LLM text is never executable (ADR-0006).
- Don't report hardware tests as passing without running on an actual Quest; desktop emulation is not the same.
- Record dependency versions, asset provenance, licences, seeds, policy hashes and measured test evidence.
- **Nemesis parity first (DEC-019, 2026-11-22):** reproduce Nemesis's features by studying its methods, then return to the Quest track. Plan: `docs/planning/NEMESIS_PARITY.md`. Study: `docs/references/nemesis-study/`. Its source is in `inspiration/nemesis/` (git-ignored, **no licence**): read it, never copy code, prompts, UI text or design into this project, never run it.
- **Licences:** Microduck code/MJCF are Apache-2.0 but its **STL meshes are CC BY-NC-SA 4.0 (non-commercial)**. Fetch third-party assets at pinned revisions; never commit them. Nemesis has **no licence** — take ideas only, never code or text. Avoid copying Nemesis/ControlAnything branding, names, UI or code (ADR-0012; names to avoid are listed in `docs/product/DIFFERENTIATION.md`).
- No secret credentials, personal recordings, or environment images committed.
- The owner delegated **feature sequencing**. Choose milestones and explain reasons rather than repeatedly asking the owner to select features.
- Sub-agents: the owner asked on 2026-11-11 that sub-agents run on Sonnet.

## Where things are

| Need | File |
|---|---|
| The plan in one page | `PLAN.md` |
| Roadmap and gates | `docs/planning/MILESTONES.md` |
| Architecture | `docs/architecture/SYSTEM_OVERVIEW.md`, `docs/architecture/adr/` |
| Frames, units, time, IDs | `docs/architecture/CONVENTIONS.md` |
| Behaviour requirements | `specs/<module>/requirements.md` |
| Data contracts and examples | `specs/**/*.schema.json`, `specs/**/examples/` |
| What may be claimed | `docs/validation/EVIDENCE_RULES.md` |
| Test approach and first-demo protocol | `docs/validation/TEST_STRATEGY.md` |
| Risks and unproven assumptions | `docs/planning/RISK_REGISTER.md`, `.sdd/context/assumptions.md` |
| Capability coverage | `docs/planning/BACKLOG_TRACEABILITY.md` |

## Checks to run before proposing any change

```
python3 scripts/validate_foundation.py
python3 scripts/validate_contracts.py        # or: uv run --with jsonschema python scripts/validate_contracts.py
```

Both check documents only. They are not physics, Windows or headset tests.

## Skills

`.claude/skills` holds the SDD lifecycle (`/understand-me`, `/interrogate`, `/sdd-*`) and project-domain skills (`/project-*`). Apply skill guidance when relevant; do not run a discovery question round when the owner has already said to decide implementation order. Note: `/project-windows-compat` was written for the original Windows-only brief; read it together with ADR-0001 and `docs/architecture/PLATFORM_COMPATIBILITY_MATRIX.md`.

## Evidence vocabulary

Use `CONFIRMED`, `PROPOSED`, `UNVERIFIED`, `DEFERRED`, `IMPLEMENTED`, `TESTED_ON_LINUX`, `TESTED_ON_WINDOWS`, `TESTED_ON_QUEST`, `MOCK`, `REPLAY`, `ESTIMATED` accurately (definitions in `docs/validation/EVIDENCE_RULES.md`). Model outputs, readmes and code existence do not constitute user-hardware verification. `TESTED_ON_LINUX` says nothing about Windows or the headset.

## Current state and next task

- 2026-11-11: planning foundation delivered (M-00).
- 2026-11-22: owner redirected to Nemesis parity first (DEC-019) and approved OpenAI + Deepgram (DEC-020). Nemesis studied; parity plan and new build order written (`docs/planning/NEMESIS_PARITY.md` §3).
- 2026-11-22: blockers cleared (venv created; assets fetched and verified by `scripts/fetch_assets.py`; disk freed). **M-01 PASSED** (`.sdd/changes/CHG-20261122-m01-microduck-cpu/evidence.md`): evaluate on `scene_backlash.xml` with the BAM actuator model; Microduck gets back up after falls.
- 2026-11-22: **M-03 first slice working** (`host/irsp/`, `uv run irsp …`, 24 tests): scripted perturbations, seeded parallel batches, knock-down/get-up detector, run directories, bitwise replay, reports with Wilson intervals, margin scan. Evidence: `.sdd/changes/CHG-20261122-m03-eval-kernel/evidence.md`.
- 2026-11-22: **Web lab working** (`uv run irsp serve`, `client/`): OpenAI author, Deepgram voice, seeded runs with replay check, 3D replay, MP4 export; 33 tests. Evidence: `.sdd/changes/CHG-20261122-m22-web-lab/evidence.md`. Demo material: `runs/demo/`.
- 2026-11-22: **Nemesis parity reached on Linux, Microduck only** (`NEMESIS_PARITY.md` §3b): live sandbox (M-23), locked suites + registry + paired comparison + failure library (M-11), terrain/routes/places (M-15), probing/autopilot/challenge/audit (M-12), CPU training spike (M-17) and retrain + 4-part gate + human promotion (M-18), bundles/share page (M-24). Second robot DEFERRED (owner), moderation DEFERRED (local tool). Evidence: `.sdd/changes/CHG-20261122-m1*/`, `-m2*/`. Training env: `uv run python scripts/setup_training.py` (optional, ~2.4 GB).
- Open findings: velstand stalls at ≥ 2 mm edges (policy or our terrain contact — UNVERIFIED); CPU retraining (122,880 steps, ~0.1 % of upstream) did not fix the 5 N push and was significantly worse on the regression suite; the gate rejected it (M-18 evidence); place readings tested on a synthetic render only.
- 2026-11-27: **Quest track started without a headset** (DEC-022: headset unavailable for now; owner cannot enable developer mode). Built: LAN mode (`irsp serve --lan`, HTTPS + pairing; no developer mode needed), frame adapter (`client/src/frames.ts`), WebXR client (`client/src/xr.ts`), contact mapping `bench-push@1.0.0` with proxies + push targets + guard rails (`host/irsp/interaction/`), push capture → `force_profile` scenarios, IWER emulator (`?xr=emulate`). 67 Python + 5 client tests. All headset input so far is MOCK (emulator). Evidence: `.sdd/changes/CHG-20261127-m02-m05-headset-emulated/evidence.md`.
- 2026-11-28: **First real Quest 3 session** (USB, developer mode now on; `scripts/quest_usb.py info|connect|watch|devtools`).
  - **On the device:** 77k samples, 0 rejected; USB input→ack about 18 ms median; 72 Hz; the session replays bit for bit (TESTED_ON_QUEST).
  - **Mapping `bench-push@1.1.0`:** speed limit only near the robot, plus `near_miss`; 1.0.0 archived in `host/irsp/interaction/mappings/`.
  - **M-07 machinery:** `irsp protocol run` (fixed conditions in `evaluation/protocol.py` and TEST_STRATEGY §5), guided trials (VR pads 10 HAND / 10 CTRL), Protocol view, replay in the headset, About panel, `docs/demo/OPERATOR_GUIDE.md`, `scripts/recompute_protocol.py`.
  - **Scripted dry run:** passes. 76 Python tests.
  - Evidence: `.sdd/changes/CHG-20261128-m07-quest-session/evidence.md`.
- 2026-11-28 detail (kept for the record):
  - **2026-11-28, M-09 objects on the live bench (TESTED_ON_LINUX):** mapping `bench-push@1.2.0` (grasp) and limits `bench-objects@1.0.0`; object slots only for mappings with `grasp`; pads BALL / CLEAR; desktop Objects step. Evidence: `.sdd/changes/CHG-20261128-m09-objects/evidence.md`. MjSpec quirk: set `ipos` explicitly on new bodies.
  - **2026-11-28, M-14 MR first slice (emulator only):** Enter MR button, safety acknowledgements, gaze hit-test placement (`frames.placeAt`), anchor journalled. Evidence: `.sdd/changes/CHG-20261128-m14-mr/evidence.md`.
  - **2026-11-28, first device protocol run** (report `01a22015…`, proof level P4):
    - A, B and G pass; D 10/10; **E 6/10 FAIL**, because hand pushes were made during the controller block.
    - Fixed: seq reset, held-object spin (bench-objects@1.1.0), recovery measure, BALL pad.
    - Then DEC-023 (controller block optional) → protocol 1.1.0 report `01a22022…` reaches **P5**. Open: honesty review, rehearsal, owner sign-off.
  - **M-13 capture:** built for a proof of concept (DEC-024; `host/irsp/interaction/capture.py`; desktop Recording step, VR REC pad; `runs/captures/`). Evidence: `.sdd/changes/CHG-20261128-m13-capture/evidence.md`.
- 2026-12-01: **All hardware-free milestones built (DEC-025), TESTED_ON_LINUX only** (123 Python tests, 6 client tests; headset checks NOT RUN; instrument MOCK; forces ESTIMATED):
  - **M-21:** Unitree G1 and Go2 with pre-trained CPU policies (`fetch_assets.py --robots`, `convert_g1_policy.py`), robot picker, floor staging, observer view `?observe=1`. Evidence: `.sdd/changes/CHG-20261201-m21-robots/evidence.md`. G1/Go2 bounds are placeholders.
  - **M-19/M-20:** control panels (dry run, host-written prompt, arm, stop, audit), VR board, pinch bindings (other gestures refused), one simulated instrument; no real device driver. Evidence: `.sdd/changes/CHG-20261201-m19-m20-connectors/evidence.md`.
  - **M-08/M-09/M-14/M-16 + XRI-009:** live edits by text or voice (TALK/ACCEPT), scripted objects, two-hand confirm, persistent anchors, real-object twin, two-palm STOP. Evidence: `.sdd/changes/CHG-20261201-m08-m09-m14-m16-xr/evidence.md`.
  - Fixed the same day: object edits made a resting object vanish (respawn now lifted clear); `scripts/fetch_assets.py` now fetches the Microduck model too; run manifests record GPU presence; `.env` read as `utf-8-sig`.
  - Open findings: replay `within_tolerance` across platforms is weaker than REQ-EVL-005 (M-10); no palm proxy (XRI-002, held back until after the device session: it would change the contact model under test); `irsp assets manifest` rewrites timestamps; G1 conversion needs the optional training environment.
- 2026-12-05: **Talk → move → test → retrain from the bench, TESTED_ON_LINUX only** (134 Python tests; headset NOT RUN). Evidence: `.sdd/changes/CHG-20261205-talk-motion-loop/evidence.md`. Session plan: `tests/device/SESSION_2026-12-05_PLAN.md`.
  - **Motion plans:** spoken or typed ("a circle of 1 m diameter", turn, square, figure eight, forward), in `host/irsp/motion.py`. They work on the live bench (journalled as commands; the walked path is measured) and in authored scenarios (`command_change`).
  - **"test this":** 16 seeds on 3 low-priority workers while the bench runs. This relaxes "no batch jobs in the headset" for this test only; the live bench's late steps are reported.
  - **"retrain on this":** Microduck only, queued until the headset leaves VR.
  - **Sticks:** `bench-objects@1.2.0`, STICK pad.
  - **Headset view:** the panel is short by default (INFO pad = debug mode), a microphone icon shows while TALK listens, and the Meta-button recenter moves the bench.
  - **Demo path (round 3):** one sentence sets the floor and the walk; REC saves pushes (`pushes.json`, `bench.json`); "use these recordings to retrain" queues retraining on the strongest recorded knock-down push; desktop "Retrain on this recording" (refused while a headset is in VR). "Slippery" = friction 0.3 (owner, 2026-12-05; "very slippery" 0.2, "icy" 0.05, both warn: the robot cannot steer or falls). 139 Python tests.
- 2026-12-10: **git repository prepared for open source** (Apache-2.0, owner). Kept out of the repo: `video/`, `runs/`, `assets/upstream/`, `inspiration/*/`, `docs/references/nemesis-study/`, `USER_PROVIDED_DEMO_TRANSCRIPTS.md`, `.env`, `.local/`. New: `scripts/setup.py` (one-command setup), `docs/setup/QUEST_SETUP.md`, `LICENSE`, `NOTICE`; `fetch_assets.py` fixed for a fresh clone (no `assets/upstream/` yet). Setup and 139 tests checked on a fresh export with the existing assets (disk too full to download them again).
- Next (what is left for the owner):
  - **Device testing:** the new section 6 of `tests/device/QUEST_SESSION_SHEET.md` (everything NOT RUN), then the M-07 protocol sign-off (honesty review, rehearsal; `irsp protocol run --session <id>`).
  - **M-10:** run on a Windows machine following `docs/setup/WINDOWS_SETUP.md` (a draft, nothing `TESTED_ON_WINDOWS`).
  - **M-20 real device:** needs the owner's explicit approval before any driver is installed; physical robot actuation stays parked.
  - **Review the virtual-instrument driver** (`virtual-instrument@1.0.0`, "owner review pending").
  - Live bench uses the sparse Jacobian (identity with proxies); keep it.
  - Don't run batch jobs while someone is in the headset: the host falls behind.
