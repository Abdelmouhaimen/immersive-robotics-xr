# Evidence rules — what may be claimed, and on what proof

**Status:** PROPOSED (2026-11-11). Not owner-approved.
**Purpose:** keep a plan from being mistaken for an implementation, a picture for a simulation, an estimate for a measurement, and a checkpoint swap for learning.

## 1. The proof ladder

Each rung requires everything below it. A statement about the system must name the rung it rests on.

| Level | Name | What it proves | Minimum evidence | What it does **not** prove |
|---|---|---|---|---|
| P0 | Displayed | Something was drawn | Screenshot or video | That any physics ran |
| P1 | Dynamics simulated | MuJoCo stepped the stated model | Run manifest with model digest and step count; final-state digest | That a policy controlled the robot |
| P2 | Policy-driven | The stated policy file produced the actions | Policy digest in the manifest; action trace; adapter matches the upstream reference | That any disturbance was applied as stated |
| P3 | Bounded disturbance logged | A specified or estimated force was applied within bounds and recorded | Journal entries with applied force per step; bounds check; for embodied input, contact mapping id and version | That the result repeats |
| P4 | Repeatable evaluation | The outcome is reproducible and aggregated honestly | Replay check passes; N seeds; fall rate with interval; exclusions listed | Anything about a real headset session |
| P5 | Embodied on device | A person on a real Quest 3 produced the disturbance | P4 evidence for the session + device record sheet with headset OS and browser versions, tracking-gap and latency statistics | Real-world force equivalence; real-robot behaviour |
| P6 | Trained and gated | A policy was trained here and passed promotion | `TrainingJob` record; output digest ≠ parent digest; frozen-suite reports; human promotion record | Robustness outside the tested suites; real-world readiness |

**Never implied at any level:** that a simulated contact force equals a real push of the same number; that simulated robustness transfers to the physical robot; that an upstream pre-trained policy was produced or improved by this system.

## 2. Evidence labels

Used in evidence files, reports, the user interface and documentation.

| Label | Meaning | Who may apply it |
|---|---|---|
| `CONFIRMED` | The owner stated it; recorded in `DECISIONS.md` | Only by citing a `DEC-` entry |
| `PROPOSED` | Architect or agent recommendation, not approved | Anyone |
| `UNVERIFIED` | Believed or read in documentation, not observed here | Anyone |
| `DEFERRED` | Intentionally later; in the roadmap | Anyone |
| `IMPLEMENTED` | Code exists at a named revision | With the revision |
| `TESTED_ON_LINUX` | Observed on the Linux development host | With command, revision, output |
| `TESTED_ON_WINDOWS` | Observed on a native Windows machine, no WSL | With command, revision, output, Windows version |
| `TESTED_ON_QUEST` | Observed on a physical Quest 3 | With headset OS and browser version, record sheet |
| `MOCK` | A stand-in was used for the named part (for example desktop pointer instead of tracked hand) | Must name the part |
| `REPLAY` | Re-execution or viewing of a past run | Automatically by the host |
| `ESTIMATED` | Derived through a stated model, not measured (for example contact force from tracked motion) | Must name the model and version |

Rules:

- A label never upgrades by association. Passing on Linux says nothing about Windows. A desktop emulator session is never `TESTED_ON_QUEST`. Hosted CI on a Windows runner is CI evidence, not `TESTED_ON_WINDOWS`.
- Reading a README, a changelog or source code yields `UNVERIFIED` at best.
- `IMPLEMENTED` without a test result is not `VERIFIED`.

## 3. Forbidden and required wording

| Situation | Do not say | Say |
|---|---|---|
| Force from a hand or controller push | "measured", "the user pushed with 3 N" | "contact force ≈ 3 N (estimated, mapping `<id>@<version>`)" |
| Scripted force | "estimated" | "applied 3 N for 0.2 s as specified" |
| Switching between two upstream policies | "trained", "improved", "learned", "hardened" | "compared two pre-trained policies" |
| Before M-18 | any wording that a training run occurred | "training is not available in this build" |
| One dramatic fall | "the robot fails under X" | "1 of 1 trials fell; run N seeds for a rate" |
| A small-N comparison | "policy B is more robust" | the permitted claim from the report's `claim_allowed` field |
| Latency | "real-time", "instant" | "median X ms, 95th percentile Y ms, ± Z ms clock uncertainty" |
| Simulation results | "ready for deployment", "safe" | "in simulation, on these suites, …; real-world behaviour not assessed" |
| Head tracking data | "face tracking", "gaze" | "head position and orientation" |
| Photo-derived terrain | "measured friction" | "assumed friction range a–b (estimated from image, unverified)" |

The user interface, report generator and documentation are checked against this table (automated string checks where practical; review otherwise).

## 4. What an evidence record contains

Every claim that something works is backed by an entry in `.sdd/changes/<change>/evidence.md`:

```
Requirement(s): REQ-…
Command: <exact command>
Environment: <OS, CPU, GPU or none, Python, key library versions; headset OS and browser if a device was used>
Revision: <git commit> (dirty: yes/no)
Date: <UTC>
Observed output: <summary> + path to full output or run directory
Result: PASS | FAIL | NOT RUN (reason)
Label(s): TESTED_ON_LINUX | …
Proof level reached: P0–P6
```

`NOT RUN` with a reason is always acceptable. An invented `PASS` never is.

## 5. Comparison and statistics rules

1. **Same conditions.** Policies are compared on the same scenario digests and the same seeds (paired).
2. **Counts, not anecdotes.** Report trials, falls, rate and a 95 % Wilson interval. With fewer than 10 trials, show the counts and the interval and make no comparative claim.
3. **Paired test for differences.** Exact McNemar test on discordant seed pairs. The report states the permitted claim (`none`, `differs_descriptively`, `candidate_better_on_this_suite`, `candidate_worse_on_this_suite`); the bar for the last two is set in `specs/evaluation` and fixed before the runs.
4. **No silent exclusion.** Every excluded run is listed with its reason. Runs whose replay check failed are excluded and listed.
5. **Scripted, embodied and replayed-embodied results are separate rows**, never pooled.
6. **Suites have roles** — `nominal_sanity`, `target`, `regression`, `held_out`, `exploratory` — and are locked by digest. Held-out scenarios never enter training inputs; this is checked by digest.
7. **Thresholds are fixed before data.** A gate's pass criterion is written down before the runs that test it.
8. **Narrative text may cite numbers from the report and may not introduce new ones.** If a language model writes it, the report says so.

## 6. Separation of live, replay and stand-in data in the product

- The client always shows one of `LIVE SIMULATION`, `REPLAY`, `MOCK`, taken from the host, not chosen by the client.
- Every run manifest lists its evidence labels; a report's proof level is the lowest among its runs.
- Authors are identified on every scenario (`human`, `template`, `llm`, `captured_interaction`, `search`).
- Policies carry their origin (`upstream_pretrained`, `trained_here`).

## 7. Who checks

The implementer produces evidence. A separate verification pass (`/sdd-verify`) re-runs or inspects it. A review pass (`/sdd-review`) checks wording against §3. The owner approves gates. No one of these substitutes for another.
