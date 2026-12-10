# Evidence — M-11 locked suites, policy registry, paired comparison, failure library

```
Commands:    uv run pytest -q                                   (offline unit + integration tests, see below)
             uv run irsp serve  +  POST /api/suites/regression/run {"policies": ["velstand", "velstand_665ae4eb"]}
             GET /api/policies, GET /api/library
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U (14 threads), no GPU; Python 3.12.3; mujoco 3.10.0; onnxruntime 1.24.4
Date:        2026-11-22
Label(s):    TESTED_ON_LINUX. Not tested on Windows or Quest.
Proof level: P4 for every suite run (each re-executed and compared bit for bit before it is counted)
```

## What exists

- **Locked suites** (`host/irsp/evaluation/suites.py`, `suites/*.json`, committed). Each suite has a fixed list of validated scenarios, a fixed seed list and a role. It is sealed by a SHA-256 digest over the scenario digests and the seeds. Loading a suite whose content no longer matches is refused, and so is rebuilding a suite whose content would change.
  - `nominal` (nominal_sanity): 1 scenario × 16 seeds, 20 s flat walk.
  - `regression`: 14 Microduck stress scenarios × 8 seeds (pushes 3–7 N from four sides, wet floor, ice, backpack, slope, degraded motors + latency, sensor bias, joint friction, turning + push).
  - `held_out`: 6 scenarios × seeds 100–107. Training refuses any scenario whose digest is in this suite.
- **Policy registry** (`host/irsp/policies.py`, `runs/policies/registry.json`). It holds the three upstream policies (`upstream_pretrained`) plus policies trained here (`trained_here`, with parent and training-job ID). It also stores a live pointer and an append-only changelog. A trained policy cannot be promoted unless its gate record says `passed`, and promotion through the API needs `confirm=true` (a human click).
- **Paired comparison** (`report.compare_policies`): an exact McNemar test on the discordant seed pairs, alpha 0.05, at least 10 pairs. It gives a permitted-claim level (`no_claim`, `no_significant_difference`, `candidate_better`, `candidate_worse`), and the caveat text depends on where the policy came from.
- **Failure library** (`evaluation/library.py`, `GET /api/library`): every knocked-down run whose re-execution matched bit for bit, with scenario, policy, seed and fall cause.

## Observed

Regression suite, velstand vs velstand_665ae4eb (224 runs; every one re-executed, 224/224 bit-identical). The job took 245 s wall time while two other CPU jobs were running.

| Scenario | velstand knocked down | velstand_665ae4eb knocked down |
|---|---|---|
| push right 3 N | 0/8 | 2/8 |
| push right 5 N | 5/8 | 6/8 |
| push right 7 N | 8/8 | 8/8 |
| push left 5 N | 8/8 | 6/8 |
| push behind 5 N | 8/8 | 3/8 |
| push front 5 N | 8/8 | 8/8 |
| wet floor + 3 N | 2/8 | 3/8 |
| ice patch ahead | 8/8 | 8/8 |
| 200 g backpack | 0/8 | 0/8 |
| 0.1 rad slope | 0/8 | 0/8 |
| motors 60 % + 40 ms latency | **8/8** | **0/8** |
| IMU + encoder bias | 0/8 | 0/8 |
| joint friction ×3 | **1/8** | **8/8** |
| turning + 4 N push | 3/8 | 3/8 |
| **Overall** | 59/112 = 52.7 % (95 % CI 43.5–61.7 %) | 55/112 = 49.1 % (CI 40.0–58.2 %) |

Paired over all 112 seed pairs: 18 pairs where only velstand fell, 14 where only velstand_665ae4eb fell. Exact McNemar p = 0.597, so **no significant overall difference**. Per scenario, the two exports behave very differently (motors/latency and joint friction go in opposite directions). An overall rate alone would hide this, which is why the suite report keeps per-scenario rows.

Registry after this session: live = `velstand`; 3 upstream policies; 1+ trained candidates (see M-18 evidence); changelog has 2 entries. The failure library had 359 replay-verified knocked-down runs.

## Defect found and fixed during this work

`suites.summarize` matched runs to suite scenarios by spec digest. Binding a policy to a scenario changes its digest, so every gate and two-policy suite job counted **0 runs and reported 0 % vs 0 %**. The first training smoke gate (candidate `ft-01a203e9`) was affected: its "no regressions" and "held-out not worse" PASS lines are **invalid**.
- Fix: match by `scenario_id`, and raise if any (scenario, policy) group does not have exactly one run per suite seed.
- Regression test: `tests/unit/test_parity_modules.py::test_suite_summary_matches_runs_after_policy_binding`.

## Not done / limits

- Suite scenarios are hand-written by us for Microduck. They are not Nemesis's 52-scenario gauntlet (which targets Go1 and G1).
- Eight seeds per regression scenario gives wide per-scenario intervals; only the overall comparison has enough pairs for a test.
