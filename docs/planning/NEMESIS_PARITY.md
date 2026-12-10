# Nemesis parity plan — reproduce the feature set first, our way

**Status:** PROPOSED (2026-11-22). Owner direction DEC-019: reach full Nemesis feature parity first, by understanding its methods and reproducing them in our own code, with our own UI, our robot and our goals; immersive (Quest) work follows. Providers approved: OpenAI (LLM, vision) and Deepgram (speech in and out), DEC-020.
**Nothing here is implemented.** Facts about Nemesis come from the functional study in `docs/references/nemesis-study/` (kept locally, not in the public repository), written from its source at commit `aa4ad13`. Nemesis has **no licence**: we reproduce behaviour, never code, prompts, UI text or visual design (DEC-021, ADR-0012).

## 1. What "parity" means here

| Kept identical in spirit (the method) | Deliberately different (ours) |
|---|---|
| Natural language → typed perturbation program → physics runs over seeds → fall rate and replay | Robot: **Microduck** (0.74 kg biped) instead of Unitree Go1/G1; all bounds rescaled to its mass and size |
| Program language with ~16 operation families, fixed values or search ranges, program-level limits | Out-of-range values are **rejected with the limit and reason**, never silently clamped (Nemesis clamps: `dsl.py:463,469`) |
| Physics decides falls; numbers in explanations come from measured trajectories | Every number labelled as specified, measured-in-simulation or **estimated** (EVIDENCE_RULES) |
| Retrain on a found failure plus nearby variants, gate on target / nominal / regression, version and deploy | Training reuses the robot authors' own Apache-2.0 training stack and public checkpoint; same three-part gate, but with paired-seed intervals instead of plain means; human confirms |
| Photo of a place → vision reading → scenario | Vision estimates carry **ranges**, not point values; user confirms before running |
| Human-vs-AI duel with sealed (committed) AI attack, rounds, hard mode | Same fairness mechanism, our scoring rule published up front, and later the human can attack **by hand in VR** |
| Deployment description → hazards → readiness report | "Context audit": tested / failed / passed / **not testable** lists and a mandatory simulation-only caveat — no readiness verdict |
| Autopilot that proposes, tests and refines attacks within a budget | Same, with explicit budgets, stop control, and every found failure re-verified by replay |
| Live sandbox: push the robot and compare original vs trained | Physics stays on our host and is **streamed** to the browser (the same pipe the Quest uses later), not run in the browser |
| Cost ledger with budget caps | Same idea, for the owner's OpenAI and Deepgram spend |
| — | **Text-to-speech** of results (Deepgram) — Nemesis has none |
| Own look: a new name, palette, layout, iconography and copy; names in DIFFERENTIATION §2 are not reused | |

## 2. Feature-by-feature map

Effort is a rough hypothesis in focused days. "CPU" says whether this laptop can do it.

| # | Nemesis feature (how it works there) | Our reproduction | CPU | Depends on | Milestone (new order) |
|---|---|---|---|---|---|
| 1 | **Attack from text** — one LLM call turns a sentence into a program over ~16 ops; 4 seeds each on original and live policy, 1 recorded seed, 8-seed reference check; side-by-side replay; "survivable" flag (study 03 §3.1) | **Stress test**: OpenAI structured output (strict JSON schema) → `ScenarioSpec` → compiler (reject, not clamp) → seeded CPU rollouts on worker processes → replay + measured conditions + fall rates | Yes | robot works, op set, rollouts | M-03, M-06, M-22 |
| 2 | **Attack by voice** — upload ≤ 4 MiB audio → speech recognition → same pipeline (study 03 §3.2) | Browser mic → Deepgram speech-to-text → transcript shown → same pipeline; results read back with Deepgram TTS | Yes | #1 | M-22 |
| 3 | **Op language** — friction, ice patch, payload, slope (as gravity tilt), motor strength, joint friction, latency, push (`xfrc_applied` on trunk, start-heading frame), sensor noise, encoder offset, IMU bias, velocity bias, command; terrain: stairs, curb, course; 1–6 ops, ≤ 2 pushes, ≤ 1 terrain, ≤ 10 free parameters; fixed value or `[lo, hi]` (study 01 §2–4) | Extend our perturbation schema to the same families, Microduck-scaled. Joint friction maps onto the actuator model's friction scale (the way the robot was trained). "Velocity bias" has no Microduck equivalent (its policy does not observe base linear velocity) → mapped to command bias or dropped with a stated reason | Yes | robot works | M-03 (core ops), M-15 (terrain) |
| 4 | **Fall and score** — fall = non-foot contact with floor, tilt > 45°, root below robot-specific height, or NaN; robustness score in [−1, 1] from margin and tracking; 8 seeds × 6 s default (study 01 §7) | Our detector (REQ-EVL-001) with Microduck thresholds (upstream's own: tilt > 40° or height < 0.08 m), plus an equivalent robustness score defined in our spec | Yes | M-01 | M-03 |
| 5 | **Margin search** — 11-point linear scan × 16 seeds from nominal to failing value; first point with fall rate ≥ 0.5 ("falls begin at X N") (study 01 §7) | Same output ("falls begin at ≈ X N, 95 % interval"), using bisection with interval estimates; reported per scenario | Yes | #4 | M-03 |
| 6 | **Replay** — qpos per control step, every 2nd step (25 Hz), base64 float32 body poses, fall time, overlays (pushes, ice, payload, terrain); browser interpolates; separate per-robot scene file of geoms and meshes (study 01 §6, study 04 §4) | Same principle in our own format and viewer: host exports body poses + overlay events; Three.js viewer with our design; Microduck meshes served from the fetched upstream assets with attribution | Yes | M-03 | M-22 |
| 7 | **Retrain ("patch")** — Brax PPO warm-started from the parent (actor, critic, normaliser), lr 1e-4, up to 8M steps, checkpoint every 1M; training data = the attack + 48 jittered variants (Gaussian, std 0.08 of slot span, only on slots the attack changes) + a replay bank of earlier fixes (512 rows, half fresh / half replay); episode mix 50 % nominal, 40 % bank, 10 % uniform over a quarter-width envelope; early stop after ≥ 2M steps when the attack falls ≤ 2/16 and nominal has 0 falls; 1,024 envs locally, 8,192 on cloud GPUs (study 02 §3) | Warm-start from the **public full training checkpoint** of the walking policy (`pollen-robotics/microduck-training`, actor + critic + normalisers + optimiser) using the robot authors' Apache-2.0 training stack in CPU mode, with the failure added to the training perturbations. Genuine but small on CPU; speed **must be measured** before promising it | **Unknown** — spike | M-11 suites | M-17 (spike), M-18 |
| 8 | **Gate and deploy** — all three required, 16 paired seeds, plain means: (a) attack fall rate below old and ≤ max(0.5, old − 0.25); (b) nominal 0 falls and ≥ 90 % of old progress; (c) gauntlet mean fall rate ≤ old + 0.03. Gauntlet = 52 scenarios (8 programs × 4 severities + 20 realistic), locked by SHA-256. Rejected candidates kept aside, never served; versions form a parent chain; no rollback function (study 02 §4–5) | Locked suites with roles; paired-seed comparison with permitted-claim levels (REQ-EVL-011); human confirms promotion; live-policy pointer and lineage (REQ-EVL-012) | Yes (evaluation) | #7 for real candidates | M-11, M-18 |
| 9 | **Places** — photo/video → vision model reading (place, surface, friction, slope, slippery patches, hazards) + segmentation counts of steps/ramps/puddles → deterministic attack text → translate → simulate (study 03 §3.3) | OpenAI vision with strict schema returning **ranges** and a rationale; step/ramp counts from the vision model (segmentation model optional later, CPU cost to measure); user reviews and edits the proposed scenario; label ESTIMATED | Yes (API) | #1, terrain ops | M-15 |
| 10 | **Routes** — one `course` op chaining stairs, curb, ramp, ice, wet segments (study 01 §4) | Course operator with Microduck-scaled geometry (a 25 cm robot: risers of ~1–3 cm, not 15 cm) | Yes | terrain ops | M-15 |
| 11 | **Human vs AI duel** — AI attack sealed by SHA-256 commitment before the human submits; 1–5 rounds; 8 seeds each on live policy; score 0 if the reference policy also falls ≥ 90 % ("brute force"), else 100 × fall rate × subtlety; hard mode practises 6 candidates and seals the best; commentary (study 03 §3.5) | **Matched challenge**: same commit-reveal fairness, our own published scoring rule (smallest valid disturbance that breaks the robot, with a realism check against a reference), rounds and difficulty; later the human may attack by hand in VR | Yes | #1, #5 | M-12 |
| 12 | **Deployment brief and readiness report** — describe a place → 10 situations → simulate → harden → worst 3 → retrain → regrade; report = gauntlet + top-6 findings + summary (study 03 §3.6) | **Context audit**: description → proposed hazard scenarios (validated) → suite run → evidence report with tested / failed / passed / not-testable hazards and caveats; optional retrain step only when M-18 exists | Yes | #1, M-11 | M-12 |
| 13 | **Autopilot** — LLM tool loop (5 hypothesis tests, 12 turns, may retrain on ≤ 3 failures through the same gate); CMA-ES over ≤ 10 free parameters in logit space, population 24 × 12 generations (8 in autopilot) × 8 seeds; objective: if fall rate ≥ 0.75 then −2 + plausibility cost (RMS normalised deviation) else mean robustness margin; shrink = greedy per-slot bisection, 4 iterations at 8 seeds, keep smaller while fall rate ≥ 0.8; archive at 32-seed fall rate ≥ 0.5 (study 02 §6–7) | **Automated probing**: CMA-ES over declared ranges + shrinking, run budget and stop control; optional OpenAI tool-calling planner restricted to propose/run/read tools; findings re-verified and stored in the failure library | Yes (2,304 rollouts ≈ seconds to minutes on 12 cores — to be measured) | #3–#5, M-11 | M-12 |
| 14 | **Playground** — MuJoCo WASM + hand-written MLP in the browser; drag pushes up to 150 N; quick-shove buttons; original vs trained side by side; parity check against Python (study 04 §5) | **Live sandbox**: host-streamed simulation over WebSocket; pointer drag applies a bounded force (scaled to Microduck); quick-push buttons; two robots side by side (baseline vs candidate); same code path later serves the Quest | Yes | M-03 | M-23 |
| 15 | **Explanations / commentary** — LLM text grounded in gait numbers computed from trajectories (study 03 §4) | Same rule, stricter: narrative may cite only numbers in the report, and is marked as model-written | Yes (API) | #1 | M-22 |
| 16 | **Cost ledger** — per-call tokens and cost, normal / clamped / stopped modes at $100 / $125 (study 03 §6) | Ledger of OpenAI and Deepgram usage per call with owner-set soft and hard caps; UI shows spend | Yes | #1 | M-22 |
| 17 | **Jobs and live progress** — single process, in-memory jobs, SSE stage events with resume, admission caps (study 03 §1–2) | Same pattern (job runner + progress stream), plus our run directories so results survive restarts (ADR-0008) | Yes | — | M-22 |
| 18 | **Sharing** — share card, GIF, video clip, deep links (study 03 §3.9) | Run bundles (REQ-EVL-014) and a static share page; clip rendering with MuJoCo's offscreen renderer if the host GPU driver allows | Probably | M-22 | M-24 |
| 19 | **Moderation** — fails closed, filters public views (study 03 §6) | Not needed for a local single-user tool; add before any public hosting | — | — | later |
| 20 | **Two robot families** (quadruped, humanoid) with their own trained policies | **DEFERRED by owner (2026-11-22).** Microduck first. Further robots through the adapter contract (REQ-RBT-015); a new robot needs a trained policy, i.e. GPU training or a published policy | No (training) | M-18 or published policies | M-21 |

## 3. New build order (replaces the sequence in MILESTONES.md §1 for now)

Milestone IDs are kept so every requirement stays traceable; the **order** changes, and three desktop milestones are added.

| Order | Milestone | Outcome | Main change from the original plan |
|---|---|---|---|
| 1 | **M-01** Robot feasibility | Microduck walks under its real policy with the real actuator model in CPU MuJoCo here; licences recorded | Unchanged |
| 2 | **M-03** Evaluation kernel + Nemesis core ops | Seeded batch rollouts on worker processes, Microduck-scaled op set (#3 without terrain), fall detector, robustness score, margin search, journal, replay export | Op set widened to Nemesis families; margin search and score added |
| 3 | **M-06** Scenario language with OpenAI author | Typed scenarios, compiler (reject not clamp), **OpenAI structured-output author** as default with template author as offline fallback, review screen | M-08's model authoring moves here (DEC-020) |
| 4 | **M-22 (new)** Web lab | Desktop web app: stress test by text or voice (Deepgram), replay viewer, seeds view, live progress, measured conditions, spoken results (Deepgram TTS), cost ledger, original vs live comparison | New — the first full user-facing parity slice |
| 5 | **M-23 (new)** Live sandbox | Host-streamed interactive simulation in the browser, pointer pushes (bounded), quick pushes, two policies side by side | Desktop half of M-04/M-05; the WebSocket path the Quest will reuse |
| 6 | **M-11** Suites, registry, comparison, failure library | Microduck "gauntlet" equivalent (locked suites), policy registry, paired comparison, failure library, bundles | Earlier |
| 7 | **M-15** Terrain, places, routes | Terrain and course ops scaled to Microduck; photo → OpenAI vision reading with ranges → reviewed scenario | Earlier; segmentation optional |
| 8 | **M-12** Automated probing, matched challenge, context audit | CMA-ES + shrink + margin search, commit-reveal challenge with rounds and hard mode, context audit + evidence report | Earlier |
| 9 | **M-17** Training feasibility on CPU | Warm-start fine-tune from the public checkpoint with the upstream stack in CPU mode; measured throughput; go / no-go | Earlier; CPU path first because a public full checkpoint exists |
| 10 | **M-18** Retrain loop with gate and versioned deploy | Failure-targeted fine-tune, frozen-suite gate, human promotion, live pointer, changelog | Earlier, if M-17 is a go |
| 11 | **M-24 (new)** Share and export | Bundles, share page, clips | New |
| — | **Parity reached** | Every row of §2 exists except where marked otherwise below | |
| 12+ | **Immersive track**: M-02, M-04, M-05, M-07, M-09, M-13, M-14, M-16, M-08 (remaining voice-in-headset parts), M-10, M-19–M-21 | As in MILESTONES.md | After parity |
| 12a | **Started 2026-11-27 without a headset (DEC-022):** LAN HTTPS mode with pairing (no developer mode), WebXR client, contact mapping `bench-push@1.0.0` (proxies, push targets, guard rails), push capture → `force_profile`, IWER emulator. On-device criteria `NOT RUN` | `.sdd/changes/CHG-20261127-m02-m05-headset-emulated/evidence.md` | Device session next (`tests/device/QUEST_SESSION_SHEET.md`) |

Rows of §2 that may **not** reach parity on this machine, stated now: #7/#8 retraining (depends on M-17 measurements; fallback is a training job exported to run on a GPU machine), #20 second robot (needs training), #9 segmentation masks (vision-model counts instead, until a CPU segmentation model is shown to be practical).

## 4. Microduck envelope (placeholders, to be set in M-03 from measurements)

Nemesis scales bounds per robot (Go1 ≈ 12 kg: push ±150 N per axis; payload 0–5 kg; risers ≤ 0.15 m). Scaled to Microduck (0.737 kg, ~25 cm tall, legs ~10 cm) by the same ratios, as **starting points only**:

| Family | Go1 (Nemesis) | Microduck starting point | How it will be fixed |
|---|---|---|---|
| Push force | ±150 N per axis, ≤ 0.5 s | ±10 N per axis, ≤ 0.5 s. **M-03 measured** (0.2 s lateral, start-heading frame, walking, 16 seeds): 0 % at 3 N, 25 % at 4 N, 62 % at 5 N, ≥ 94 % at ≥ 6 N; it gets back up almost always | Force sweep in M-03 with confirm-time detector |
| Payload | 0–5 kg | 0–0.3 kg | Nominal suite still meaningful at the top of the range |
| Foot / ground friction | 0.05–1.5 | 0.05–1.5 (dimensionless, unchanged) | Upstream trains 0.7–1.3 |
| Slope (gravity tilt) | ±0.3 rad | ±0.3 rad | Sweep |
| Motor strength | 0.3–1.0 | 0.3–1.0 (scales actuator-model torque limit) | Sweep |
| Joint friction | ×1–4 | ×1–4 of the actuator model's friction budget | Upstream randomises this term |
| Latency | 0–2 control steps (20 ms each) | 0–2 control steps (20 ms each; Microduck also runs at 50 Hz) | Unchanged |
| Sensor noise / IMU bias / encoder offset | std ≤ 0.3; ±0.08 rad; ±0.05 rad | Same units, per Microduck observation channel | Sweep |
| Stairs / curb riser | ≤ 0.15 m | ≤ 0.03 m (proposed) | Terrain checks in M-15 |

## 3b. Parity status (updated 2026-11-22)

Status words: **IMPLEMENTED** = built and exercised on this machine (TESTED_ON_LINUX); evidence in `.sdd/changes/`. Nothing here is tested on Windows or a headset.

| # | Feature | Status | Where |
|---|---|---|---|
| 1 | Stress test from text | **IMPLEMENTED** — OpenAI structured author → compiler (reject, not clamp) → seeded runs → replay-checked report | Test mode |
| 2 | Stress test by voice | **IMPLEMENTED** — Deepgram speech-to-text in, spoken summary out | Test mode |
| 3 | Op language | **IMPLEMENTED** — push, friction, ice patch, payload, slope, gravity, command, motor strength, joint friction, latency, sensor noise/bias, IMU bias, encoder offset, terrain. *Velocity bias* excluded: Microduck's policy does not observe base velocity | compiler + runtime |
| 4 | Fall and score | **IMPLEMENTED** — knocked down / got up / upright at end, robustness score in [−1, 1], forward progress, route completed | reports |
| 5 | Margin search | **IMPLEMENTED** — UI "Find threshold" + CLI | Test mode |
| 6 | Replay viewer | **IMPLEMENTED** — host-recorded poses, A/B side by side, push arrows, status, timeline | stage |
| 7 | Retrain | **IMPLEMENTED (small scale)** — genuine PPO warm-start fine-tune with the robot authors' stack on CPU (≈ 42–57 env-steps/s): failure → training randomisation (push mapping follows upstream's own recipe), TrainingJob record, ONNX export, registration as `trained_here`. One-command setup: `scripts/setup_training.py`. **Measured: 122,880 steps (≈ 0.1 % of upstream) did not fix the target and was significantly worse on the regression suite; the gate rejected it** (M-18 evidence). Useful retraining needs GPU scale | "Retrain on this failure" |
| 8 | Gate and deploy | **IMPLEMENTED** — 4-part gate (fixes target / still walks / no regressions / held-out not worse), paired seeds, frozen suites, every gate run re-executed bit for bit (precondition); promotion only by a human click; live pointer + changelog. Exercised on 2 real candidates, both correctly rejected | Policies |
| 9 | Places (photo) | **IMPLEMENTED** — OpenAI vision with ranges; friction range drives per-seed randomisation; oversize geometry listed as not testable. Tested with a synthetic render only | Place photo |
| 10 | Routes | **IMPLEMENTED** — stairs/curb/ramp/flat/ice/wet courses, Microduck-scaled; route completion measured | text author + compiler |
| 11 | Human vs AI | **IMPLEMENTED** — SHA-256 sealed AI attack, browser-side seal check, rounds, hard mode (4 candidates practised against the challenge's policy), published score | Challenge |
| 12 | Deployment audit | **IMPLEMENTED** — hazards tested / knocked down / passed / not testable, grounded summary, mandatory caveat, no readiness verdict; always tests the **live** policy | Audit |
| 13 | Autopilot | **IMPLEMENTED** — 2 rounds of model hypotheses, each probed (CMA-ES + shrink + random baseline at the same budget). Search ranges are re-oriented by our own size measure (a model gave friction backwards once). A finding counts only if it knocks the robot down in ≥ 50 % of 16 **new** seeds; otherwise it is shown as "not confirmed". The model's summary is withheld if it cites numbers not in the data | Probing (single-knob search under Advanced) |
| 14 | Playground | **IMPLEMENTED** — live host-streamed sandbox, pointer drag (capped 15 N, 3 N·s/drag), quick pushes, A/B robots, bit-exact session re-execution; WebXR headset mode on the same socket (emulator-tested) | Live bench |
| 15 | Grounded explanations | **IMPLEMENTED** — spoken/written summaries from numbers; model summaries rejected if they cite numbers not in the data | autopilot, audit |
| 16 | Cost ledger | **IMPLEMENTED** — per-call usage, daily caps (env), header chip | header |
| 17 | Jobs and progress | **IMPLEMENTED** | — |
| 18 | Sharing | **IMPLEMENTED** — MP4 clips, self-contained share page, run bundles with digest-verified import and re-execution | results panel, CLI |
| 19 | Moderation | **DEFERRED** — not applicable to a local single-user tool; required before any public hosting |
| 20 | Second robot family | **DEFERRED** (owner instruction 2026-11-22: Microduck only for now) |

## 4b. M-01 findings that shape parity (2026-11-22)

- Evaluation model = `scene_backlash.xml` (the policies' training variant); the plain scene does not walk at 0.2 m/s.
- **Microduck gets back up** after being knocked down (28/29 trials, median 0.5–1.1 s). Nemesis treats a fall as terminal. Our stress tests therefore report **knocked down** (with duration) and **upright at end** separately, and the margin search and scoring must say which one they use.
- Throughput: ≈ 22 six-second rollouts per second on 12 workers → a Nemesis-size suite (52 × 16) in ≈ 40 s; a CMA-ES search (2,304 rollouts) in ≈ 2 min.
- Our setup reproduces upstream's published yaw-tracking figures for both velstand exports.
- **Terrain (M-15, measured 2026-11-22, TESTED_ON_LINUX, velstand, 0.2 m/s, 8 seeds × 16 s):** route completed on flat 8/8 (median progress 1.26 m) and over a 1 mm curb 8/8; **0/8 over a 2, 5 or 10 mm curb** (it stalls at the edge at ≈ 0.38 m and is never knocked down). Ramps up: 3° 5/8, 5° 0/8 (0.78 m), 8° 0/8 (0.46 m). So for this policy the meaningful terrain tests are "does it get stuck", not "does it fall", and the Nemesis-style stairs/curb attacks mostly measure stalling. Upstream's rough-terrain training used descending pyramid stairs and a ≤ 1 cm random grid, so the 2 mm result is surprising. The checkpoint's own training config shows edges of 0–1.5 cm in training, and the robot climbs a 3° ramp to 26 mm but stubs its toe on a 2 mm edge. That points to a sim-to-sim gap (MuJoCo Warp vs MuJoCo C mesh–box contact, robot collision variant, or the under-tracked gait speed), not to the policy alone. **UNVERIFIED**; details in `.sdd/changes/CHG-20261122-m15-terrain-places/evidence.md`. Terrain results are reported as measurements of this setup, not as claims about the policy.

## 5. What needs the owner (blocking items)

| # | Item | Why | Options |
|---|---|---|---|
| 1 | ~~Approve installing the Python environment~~ **Done 2026-11-22** (`.venv`, 254 MB) — was: **Approve installing the Python environment** (~300 MB: MuJoCo 3.10.0, ONNX Runtime 1.24.4, numpy 2.4.1, actuator-model library) | Required for M-01; the install was blocked by permissions on 2026-11-22 | Approve, or run `uv sync` yourself once `pyproject.toml` exists |
| 2 | ~~Policy files~~ **Done 2026-11-22** via `scripts/fetch_assets.py` (official Hugging Face client, SHA-256 verified) — was: **Policy files** (git-LFS objects on Hugging Face): `velstand.onnx` (current, `sha256:ce894d30…`), `alpha_walking.onnx` (`sha256:e36332d3…`) and, for retraining parity, the older `velstand.onnx` at revision `665ae4eb` (`sha256:2fc7f8ee…`) that matches the public training checkpoint | Direct download was blocked; `git-lfs` is not installed | (a) `sudo apt install git-lfs` and let me run `git lfs pull` in `assets/upstream/microduck-policies`; (b) allow downloads from `huggingface.co`; (c) download the files yourself into that folder |
| 3 | ~~Disk space~~ **Done** (52 GB free on 2026-11-22) — was: **Disk space** — 3.2 GB free and falling (5.7 GB on 2026-11-11) | The web client (~0.3 GB) and especially the training stack for M-17 (PyTorch CPU + Warp + mjlab ≈ 1–1.5 GB, plus the 4.8 MB checkpoint) will not fit safely | Free ≥ 10 GB; or put `.venv`, caches and `runs/` on another volume |
| 4 | Confirm the parity order in §3 | Sequencing is delegated (DEC-013), but this changes the earlier plan substantially | — |

## 6. What Nemesis's own evaluation says — and what we do with it

Read directly from `docs/results/wide.md` and `docs/PREREGISTRATION.md` in their repository (2026-11-22):

| Pre-registered hypothesis (their wording, paraphrased) | Their verdict |
|---|---|
| H-A: against hardened robots, the language-model attacker finds more strict failures than shuffled, box-sampled and random programs | **NOT SUPPORTED** |
| H-B: its advantage is largest at the smallest compute budgets | **NOT SUPPORTED** |
| H-C: as the search space grows, blind attackers lose more of their failure count than it does | **SUPPORTED** |
| H-S: on stairs and curbs, it finds more strict terrain failures than shuffled programs | **NOT SUPPORTED** |

Our study of their experiments (02 §8, the agent's reading, not the authors' stated conclusion) adds that hand-tuned domain randomisation matched or beat their retraining loop except against mis-tuned randomisation.

**Consequences for our reproduction:**
1. Reproduce the features faithfully, but do not market "AI finds failures better than random" or "retraining makes it robust" as established. Our evidence rules already forbid such claims without our own measurements.
2. Always run a **random-program baseline** next to automated probing (M-12), and report both, so users see whether the language model helped on their robot.
3. For retraining (M-18), compare the fine-tuned candidate against continued training with the robot's standard randomisation, not only against the parent policy.
4. Their value, honestly stated, is the **workflow**: language → physics → evidence → (optional) repair. That is what parity should deliver.
