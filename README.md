# Immersive Robotics Simulation Platform (working name)

**Step inside a robot simulation.** Put on a Meta Quest 3 and a simulated robot stands in your room, running live in
MuJoCo under its real walking policy. Push it, hand it objects, change the floor and the terrain by voice or text, turn
what happened into a repeatable test, and retrain it on its failures behind a regression gate. Every session can also
record how a person moved around the robot (head, hands, every touch and grab), as data for future robot learning.

- **Robots:** Pollen Robotics' Microduck (default), the Unitree G1 humanoid and the Unitree Go2 robot dog.
- **Runs on an ordinary PC, no GPU** (developed on Linux; Windows planned). The headset only opens a web page (WebXR in
  Quest Browser), so nothing needs to be installed on it.
- **No simulation code to write:** sentences become typed, bounded scenarios that are checked before they run. The
  language model never writes code that gets executed, and values out of bounds are rejected, not clamped.

## Quick start

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org) 20+ and git.

```
git clone https://github.com/Abdelmouhaimen/immersive-robotics-xr.git && cd immersive-robotics-xr
uv run python scripts/setup.py          # robot assets (pinned, checksummed), web client build, offline tests
uv run irsp serve                       # open http://127.0.0.1:8765
```

`uv run python scripts/setup.py --robots` also fetches the G1 and Go2. The G1 policy then needs a one-off
conversion: `uv run python scripts/setup_training.py` (optional training environment, about 2.4 GB) and
`uv run python scripts/convert_g1_policy.py`.

**Headset:** see **[docs/setup/QUEST_SETUP.md](docs/setup/QUEST_SETUP.md)**. In short: `uv run irsp serve --lan` and
type the printed address in Quest Browser (Wi-Fi, no developer mode), or `uv run python scripts/quest_usb.py connect`
over USB (developer mode). No headset? `http://127.0.0.1:8765/?ws=live&xr=emulate` runs Meta's IWER emulator.

**Keys (optional).** Create a `.env` file in the repository root (it is git-ignored) with your own keys:

```
OPENAI_API_KEY=...
DEEPGRAM_API_KEY=...
```

Without them, an offline phrase author handles text; voice, photos, automated probing, the challenge and the audit
are unavailable.

## What you can do

| Mode | What happens |
|---|---|
| Headset (VR / MR) | The robot on a virtual bench or on your real table (passthrough), at true scale. Fingertips and controller tips push it through a bounded contact model; the force shown is an **estimate** (the headset tracks where your hand is, not how hard it presses). STOP, RECENTER, TALK, REC pads; replay any recorded run in the headset |
| Talk to the scene | "Walk a circle on a slippery ground", "a ball in my right hand", "a 200 g box in front of the robot": proposals are checked against fixed limits and applied only when you accept |
| Objects | Balls, boxes and sticks: hold with a pinch or the grip, throw, see the estimated impact forces |
| Test | Describe a disturbance by text, voice or a photo of a place → every number shown with units for review → many seeds in parallel → every run re-executed and compared bit for bit → knock-down rate with a confidence interval, 3D replay, clip, share page |
| Live bench (desktop) | The same live simulation in the browser: drag the robot, quick pushes, two policies side by side |
| Recording | Head position and direction, 25 joints per hand, controllers and simulation events, with gap masks and a validated manifest. No video or audio. Kept on your computer until you delete it |
| Probing and challenge | A model proposes what to probe and the bench tests it; a CMA-ES search finds the smallest disturbance that knocks the robot down; you vs the model, with its attack sealed (SHA-256) before you play |
| Audit | Describe a deployment place → hazards tested, knocked down, passed, not testable, with a fixed simulation-only caveat |
| Suites and policies | Locked nominal / regression / held-out suites, paired comparison (exact McNemar), failure library, policy registry with lineage |
| Retrain (Microduck) | A genuine PPO warm-start fine-tune with the robot authors' training stack, then a 4-part gate: fixes the failure, still walks, no regressions, held-out not worse. A person promotes the new policy |
| Control panels | Panels proposed from text, dry run, permission prompt written by the host, then armed; one simulated instrument (no real device drivers) |

## Status, honestly

- **Tested on Linux** (no GPU): the host, the web lab and every mode above; 139 Python tests, 6 client tests.
- **Tested on a real Quest 3** over USB: link latency (median about 18 ms), 72 Hz, hand pushes, bit-for-bit replay of a
  headset session, mixed reality on a real table, voice edits, objects, G1 and Go2, motion recording. Details and
  dates: [docs/setup/QUEST_SETUP.md](docs/setup/QUEST_SETUP.md#what-we-ran-on-a-real-quest-3).
- **Not yet:** the Wi-Fi route's latency, Windows ([draft guide](docs/setup/WINDOWS_SETUP.md)), real devices.
- **Training:** retraining at real scale needs a GPU. The CPU fine-tune that exists runs at about 0.1 % of the
  upstream training scale; the one real attempt made the robot worse on the regression suite, and the gate
  refused it.
- **Forces from hands are estimates**, from a versioned contact mapping, never measurements.
- **The recordings are raw human motion,** not robot actions. Turning them into robot training data (retargeting) is
  not built.

Labels used throughout the docs (`TESTED_ON_LINUX`, `TESTED_ON_QUEST`, `MOCK`, `ESTIMATED`, …) are defined in
[docs/validation/EVIDENCE_RULES.md](docs/validation/EVIDENCE_RULES.md). Evidence for each milestone is in
[`.sdd/changes/`](.sdd/changes/).

## Checks

```
uv run pytest -q                           # offline: no keys, no network
cd client && npm test                      # frame adapter
python3 scripts/validate_foundation.py     # documents: structure, IDs, traceability
python3 scripts/validate_contracts.py      # JSON Schemas and examples (needs jsonschema >= 4.18)
```

Command-line evaluation without the web page: `uv run irsp eval run scenarios/examples/side-push.json --seeds 16
--replay-check`, `uv run irsp eval margin …`, `uv run irsp clip <run_id>`, `uv run irsp protocol run`.

## How it is built

| Part | Where |
|---|---|
| Host: simulation, scenarios, evaluation, server (Python 3.12, MuJoCo 3.10, ONNX Runtime, FastAPI) | [`host/irsp/`](host/irsp/) |
| Web client: desktop lab and WebXR headset view (TypeScript, three.js, Vite) | [`client/`](client/) |
| Scenarios and locked suites | [`scenarios/`](scenarios/), [`suites/`](suites/) |
| Specifications and JSON Schema contracts | [`specs/`](specs/) |
| Architecture and decisions | [`docs/architecture/`](docs/architecture/) (12 ADRs), [`.sdd/context/DECISIONS.md`](.sdd/context/DECISIONS.md) |
| Roadmap | [`PLAN.md`](PLAN.md), [`docs/planning/MILESTONES.md`](docs/planning/MILESTONES.md) |
| Adding a robot | [`docs/architecture/ROBOT_PLUGIN_GUIDE.md`](docs/architecture/ROBOT_PLUGIN_GUIDE.md) |

The project was built spec-first with Claude Code; [`CLAUDE.md`](CLAUDE.md) and [`.claude/skills/`](.claude/skills/)
are the instructions it worked from.

## Third-party material and licences

This repository's code and documents: **Apache-2.0** ([LICENSE](LICENSE), [NOTICE](NOTICE)).

Nothing third-party is committed. Robot models, policies and the training stack are downloaded at pinned revisions,
SHA-256 checked, into `assets/upstream/` (git-ignored):

| Robot | Source | Licence |
|---|---|---|
| Microduck | [pollen-robotics/microduck_rl](https://github.com/pollen-robotics/microduck_rl) @ 0daab16 | Apache-2.0; **STL meshes CC BY-NC-SA 4.0** |
| Unitree G1 | [unitreerobotics/unitree_rl_gym](https://github.com/unitreerobotics/unitree_rl_gym) @ 276801e | BSD-3-Clause |
| Unitree Go2 | [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie) (model), Helpforce-AI/policy-crosscheck @ d871bd3 (policies) | BSD-3-Clause / Apache-2.0 |

The Microduck meshes are © Pollen Robotics under CC BY-NC-SA 4.0: screenshots, videos or bundles that show them must
credit Pollen Robotics and may not be used commercially.

## Inspiration

Two hackathon projects inspired this one: [Nemesis](https://github.com/divagr18/nemesis) (stress-testing and
retraining robot policies from language) and [ControlAnything](https://github.com/Apolotary/controlanything) (XR
control of real devices). They are sources of ideas only: no code, prompts, text, names or designs were taken from
them. Nemesis has no licence, so its source is never redistributed here.

Independent project; not affiliated with Meta, Pollen Robotics, Hugging Face, Unitree or the authors above.
