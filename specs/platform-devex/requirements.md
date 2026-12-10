# Platform and developer experience — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `DEV` · **Owner role:** developer-experience engineer · **Milestones:** M-00, M-01, M-10 · **Capabilities covered:** DATA-09, DATA-10
**Related:** ADR-0001, ADR-0009, ADR-0010, ADR-0011, ADR-0012; `docs/architecture/CONVENTIONS.md` §6; `docs/validation/EVIDENCE_RULES.md`; `docs/validation/TEST_STRATEGY.md` §6; `.sdd/context/DECISIONS.md` (DEC-017, DEC-018)

## Scope
- **In scope:** the reference platform, toolchain, pinned versions, command uniformity, portability rules and their lint, dependency and disk budgets, third-party asset handling, data-leaving-the-machine rules, repository validators, test and evidence workflow, Windows verification at M-10, spike quarantine and the SDD change workflow.
- **Out of scope:** product behaviour of any other module; training infrastructure (`specs/rl-training`, ADR-0011); the content of contracts (`specs/api-contracts`).
- **Platform status:** Ubuntu 24.04 x86_64 CPU-only is the current reference (owner decision DEC-017). Windows is a target that must keep working and is `UNVERIFIED` until M-10. DEC-018 (Windows remains a later target) is an architect interpretation awaiting owner confirmation.

## Requirements

### REQ-DEV-001 — Reference platform and Windows as a later verified target
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** owner requirement (DEC-017); interpretation awaiting confirmation (DEC-018); architect recommendation (ADR-0001)
- **Intent:** Work proceeds on the machine that exists without silently dropping the Windows target.
- **Actor / trigger:** A requirement, result or document names a platform.
- **Preconditions:** none
- **Behaviour:** The system SHALL treat Ubuntu 24.04 x86_64 without a discrete GPU as the current reference platform and SHALL label evidence produced there `TESTED_ON_LINUX`. Windows (native, no WSL) SHALL remain a supported target whose status is `UNVERIFIED` until M-10 produces `TESTED_ON_WINDOWS` evidence. No required path in M-01 to M-07 SHALL need a GPU, a cloud service or a Windows-only or Linux-only facility. Documents SHALL NOT call DEC-018 confirmed until the owner records it.
- **Errors and negative cases:** A statement that something works on Windows without M-10 evidence is rewritten to `UNVERIFIED`. A required path that needs a GPU is a defect.
- **Data contract:** none
- **Acceptance:**
  - **AC-DEV-001A** Given the evidence file of an M-01 change When it reports a command run on the dev host Then its environment line says Ubuntu 24.04 x86_64 CPU-only and the label is `TESTED_ON_LINUX`.
  - **AC-DEV-001B** (negative) Given a document claiming "works on Windows" with no M-10 evidence When the documentation check is run Then it is flagged and the claim is replaced by `UNVERIFIED`.
- **Verification:** inspection — Linux dev host — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** The owner may confirm that Windows is permanently out of scope (ADR-0001 revisit condition); this module would then be revised through the change workflow.

### REQ-DEV-002 — One interpreter and committed lock files
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0001, ADR-0010)
- **Intent:** Every machine resolves the same dependencies.
- **Actor / trigger:** A developer sets up the project.
- **Preconditions:** `uv` and Node are installed (dev host: `uv` 0.12.1, Node 24.11, read 2026-11-11).
- **Behaviour:** The system SHALL support exactly one Python interpreter line, 3.12, managed with `uv` and a committed `uv.lock`, and a client built with `npm` and a committed `package-lock.json`. Installation SHALL use the lock files without re-resolving (`uv sync --locked`, `npm ci`). Changing a dependency SHALL change the lock file in the same change.
- **Errors and negative cases:** If `uv.lock` or `package-lock.json` is out of date relative to its manifest, the check fails. A second interpreter version is not supported and not tested.
- **Data contract:** `pyproject.toml`, `uv.lock` (M-01); `client/package.json`, `client/package-lock.json` (M-02).
- **Acceptance:**
  - **AC-DEV-002A** Given a clean checkout When `uv sync --locked` runs Then it completes without modifying `uv.lock`.
  - **AC-DEV-002B** (negative) Given a `pyproject.toml` dependency edited without updating `uv.lock` When `uv sync --locked` runs Then it fails and the change is not accepted.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Python 3.12 availability on Windows is expected via `uv python install`; `UNVERIFIED` until M-10.

### REQ-DEV-003 — Identical commands on every operating system
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0001, ADR-0010)
- **Intent:** Documentation, tests and evidence name one command that works everywhere.
- **Actor / trigger:** A developer or reviewer runs a project task.
- **Preconditions:** The environment from REQ-DEV-002.
- **Behaviour:** The system SHALL expose every developer task as `uv run <command>` (host) or `npm run <script>` (client), with arguments and behaviour identical on Linux and Windows. Documentation SHALL give no OS-specific variant of a command. The planned set is in ADR-0010 (`uv run irsp assets fetch`, `sim check`, `eval run`, `eval replay`, `serve`; `uv run pytest`; `npm run dev`, `npm run build`).
- **Errors and negative cases:** A command that works only on one OS, or whose output depends on the shell, is a defect. Where an OS difference is unavoidable (for example the firewall rule at M-10) it is a documented, separately named step outside the required path.
- **Data contract:** none
- **Acceptance:**
  - **AC-DEV-003A** Given the command table in ADR-0010 When each M-01 command is run on the dev host Then it is invoked exactly as written with no shell wrapper.
  - **AC-DEV-003B** (negative) Given a README step of the form `source .venv/bin/activate` or `.\\.venv\\Scripts\\Activate.ps1` When the documentation check runs Then it is flagged as an OS-specific required step.
- **Verification:** inspection + integration — Linux dev host, headless; Windows at M-10 — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Entry points installed by `uv` behave the same on both systems; checked at M-10.

### REQ-DEV-004 — No shell scripts and no POSIX-only modules in required paths
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0001 Verification)
- **Intent:** Nothing in the required path silently needs Bash, PowerShell or a POSIX kernel.
- **Actor / trigger:** A change is proposed.
- **Preconditions:** The lint check exists.
- **Behaviour:** The system SHALL provide a lint check, run by the deterministic suite, that fails if a required path contains a file named `*.sh`, `*.ps1` or `*.bat`, or if Python code under `host/`, `scripts/` or `tests/` imports `termios`, `tty`, `fcntl`, `resource`, `pwd`, `grp` or calls `os.fork`. An exception requires an entry in the lint allow-list with a reason and a labelled Windows alternative, approved through the change workflow. `spikes/` is exempt only because it is not a required path.
- **Errors and negative cases:** The check reports file, line and name. Conditional imports guarded by a platform test still fail unless allow-listed.
- **Data contract:** none
- **Acceptance:**
  - **AC-DEV-004A** Given the repository without any such file or import When the lint runs Then it passes.
  - **AC-DEV-004B** (negative) Given a temporary `tools/setup.sh` in a required path When the lint runs Then it fails naming that file.
- **Verification:** unit — Linux dev host, headless — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** The module list is a floor; new POSIX-only modules are added to the list when found.

### REQ-DEV-005 — Portable paths
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0001)
- **Intent:** Paths mean the same thing on every file system.
- **Actor / trigger:** Code builds or compares a path.
- **Preconditions:** none
- **Behaviour:** The system SHALL build paths with `pathlib`, SHALL NOT hard-code path separators, SHALL NOT create or depend on symbolic links, and SHALL NOT assume case-sensitive or case-insensitive file names: two files whose names differ only by case are forbidden in the repository and in asset manifests. Paths stored in manifests and journals SHALL be relative and use `/` as the stored separator.
- **Errors and negative cases:** A manifest containing an absolute path, a backslash, or two paths equal under case folding fails the manifest check.
- **Data contract:** `robot-model.schema.json` → `assets[].path`; `evaluation-run.schema.json` → `artifacts.*`.
- **Acceptance:**
  - **AC-DEV-005A** Given a manifest with relative `/` paths that are unique under case folding When checked Then it passes.
  - **AC-DEV-005B** (negative) Given a manifest listing `Meshes/A.stl` and `meshes/a.stl` When checked Then it fails with a case-collision error.
- **Verification:** unit — Linux dev host, headless — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Long-path limits on Windows are `UNVERIFIED` until M-10.

### REQ-DEV-006 — Pinned dependency versions and gated upgrades
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0010 rule 3)
- **Intent:** Policy behaviour is compared like-for-like with what the robot's authors used.
- **Actor / trigger:** The environment is locked, or a dependency upgrade is proposed.
- **Preconditions:** Upstream lock file read in M-01.
- **Behaviour:** The system SHALL pin `mujoco 3.10.0`, `onnxruntime 1.24.4` and `numpy 2.4.1` on Python 3.12, equal to the Microduck upstream lock file (read 2026-11-11, `UNVERIFIED`: to be confirmed against that file in M-01 and recorded with the upstream revision). Every run manifest SHALL record the installed versions (`RuntimeInfo`). An upgrade (for example MuJoCo 4.0.0) SHALL be a change that records old and new versions, runs the nominal sanity suite on both, and is accepted only if it passes; numerical differences SHALL be reported, not hidden.
- **Errors and negative cases:** A lock file with a different version of any of the three, without an accepted upgrade change, fails the version check. A failing sanity suite blocks the upgrade.
- **Data contract:** `common.schema.json#/$defs/RuntimeInfo`.
- **Acceptance:**
  - **AC-DEV-006A** Given the locked environment When `uv run python -c` prints the three versions Then they equal the pinned values and a run manifest records them.
  - **AC-DEV-006B** (negative) Given `uv.lock` edited to `mujoco 4.0.0` without an upgrade change When the version check runs Then it fails.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Upstream may differ from what was read; M-01 resolves it. Pins can lag security fixes; reviewed at each milestone.

### REQ-DEV-007 — Inference-only default environment, disk budget and free-disk check
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0001, ADR-0010 rule 4, ADR-0011); observed constraint
- **Intent:** The default install fits the small development disk and never pulls a GPU training stack.
- **Actor / trigger:** A developer installs the default environment, or the host starts a run.
- **Preconditions:** none
- **Behaviour:** The system SHALL install, by default, only inference and simulation dependencies. Training dependencies (PyTorch with CUDA libraries, Warp, mjlab) SHALL live in a non-default optional group that `uv sync` does not resolve unless requested. The default environment SHALL fit a disk budget of `TBD - needs measurement (M-01)` GiB (the dev host had 5.7 GiB free on 2026-11-11). Before an asset fetch and before each run that writes artifacts, the host SHALL check free disk against a threshold of `TBD - needs measurement (M-01)` and refuse with a clear message rather than fail half-way.
- **Errors and negative cases:** If free space is below the threshold, the command exits non-zero before writing anything. An installation that pulls a CUDA package in the default group fails the dependency-group check.
- **Data contract:** none
- **Acceptance:**
  - **AC-DEV-007A** Given the default environment When its installed size is measured Then it is at or below the recorded budget and contains no `torch` or `nvidia-*` package.
  - **AC-DEV-007B** (negative) Given a test hook reporting free disk below the threshold When `irsp assets fetch` runs Then it refuses before downloading and leaves no partial file.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Size measured only in M-01; the budget stays `TBD` until then.

### REQ-DEV-008 — Third-party assets are fetched at pinned revisions, verified and never committed
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0010 rule 2, ADR-0012); owner requirement (CLAUDE.md: record provenance)
- **Intent:** Licences, size and provenance of robot models, meshes and policies are controlled.
- **Actor / trigger:** A developer runs the asset fetch command.
- **Preconditions:** Committed manifests list source URL, revision, licence and digests.
- **Behaviour:** The system SHALL download robot models, meshes and policy files only by `uv run irsp assets fetch`, at the revision named in the committed manifest (for example `microduck_rl` revision `0daab16`), into a git-ignored directory, and SHALL verify every file against its manifest digest before use. Files SHALL NOT be committed. The licence of each asset class SHALL be recorded in the manifest (Microduck code and MJCF Apache-2.0; STL meshes CC-BY-NC-SA-4.0; policy licence tag apache-2.0, `UNVERIFIED`).
- **Errors and negative cases:** A digest mismatch deletes the downloaded file and fails the command. A tracked file under the assets directory fails the repository check.
- **Data contract:** `robot-model.schema.json`, `policy-artifact.schema.json` (`source`, `assets`, `digest`).
- **Acceptance:**
  - **AC-DEV-008A** Given the manifests When the fetch command completes Then each file's SHA-256 equals its manifest digest and `git status` shows no new tracked file.
  - **AC-DEV-008B** (negative) Given a manifest digest altered by one hex digit When the fetch command runs Then it fails, removes the file and no run can start with it.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Upstream repositories can move or disappear; the pinned revision and digest are the only anchor. A local mirror is a later, owner-approved option.

### REQ-DEV-009 — No secrets, recordings or captures in git; no outbound connections unless enabled
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** owner requirement (CLAUDE.md); architect recommendation (ADR-0004, ADR-0012)
- **Intent:** Nothing private leaves the machine by accident.
- **Actor / trigger:** A change is committed, or the host runs.
- **Preconditions:** none
- **Behaviour:** The system SHALL keep credentials, keys, personal recordings, headset captures, run directories and environment images out of git; the repository check SHALL fail if such a path is tracked. The host SHALL make no outbound network connection at run time (including telemetry, update checks and asset downloads) unless a feature that needs it was explicitly enabled by a named flag, and every such connection SHALL be logged with its target. Asset fetch (REQ-DEV-008) is a developer command, not a run-time action.
- **Errors and negative cases:** A test that runs the host with network access blocked SHALL pass; any connection attempt is a failure. A tracked `*.pem`, `.env` or capture file fails the check.
- **Data contract:** none
- **Acceptance:**
  - **AC-DEV-009A** Given the host started with default flags and a network monitor attached When a scripted run completes Then zero outbound connections were attempted.
  - **AC-DEV-009B** (negative) Given a tracked file `runs/x/journal.jsonl` or `.env` When the repository check runs Then it fails naming the file.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Python dependencies may attempt network access on import; the monitor test catches it.

### REQ-DEV-010 — Repository validators and when they must pass
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** architect recommendation (ADR-0009)
- **Intent:** Structure, traceability and contracts are checked mechanically before review.
- **Actor / trigger:** A change touches `specs/`, `docs/`, `.sdd/` or `scripts/`.
- **Preconditions:** Python 3.12; `jsonschema>=4.18` for the contract validator.
- **Behaviour:** The system SHALL provide `scripts/validate_foundation.py` (required files, skills, capability identifiers, requirement-identifier uniqueness, every capability mapped to a milestone, every milestone referenced by a requirement) and `scripts/validate_contracts.py` (REQ-API-013). Both SHALL pass before a change is submitted for review and before any milestone gate. A validator that cannot run is reported as `NOT RUN`.
- **Errors and negative cases:** A duplicate requirement identifier, an unmapped capability or a missing example fails the corresponding validator and blocks review.
- **Data contract:** `scripts/validate_foundation.py`, `scripts/validate_contracts.py`.
- **Acceptance:**
  - **AC-DEV-010A** Given the committed repository When both validators run Then each exits 0 and the outputs are recorded in the change evidence.
  - **AC-DEV-010B** (negative) Given two requirements with the same identifier When `validate_foundation.py` runs Then it exits non-zero naming the identifier.
- **Verification:** unit — Linux dev host, headless — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** Both validators check documents, not behaviour.

### REQ-DEV-011 — One-command deterministic suite; device tests are manual protocols
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0010; TEST_STRATEGY §6)
- **Intent:** Anyone can run all automatable checks headless, and device claims rest on recorded manual sessions.
- **Actor / trigger:** A developer or reviewer runs the tests.
- **Preconditions:** The default environment is installed.
- **Behaviour:** The system SHALL run the whole deterministic suite (unit, integration, contract, lint) headless on CPU with `uv run pytest`, needing no GPU, display, headset or network. Tests that need a Quest SHALL NOT be automated; they SHALL be manual protocols under `tests/device/` with the record sheet of `docs/validation/TEST_STRATEGY.md` §6, and their results SHALL be labelled `TESTED_ON_QUEST` only with a completed sheet. Desktop emulator runs SHALL be labelled `MOCK` for the input.
- **Errors and negative cases:** A test that silently skips for lack of a device is reported as `NOT RUN`, not passed. A suite run that needs network access fails the check of REQ-DEV-009.
- **Data contract:** none
- **Acceptance:**
  - **AC-DEV-011A** Given the dev host without GPU, display or network When `uv run pytest` runs Then the deterministic suite completes and reports counts of passed, failed and not-run tests.
  - **AC-DEV-011B** (negative) Given a device protocol with no completed record sheet When results are summarised Then its status is `NOT RUN`, not `TESTED_ON_QUEST`.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Suite runtime is `TBD - needs measurement (M-01)` and may need markers for slow tests.

### REQ-DEV-012 — Evidence file per change; labels never upgrade
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** architect recommendation (ADR-0009; EVIDENCE_RULES §2)
- **Intent:** Every claim of verification points to a command, an environment and a revision.
- **Actor / trigger:** A change reaches review.
- **Preconditions:** A workspace `.sdd/changes/CHG-YYYYMMDD-slug/` exists from the templates.
- **Behaviour:** The system SHALL require, for every change, an `evidence.md` listing each verification as: command, environment (OS, CPU, versions), repository revision and dirty flag, outcome (`PASS`, `FAIL` or `NOT RUN`) and the evidence label. Labels `TESTED_ON_LINUX`, `TESTED_ON_WINDOWS` and `TESTED_ON_QUEST` SHALL be applied only to what was observed on that platform and SHALL NOT be upgraded by association: Linux results do not imply Windows, an emulator is not a headset, hosted CI on a Windows runner is not `TESTED_ON_WINDOWS`. Reading a README or source yields `UNVERIFIED` at most.
- **Errors and negative cases:** An evidence entry without command, environment or revision is incomplete and the corresponding requirement stays `NOT RUN` in traceability. "Latest evidence" is changed from `NOT RUN` only by citing an evidence file.
- **Data contract:** none
- **Acceptance:**
  - **AC-DEV-012A** Given a completed change When its `evidence.md` is read Then each entry has command, environment, revision and outcome, and each requirement's traceability row cites it.
  - **AC-DEV-012B** (negative) Given an entry labelled `TESTED_ON_WINDOWS` whose environment line says Ubuntu When reviewed Then it is rejected and relabelled `TESTED_ON_LINUX`.
- **Verification:** inspection — Linux dev host — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** Self-reported evidence can be wrong; independent review (`/sdd-review`) samples entries.

### REQ-DEV-013 — Windows verification procedure and optional hosted CI
- **Status:** PROPOSED · **Milestone:** M-10 · **Provenance:** owner requirement (DEC-007/DEC-008 intent, kept by DEC-018 pending confirmation); architect recommendation (ADR-0001)
- **Intent:** Windows support is proven on a real machine, not assumed.
- **Actor / trigger:** A native Windows machine is available.
- **Preconditions:** Windows 11 (or the owner's version, recorded), PowerShell, `adb`, Quest 3, no WSL.
- **Behaviour:** The system SHALL define a Windows verification procedure executed on a native Windows machine without WSL: install `uv` and Node; run the same commands as REQ-DEV-003; run the full deterministic suite; fetch assets with digest verification; run the M-03 evaluation suite; add and record the firewall rule for the chosen port; generate and trust a local certificate for the LAN path; connect a Quest by `adb reverse` and by Wi-Fi; replay Linux-produced runs and measure the cross-platform tolerance (NFR-PHY-04) between final-state digests and trajectories. Results SHALL be labelled `TESTED_ON_WINDOWS` with Windows version and recorded in a change `evidence.md`. A hosted CI job on a Windows runner is a proposal needing owner approval; if adopted it is labelled CI evidence and never `TESTED_ON_WINDOWS`.
- **Errors and negative cases:** Any step that needs WSL fails the procedure. A divergence larger than the measured tolerance is reported, not averaged away. Until the procedure is run, every Windows statement stays `UNVERIFIED`.
- **Data contract:** `evaluation-run.schema.json` → `artifacts.replay_verified`.
- **Acceptance:**
  - **AC-DEV-013A** Given the Windows machine When the procedure is completed Then the evidence lists each step with command, Windows version, outcome and the measured replay tolerance.
  - **AC-DEV-013B** (negative) Given a green hosted Windows CI job and no manual run When the Windows status is asked Then it remains `UNVERIFIED`.
- **Verification:** manual protocol — native Windows machine (not available today) — evidence in `.sdd/changes/<M-10 change>/evidence.md`
- **Risk / assumption:** Hardware access is outside the project's control; M-10 is gated on it. The tolerance is `TBD - needs measurement (M-10)`.

### REQ-DEV-014 — Spike quarantine and the SDD change workflow
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** architect recommendation (ADR-0009, ADR-0010 rule 1); capability DATA-10
- **Intent:** Disposable code cannot leak into the product, and every change follows the same reviewable path.
- **Actor / trigger:** A developer writes a spike or starts a change.
- **Preconditions:** none
- **Behaviour:** The system SHALL keep feasibility code under `spikes/` and SHALL fail a check if any file under `host/` or `client/` imports from it; anything worth keeping SHALL be rewritten against a requirement. Every change to approved behaviour SHALL follow understand, specify, design, plan, implement, verify, reconcile, review, release as needed (ADR-0009), using the `.claude/skills/` skills (`/sdd-specify`, `/sdd-plan`, `/sdd-implement`, `/sdd-verify`, `/sdd-review`, `/sdd-change`) and a workspace `.sdd/changes/CHG-YYYYMMDD-slug/`. A skill's guidance SHALL NOT override a confirmed decision in `.sdd/context/DECISIONS.md`.
- **Errors and negative cases:** An import of `spikes.*` from product code fails the check. A change to a stable requirement identifier's meaning without `/sdd-change` is rejected; identifiers are never renumbered.
- **Data contract:** none
- **Acceptance:**
  - **AC-DEV-014A** Given a spike under `spikes/m01_microduck_cpu/` and no product import of it When the import check runs Then it passes.
  - **AC-DEV-014B** (negative) Given `host/irsp/sim/runtime.py` containing `from spikes.m01_microduck_cpu import x` When the import check runs Then it fails naming the file and line.
- **Verification:** unit + inspection — Linux dev host, headless — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** The import check cannot see dynamic imports; review covers them.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-DEV-01 | Installed size of the default environment | `TBD - needs measurement (M-01)` GiB | `du` equivalent via a Python script on the venv directory |
| NFR-DEV-02 | Minimum free disk before a fetch or a run | `TBD - needs measurement (M-01)` | Size of fetched assets plus the largest run directory |
| NFR-DEV-03 | Runtime of the deterministic suite on the dev host | `TBD - needs measurement (M-01)` | Wall time of `uv run pytest` |
| NFR-DEV-04 | Time from clean checkout to first passing `sim check` | `TBD - needs measurement (M-01)` | Stopwatch, recorded in evidence |
| NFR-DEV-05 | Windows suite pass rate versus Linux | `TBD - needs measurement (M-10)` | Same suite on both hosts |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-DEV-001 | DATA-09 | M-00 | inspection | IMPLEMENTED; TESTED_ON_LINUX (Linux reference host labelled TESTED_ON_LINUX; Windows UNVERIFIED, no TESTED_ON_WINDOWS) (evidence: CHG-20261111-foundation-plan, CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-DEV-002 | DATA-09 | M-01 | integration | PARTIAL: Python 3.12 via uv sync used; committed lock files and npm ci not itemised (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-DEV-003 | DATA-09 | M-01 | inspection + integration | PARTIAL: uv run and npm run used throughout on Linux; Windows behaviour untested (evidence: CHG-20261122-m03-eval-kernel, CHG-20261122-m22-web-lab) (reconciled 2026-12-01) |
| REQ-DEV-004 | DATA-09 | M-01 | unit | NOT RUN: no lint check for shell scripts or POSIX-only modules evidenced (reconciled 2026-12-01) |
| REQ-DEV-005 | DATA-09 | M-01 | unit | NOT RUN: no portable-path check evidenced (reconciled 2026-12-01) |
| REQ-DEV-006 | DATA-09, DATA-10 | M-01 | integration | PARTIAL: mujoco 3.10.0, onnxruntime 1.24.4, numpy 2.4.1 recorded; upgrade gate not exercised (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-DEV-007 | DATA-09 | M-01 | integration | PARTIAL: training environment separate and optional (setup_training.py); disk budget and free-disk check not evidenced (evidence: CHG-20261122-m17-training-spike, CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-DEV-008 | DATA-09 | M-01 | integration | IMPLEMENTED; TESTED_ON_LINUX (assets fetched at pinned revisions, SHA-256 verified, not committed (command is scripts/fetch_assets.py)) (evidence: CHG-20261122-m01-microduck-cpu, CHG-20261122-m24-share-export) (reconciled 2026-12-01) |
| REQ-DEV-009 | DATA-09 | M-01 | integration | PARTIAL: keys in git-ignored .env, ledger holds no keys; tracked-path check and outbound log not evidenced (evidence: CHG-20261122-m22-web-lab) (reconciled 2026-12-01) |
| REQ-DEV-010 | DATA-10 | M-00 | unit | IMPLEMENTED; TESTED_ON_LINUX (validate_foundation.py and validate_contracts.py ran clean 2026-11-12) (evidence: CHG-20261111-foundation-plan) (reconciled 2026-12-01) |
| REQ-DEV-011 | DATA-09, DATA-10 | M-01 | integration | PARTIAL: uv run pytest ran offline, 87 tests green; lint part absent; Quest sheet is manual (evidence: CHG-20261122-m22-web-lab, CHG-20261128-m13-capture) (reconciled 2026-12-01) |
| REQ-DEV-012 | DATA-10 | M-00 | inspection | PARTIAL: evidence.md per change exists; revision and dirty flag absent (not a git repository) (evidence: CHG-20261111-foundation-plan, CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-DEV-013 | DATA-09 | M-10 | manual protocol | NOT RUN: needs a native Windows machine (M-10) (reconciled 2026-12-01) |
| REQ-DEV-014 | DATA-10 | M-00 | unit + inspection | PARTIAL: spikes/ used for feasibility; import-guard check not evidenced (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |

## Open questions
- Owner confirmation of DEC-018 (Windows remains a later target). Until then M-10 is a proposal.
- Disk budget for the default environment and the free-disk threshold: measured in M-01 on a host that had 5.7 GiB free on 2026-11-11.
- Is the upstream lock file (mujoco 3.10.0, onnxruntime 1.24.4, numpy 2.4.1) still current at M-01? ADR-0001 notes newer releases exist (MuJoCo 4.0.0, ONNX Runtime 1.31.1); ADR-0010 keeps the upstream pins.
- Should an optional hosted Windows CI job be proposed to the owner before M-10 for early warning? It uses a third-party service and needs approval.
- Lint scope: should `client/` tooling (Node scripts) also be checked for shell-only steps? Proposed: yes, through the documentation check of REQ-DEV-003.
