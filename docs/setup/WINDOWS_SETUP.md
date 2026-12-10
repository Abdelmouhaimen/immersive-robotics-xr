# Windows setup (native Windows 11, no WSL) - DRAFT for M-10

**Status: nothing in this document is `TESTED_ON_WINDOWS`.** It was written on Linux from reading the repository (README, ADR-0001, `docs/architecture/PLATFORM_COMPATIBILITY_MATRIX.md`, the scripts). Milestone M-10 means: run it on the Windows machine, exactly as typed, and fix this document and the code from what actually happened. Every step that fails is a finding, not an embarrassment; paste the output into section 9.

Rules that apply (ADR-0001): native Windows only, no WSL, no Docker; only `uv run ...` and `npm run ...` commands; no Bash, batch or PowerShell scripts in the project. The PowerShell lines below are for you to type, not part of the project. A GPU is not needed and not used; record whether one is present (section 9, item 7).

Where things go: all commands run from the repository root unless stated. Third-party robot files go to `assets\upstream\` (git-ignored) and runs to `runs\`.

## 1. Prerequisites

Open **PowerShell** (not as administrator).

| Tool | Why | Install (verify the command works on your machine) |
|---|---|---|
| uv | Python 3.12 environment and the lock file | `winget install --id astral-sh.uv -e` (or the installer from https://docs.astral.sh/uv/) |
| Git | clone the repository **and** `uv sync` (the lock file has one dependency from GitHub, `better-actuator-models` from `Rhoban/bam`); `setup_training.py` also uses it | `winget install --id Git.Git -e` |
| Node.js LTS | build the browser client | `winget install --id OpenJS.NodeJS.LTS -e` |
| Android platform-tools (optional) | `adb`, only for the USB route to the Quest | download "platform-tools" for Windows from Google's Android developer site, unzip, add the folder to PATH |

Close and reopen PowerShell, then record versions:

```powershell
winget --version; uv --version; git --version; node --version; npm --version
adb version        # only if installed
```

`uv` downloads Python 3.12 itself (`requires-python = ">=3.12,<3.13"`); no separate Python install is needed. The repository docs say nothing about a Windows C++ build toolchain; if `uv sync` tries to compile something and fails, record it (open question 1).

## 2. Clone and install

```powershell
git clone <repository-url> immersive_robotics
cd immersive_robotics
uv sync
```

`uv sync` creates `.venv` from `uv.lock` (mujoco 3.10.0, onnxruntime 1.24.4, numpy 2.4.1, fastapi, uvicorn, cryptography, and the dev group: pytest, onnx, httpx). Use a short path (for example `C:\src\immersive_robotics`); long paths and OneDrive-synced folders are the likeliest cause of file errors (record any).

## 3. Fetch robot assets (checksummed)

```powershell
uv run python scripts/fetch_assets.py            # Microduck model (GitHub archive) and policies (Hugging Face)
uv run python scripts/fetch_assets.py --robots   # Unitree G1 and Go2 (about 67 MB)
uv run irsp assets verify
```

The fetcher downloads from Hugging Face and codeload.github.com, verifies SHA-256 and deletes a file that does not match. It prints a note that the G1 policy still needs conversion (section 4).

Since 2026-12-01 the fetcher also downloads the Microduck model (`pollen-robotics/microduck_rl` at `0daab160d3fb1c2cbaba16a4a19052f36709dd9e`, archive SHA-256 `121e6f36…`) into `assets\upstream\microduck_rl\`; its 118 model files were checked byte-identical to the checkout used on Linux since M-01. Before that date a fresh clone had no Microduck model. The meshes are CC BY-NC-SA 4.0: do not commit or redistribute them.

## 4. G1 policy conversion (optional; only the G1 tests need it)

`scripts/convert_g1_policy.py` converts Unitree's TorchScript `motion.pt` into `assets\upstream\converted\g1_motion@276801e.onnx`. It needs exactly:
- the `--robots` fetch above (it refuses if `motion.pt` is missing or its digest differs from the pinned one);
- the **training environment** at `assets\upstream\train\venv\Scripts\python.exe` (CPU PyTorch 2.9.1), built by `scripts/setup_training.py`: about 2.4 GB, needs `git` and `uv` on PATH, 3 GB free disk, and network access to github.com, pypi.org, download.pytorch.org and huggingface.co.

```powershell
uv run python scripts/fetch_assets.py --training    # the training checkpoint (~4.8 MB)
uv run python scripts/setup_training.py --check     # report what is present, change nothing
uv run python scripts/setup_training.py             # set up (slow); finished steps are skipped
uv run python scripts/convert_g1_policy.py          # must print "max |diff| ... " below 1e-4
uv run irsp assets verify                           # the converted file must match the pinned digest
```

The README does not say whether `--training` is required before `setup_training.py`; `setup_training.py` imports its fetch helpers and downloads the parent checkpoint itself (open question 2). Skip this whole section if you only want Microduck: G1 tests are skipped, not failed, when assets are missing. The conversion is reproducible, so the committed G1 policy manifest already carries the expected digest: do not run `irsp assets manifest` (it rewrites every robot's manifest, timestamps included). Training itself (retraining) is out of scope for M-10.

## 5. Build the client and run the tests

```powershell
cd client
npm ci
npm run build
npm test
cd ..
uv run pytest -q
uv run python scripts/validate_foundation.py
uv run python scripts/validate_contracts.py
```

`npm ci` uses `client/package-lock.json` (README says `npm install`; `npm ci` is stricter and preferred for a verification run). `npm run build` runs `tsc --noEmit && vite build`. `npm test` runs `node --test src/frames.test.ts`. The validators are documentation checks: they say nothing about physics. Run them with `uv run python` (the README writes `python3`, which does not exist on Windows). Record the pytest summary line including the number of skipped tests (skips mean unfetched assets).

## 6. Run the web lab

```powershell
uv run irsp serve
```

Open http://127.0.0.1:8765. Plain HTTP on loopback only. Stop with Ctrl+C.

Optional keys: create `.env` in the repository root with `OPENAI_API_KEY=...` and `DEEPGRAM_API_KEY=...` using any editor (save as UTF-8, no BOM, file name exactly `.env`, not `.env.txt`). Never paste keys into logs, issues or this document. Without them the offline phrase author is used and voice and photo features are unavailable. Whether the `.env` loader tolerates a BOM or Windows line endings is untested (open question 4).

## 7. Headset

**Wi-Fi (no developer mode, no cable):**

```powershell
uv run irsp serve --lan
```

It starts HTTPS on all interfaces with a self-signed certificate (valid for the PC's IPv4 addresses) and prints an address containing a 6-digit pairing code. Windows Defender Firewall will prompt on first start: tick **Private networks only**, not Public. If there was no prompt or you dismissed it, the Quest will not connect: check Windows Security > Firewall > Allow an app, and the network profile (the Wi-Fi must be marked Private). Type the printed `https://<PC address>:8765/pair/<code>` in Quest Browser, accept the certificate warning once, open Live bench, press Enter VR. Guest or company Wi-Fi often isolates devices; a phone hotspot for both is the documented fallback (`docs/demo/OPERATOR_GUIDE.md`). On Wi-Fi, Quest Browser keeping WebXR active on a self-signed page is `UNVERIFIED` (the evidence file for LAN mode lists it as not run).

**USB (developer mode on):** plug in, put the headset on, accept "Allow USB debugging" (tick Always allow), then in a second terminal:

```powershell
adb devices -l
uv run irsp serve                                       # terminal 1
uv run python scripts/quest_usb.py info                 # headset and browser versions (JSON)
uv run python scripts/quest_usb.py connect              # adb reverse + opens http://localhost:8765/?ws=live in Quest Browser
uv run python scripts/quest_usb.py watch                # latency and push stats every 5 s
```

Over USB the page is `http://localhost`, which counts as secure, so no certificate is needed. On Windows the Meta/Oculus USB driver may be needed for `adb` to see the Quest (open question 5). Desktop emulation (`http://127.0.0.1:8765/?ws=live&xr=emulate`) is MOCK input and does not count as a headset test. Do not run batch jobs while someone is in the headset.

## 8. Cross-platform replay

Runs are re-executed, never played back, and compared by final-state digest. A run recorded on Linux and replayed on Windows reports `bitwise_match`, `within_tolerance` or `mismatch` (`host/irsp/evaluation/runs.py::replay`). The tolerance is not yet measured: requirement NFR-EVL-05 is `TBD - needs measurement (M-10)`. Note the code's `within_tolerance` currently only checks that the platform or MuJoCo version differs and that the `fell` outcome is the same, not a trajectory or fall-time window as the requirement text says (open question 6).

Moving a run: the simplest route that exists in the code is a bundle. Make one on the Linux machine from a finished job in the web lab (download "bundle.zip", endpoint `/api/jobs/<id>/bundle.zip`), copy it to Windows, then:

```powershell
uv run irsp bundle verify path\to\bundle.zip
uv run irsp bundle import path\to\bundle.zip      # imports to runs\imported\<id>\ and re-executes every run
```

`import` prints the verdict counts (for example `bitwise_match x16`). Alternatively copy a `runs\<run_id>\` folder from Linux into `runs\` here and run `uv run irsp eval replay <run_id>` (exit code 0 for `bitwise_match` and `within_tolerance`). Replay refuses if the policy or model digest differs, which is the check you want. Also run a fresh batch on Windows and replay it on the same machine, where only `bitwise_match` is acceptable:

```powershell
uv run irsp eval run scenarios/examples/side-push.json --seeds 16 --replay-check
```

To compare Windows with Linux outcomes, use the same scenario and seeds on both and compare the reports (`--report <file>.json`). Which suites and which seeds the owner wants compared is open question 7.

## 9. M-10 checklist (fill in)

Mark each item PASS, FAIL or NOT RUN and paste the actual output (a screenshot is not enough; copy text). Label evidence `TESTED_ON_WINDOWS` only for items marked PASS here.

| # | Item | Command | Result | Output pasted |
|---|---|---|---|---|
| 1 | Environment recorded | `systeminfo` (OS name, version, CPU, RAM); `Get-PSDrive C`; versions from section 1 | | |
| 2 | `uv sync` from `uv.lock`, no manual edits | `uv sync` | | |
| 3 | Assets fetched, digests verified | `fetch_assets.py` and `--robots`, `irsp assets verify` | | |
| 4 | G1 conversion (or NOT RUN, with the reason) | section 4 | | |
| 5 | Validators | `validate_foundation.py`, `validate_contracts.py` | | |
| 6 | Deterministic suite | `uv run pytest -q` (record passed/skipped/failed) | | |
| 7 | GPU presence recorded, not required: nothing broke without selecting one | `Get-CimInstance Win32_VideoController \| Select Name, DriverVersion` | | |
| 8 | Client builds and its test passes | `npm ci`, `npm run build`, `npm test` | | |
| 9 | Server starts; web lab loads; a Test run completes | `uv run irsp serve` | | |
| 10 | Same-machine replay is bitwise | `irsp eval run ... --replay-check` | | |
| 11 | Linux run replayed on Windows (verdict, fall time, final digest difference if any) | `irsp bundle import` or `irsp eval replay` | | |
| 12 | Cross-platform tolerance: Linux vs Windows nominal and force-sweep suites compared; proposed tolerance written for NFR-EVL-05 | `irsp eval run`, reports | | |
| 13 | LAN mode: firewall prompt (Private only), pairing page, certificate accepted on the Quest | `irsp serve --lan` | | |
| 14 | Headset over USB: `info`, `connect`, Enter VR, a guided push, session replays | `quest_usb.py` | | |
| 15 | Headset over Wi-Fi: same, plus latency | `irsp serve --lan` | | |
| 16 | Path and encoding: repository path with a space or non-ASCII user name; non-ASCII text in a scenario title; `.env` as saved by Notepad; CRLF in files written by the project; files in `runs\` readable on Linux | note exactly what was tried | | |
| 17 | Long paths: `uv sync`, `fetch_assets.py --robots` and `npm ci` from a deep path (or state the path length used) | | | |
| 18 | OS-neutral rule held: no step required Bash, WSL, batch or a hand-typed script | review | | |

## 10. Open questions (to settle during M-10)

1. Does `uv sync` need a C/C++ toolchain on Windows for any package (the actuator-model library comes from Git)? Nothing in the repository says.
2. Is `fetch_assets.py --training` required before `setup_training.py`, or does the latter fetch everything itself?
3. Are the regenerated G1/Go2 manifests identical on Windows (they embed `retrieved_at` timestamps and file digests; line-ending conversion by Git on checkout could change digests of the XML files)? Check `git config core.autocrlf` before cloning; consider cloning with `git clone -c core.autocrlf=false` and record which you used.
4. (Resolved in code 2026-12-01) The `.env` reader accepts CRLF line ends and a UTF-8 BOM (`utf-8-sig`); still confirm that the providers show as on in the web lab.
5. Does `adb` see the Quest without extra drivers, and is the udev-style permission issue (described for Linux in `tests/device/QUEST_SESSION_SHEET.md`) absent on Windows?
6. What should `within_tolerance` mean (code vs NFR-EVL-05 text) and what window do the first Linux/Windows measurements suggest?
7. Which Linux runs does the owner want as the cross-platform reference set (suggested: the nominal and force-sweep suites, 16 seeds)?
8. Do the process pools used for batch runs (`--workers`) behave on Windows (spawn, not fork)? Run item 10 and note timings; if it hangs, retry with `--workers 1` and record it.
9. (Resolved 2026-12-01) The Microduck model is now fetched by `scripts/fetch_assets.py` (section 3).
