# Spike M-01 — Microduck under its real policy, CPU MuJoCo, real actuator model

Disposable feasibility code (ADR-0010): nothing outside `spikes/` may import it. Product code for M-03 is written against the requirements, using what this spike established.

- `duck.py` — minimal independent adapter: scene build with the BAM XL330 actuator model (as in training), observation (61-D), ONNX inference, action application, fall check, state digest.
- `run_m01.py` — runs every M-01 check and writes `results/m01_results.json`.

```
uv run python scripts/fetch_assets.py
uv run python spikes/m01_microduck_cpu/run_m01.py
```

Evidence and interpretation: `.sdd/changes/CHG-20261122-m01-microduck-cpu/evidence.md`.
