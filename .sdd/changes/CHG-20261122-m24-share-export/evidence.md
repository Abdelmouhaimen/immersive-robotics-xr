# Evidence — M-24 share and export: clips, share page, run bundles

```
Commands:    POST /api/jobs (side-push, 8 seeds) -> GET /api/jobs/{id}/bundle.zip, GET /api/jobs/{id}/share.html
             uv run irsp bundle verify <bundle.zip>
             uv run irsp bundle import <bundle.zip>         (verifies, imports to runs/imported/<bundle_id>/, re-executes every run)
             uv run irsp clip <run_id>                       (see M-22 evidence)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U, no GPU; Python 3.12.3; mujoco 3.10.0
Date:        2026-11-22
Label(s):    TESTED_ON_LINUX. Not tested on Windows or Quest.
```

## What exists

- **Run bundle** (`host/irsp/evaluation/bundles.py`): a zip of each run's manifest, scenario, journal, trace and replay check, plus the report. It also holds `bundle.json`, which lists the SHA-256 of every file.
  - Robot model, meshes and policy files are **not** included, only their digests (inside each manifest). The recipient fetches them under their own licences with `scripts/fetch_assets.py`. This keeps the CC BY-NC-SA meshes out of anything we distribute.
  - Import checks every digest. It refuses absolute paths, `..` and files missing from the listing. It never executes anything from the bundle; re-execution uses the recipient's own code and assets.
- **Share page** (`GET /api/jobs/{id}/share.html`): one self-contained HTML file with no scripts. It shows the scenario, the rates with intervals, the seed tiles, any paired comparison with its permitted claim, the caveats and the attribution. The worst run's clip is embedded if one was rendered.
- **Clip**: `irsp clip` or the results panel; MP4 from the MuJoCo offscreen renderer (M-22).
- Web lab: "Share page" and "Bundle" links in the results panel.

## Observed

| Check | Result |
|---|---|
| Bundle for an 8-seed side-push job | 1,460,429 bytes; `irsp bundle verify` → ok, 0 digest mismatches, 0 unsafe paths, 0 unlisted files |
| `irsp bundle import` | imported 8 runs; **re-execution: bitwise_match × 8** |
| Same bundle with one character changed in each of the 8 journals | `verify` → `ok: false`; `import` → "bundle refused, nothing imported: 8 digest mismatches", exit 1 |
| Share page | 3,014 bytes, 0 `<script>` tags; no clip embedded because none had been rendered for that job |

## Limits

- No GIF or social share card (Nemesis has them). The MP4 clip and the static page cover the same need for a local tool.
- Deep links into the web lab are not implemented. The share page is a standalone file.
