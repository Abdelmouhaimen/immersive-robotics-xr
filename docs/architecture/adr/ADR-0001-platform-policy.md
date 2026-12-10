# ADR-0001 — Platform policy: Linux CPU-only now, OS-neutral always, Windows verified later

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval.
- **Date:** 2026-11-11
- **Resolves:** conflict between DEC-007/DEC-008 (Windows + RTX 4070, no Linux in required paths) and DEC-017 (develop for now on a Linux PC without a GPU).
- **Depends on owner confirming:** DEC-018 (Windows remains a later target).

## Context

The original brief fixed a native Windows + RTX 4070 host. On 2026-11-11 the owner directed that development happens for now on a Linux PC with no GPU. Observed machine: Ubuntu 24.04.4, Intel Core Ultra 5 225U, Intel integrated graphics, 30 GiB RAM, 5.7 GiB free disk, Python 3.12 available, `uv` 0.12.1, Node 24.11, `adb` present.

Three things follow from the machine itself, independent of preference:

1. Nothing that needs a discrete GPU can be a required path (batched RL training, local large language models, GPU-only simulators).
2. Disk is nearly full, so multi-gigabyte toolchains (a game-engine editor with Android support, model weights, a deep-learning framework with CUDA) are not installable today.
3. PowerShell is not installed, so PowerShell-only scripts could not be run or verified here.

## Decision

1. **Reference development platform (current):** Ubuntu 24.04 x86_64, CPU only. Evidence produced here is labelled `TESTED_ON_LINUX`.
2. **OS-neutral by construction.** No shell scripts in required paths — neither Bash nor PowerShell. Every developer command is a Python or Node entry point invoked identically on both systems:
   - `uv run <command>` for the host (Python 3.12, lock file committed),
   - `npm run <script>` for the client.
   File paths use `pathlib`; no hard-coded separators, no symlinks, no case-sensitivity assumptions, no POSIX-only modules (`fcntl`, `resource`, `os.fork`).
3. **Windows stays a supported target that must not be broken**, verified in milestone M-10 on the real machine and labelled `TESTED_ON_WINDOWS` only then. Until M-10, Windows support is `UNVERIFIED`. On Windows the constraint "no WSL" continues to apply.
4. **No GPU-required and no cloud-required path** for anything in milestones M-01 to M-07. Optional accelerators and optional remote services are allowed only behind an explicit, labelled, owner-approved switch (see ADR-0007, ADR-0011).
5. **Python 3.12** is the single supported interpreter. Rationale: MuJoCo 4.0.0 and ONNX Runtime 1.31.1 both require Python ≥ 3.11 and publish wheels for Linux x86_64 and Windows x86_64 (PyPI metadata read 2026-11-11); 3.12 is already installed on the development host.

## Alternatives considered

| Option | Why not |
|---|---|
| Keep Windows-only, pause until that machine is used | Blocks all progress; contradicts DEC-017. |
| Linux-only, drop Windows | The owner said "for now"; dropping Windows silently reverses DEC-007. |
| Bash scripts now, PowerShell ports later | Two script sets drift; the PowerShell set would be unverifiable today. |
| Containers (Docker) for reproducibility | Linux containers on Windows need WSL2, which DEC-008 excludes; also disk cost. |

## Consequences

- The module `specs/windows-devex` from the original deliverables list is renamed `specs/platform-devex`, and `WINDOWS_COMPATIBILITY_MATRIX.md` becomes `PLATFORM_COMPATIBILITY_MATRIX.md`. Coverage is unchanged; Windows rows remain.
- `CLAUDE.md` and `AGENTS.md` hard rules are updated from "Windows PowerShell only" to "OS-neutral commands; Linux is the current host; Windows must keep working".
- An optional hosted CI job on a Windows runner could give early warning of Windows breakage before M-10. It uses a third-party service, so it is **proposed, not adopted**, and would count as CI evidence, never as `TESTED_ON_WINDOWS` on the owner's machine.
- GPU-dependent milestones (M-17, M-18) are gated on hardware that is not present.

## Verification

- `REQ-DEV-001..` in `specs/platform-devex/requirements.md`.
- A lint check that fails if the repository contains `*.sh`, `*.ps1` or `*.bat` in a required path, or imports a POSIX-only module.
- M-10 re-runs the full deterministic test suite on Windows.

## Revisit when

The owner states the Windows machine is permanently out of scope, or that it becomes the primary host again.
