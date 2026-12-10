# ADR-0008 — Evidence: an append-only run journal, and replay by re-execution

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval.
- **Date:** 2026-11-11
- **Covers:** DATA-01, DATA-02, DATA-12, SIM-07, ROB-07.

## Decision

1. **Every run writes a run directory**, including runs that abort:

```
runs/<run_id>/
  manifest.json      EvaluationRun (evaluation-run.schema.json)
  scenario.json      the validated ScenarioSpec that was run
  journal.jsonl      append-only events, one JSON object per line, ordered by sim_step
  trace.npz          qpos, qvel, actions and base pose at control rate
```

   `runs/` is local and git-ignored. A run is shared by exporting its directory as a bundle (M-11).

2. **The journal records every external influence on the simulation, by `sim_step`:** latched input samples (reduced to the proxy targets actually applied), scripted perturbation starts and ends, run-control commands, calibration changes, interaction events, detector state changes, overruns and errors. Journal lines are schema-validated when written.
3. **Replay means re-execution.** A replay loads the same model, policy, spec and seed, and feeds the journal's latched inputs back at the same steps. It does not play back recorded poses. The result is a new `EvaluationRun` of kind `replay` with `parent_run_id`.
4. **Replay is checked, with an honest tolerance statement:**
   - Same machine, same library versions: the final-state digest must match **bitwise**. A mismatch is a defect.
   - Different machine or OS: results are compared within a stated numeric tolerance on base pose over time, and outcome (fell / did not fall, fall time within a window). Cross-platform bitwise equality is not promised, because floating-point results can differ between builds; the tolerance is `TBD - needs measurement` and is first measured in M-10 (Linux versus Windows).
   - A run whose replay does not reproduce is marked `mismatch` and excluded from reports with that reason shown.
5. **Viewing a past run** in the headset or desktop is a client receiving state from a replay; the client shows `REPLAY` at all times. The trace file exists for fast scrubbing and plotting, and is never the basis of a result.
6. **Formats are plain and durable:** JSON, JSON Lines and NumPy `.npz`. No database. An index of runs can be rebuilt by scanning manifests.

## Why

- A recording of poses proves that something was drawn. Re-execution proves that the stated model, policy, scenario and inputs produce the stated outcome — the distinction the demonstration contract insists on.
- Logging inputs by step (ADR-0003) is what makes a hand push — which no one can repeat exactly — re-checkable afterwards.
- Plain files keep evidence readable in ten years and on any operating system.

## Alternatives considered

| Option | Why not |
|---|---|
| Record and play back body poses only | Not evidence of dynamics; cannot be re-run against another policy. |
| Video capture as the record | Useful for communication; proves nothing about physics. May accompany a run, never replace it. |
| A database or experiment-tracking service | Adds a dependency and possibly a network service for no benefit at this scale. |
| MCAP / ROS bag | Good format; heavier tooling than needed now. A converter can be added if robotics users ask for it. |

## Consequences

- Policy inference must be deterministic for a fixed input (single-threaded or fixed-order CPU execution); any nondeterminism found is a defect to fix or a caveat to record.
- Journals of long embodied sessions grow at roughly the input rate; size is measured in M-05 and compression added only if needed.

## Verification

`REQ-EVL-*`, `REQ-PHY-*`. M-03: scripted run re-executed bitwise on the development host. M-05: embodied run re-executed bitwise from its journal. M-10: cross-platform tolerance measured.
