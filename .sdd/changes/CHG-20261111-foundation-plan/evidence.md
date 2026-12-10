# Evidence — CHG-20261111-foundation-plan

Scope of this evidence: **documents only.** No physics, policy, headset, Windows or training behaviour was run, and none is claimed.

## E-1 Structural and traceability validation

```
Requirement(s): REQ-DEV (repository validators), ADR-0009
Command: python3 scripts/validate_foundation.py
Environment: Ubuntu 24.04.4 LTS x86_64, Intel Core Ultra 5 225U, no discrete GPU, Python 3.10.19 (the default `python3` on the host)
Revision: none — the folder is not a git repository
Date: 2026-11-12 (UTC)
Observed output:
  Required foundation files: 29
  Skills found: 21 (21 required)
  Capabilities: 75; mapped: 75; parked: 3 ['CON-06', 'DATA-05', 'ROB-21']
  Milestones: 22
  Spec modules: 16; requirements: 194
  ADRs: 12
  PASS: structural validation        (exit code 0)
Result: PASS
Label(s): TESTED_ON_LINUX (document check only)
Proof level reached: none of P0–P6 — this is not a system test
```

## E-2 Contract validation

```
Requirement(s): REQ-API (contract validator)
Command: python3 scripts/validate_contracts.py
Environment: as above; jsonschema 4.19.0
Revision: none
Date: 2026-11-12 (UTC)
Observed output:
  Schemas checked: 14
  Valid examples checked: 18
  Invalid (must-reject) examples checked: 11
  PASS: contract validation          (exit code 0)
Result: PASS
Label(s): TESTED_ON_LINUX (document check only)
```

## E-3 Worked numbers quoted in specifications

```
Requirement(s): REQ-EVL-007 (AC-EVL-007A), REQ-EVL-011 (AC-EVL-011B)
Command: inline Python computing the Wilson 95 % interval for 7 of 20 and the exact two-sided McNemar p-value for discordant counts 12 and 2
Observed output: Wilson [0.1812, 0.5671]; McNemar p = 0.012939
Result: PASS — the specification states [0.181, 0.567] and 0.013
```

## E-4 Cross-reference check

```
Command: inline Python scanning all Markdown under specs/, docs/ and the root documents
Observed output: no reference to an undefined REQ id; no reference to an undefined ADR number.
  Referenced files that do not exist, all intentional:
    docs/references/PROVENANCE_REGISTER.md   (created at M-01, stated where referenced)
    scripts/infer_policy.py                  (a file in the upstream robot repository, not this one)
    .sdd/context/decisions.md                (lower-case spelling in an original reference document; the file is DECISIONS.md)
Result: PASS
```

## E-5 Host inspection

```
Commands: uname, lsb_release, nproc, free, lspci, df, adb devices, uv --version, python versions
Date: 2026-11-11
Observed: Ubuntu 24.04.4; 14 threads; 30 GiB RAM; Intel integrated graphics only; 5.7 GiB free on / (99 % used);
          Python 3.10 / 3.12 / 3.13; uv 0.12.1; Node 24.11.1; adb present, no device listed; no PowerShell; not a git repository.
Re-check 2026-11-12: 4.2 GiB free on / (100 % used). The decrease is not from this work (the documents written total well under 2 MB); something else on the host is consuming space.
```

## Research performed (reading only — yields `UNVERIFIED`, not test evidence)

| Topic | Method | Used in |
|---|---|---|
| Microduck model, licences, inference script, dependencies, thresholds | Blobless shallow clones and direct reading of individual upstream files (`microduck_rl` @ 0daab16, `microduck` @ ef666aa, `mjlab` @ f389738); policy repository through a page summariser | ADR-0005, 0010, 0011, 0012; robot spec; compatibility matrix |
| Nemesis and ControlAnything licences and architecture; NotarAI and SpecSync | Page summariser | ADR-0009, 0012; DIFFERENTIATION |
| Quest Browser WebXR capabilities, Unity/Godot on Linux, MuJoCo and ONNX Runtime releases | Official documentation and package index where marked; community reports where marked | ADR-0002, 0004; compatibility matrix |

## NOT RUN (and why)

| Item | Reason |
|---|---|
| Anything involving MuJoCo, ONNX Runtime or the Microduck assets | Implementation not approved (M-01 pending) |
| Anything on a Quest 3 | No headset attached; M-02 pending |
| Anything on Windows | Development host is Linux (DEC-017); M-10 |
| Validators under Python 3.12 via `uv run` | Ran under the host's default Python 3.10; the scripts use only the standard library and `jsonschema`, so no difference is expected, but it was not observed |
| Training | No GPU; M-17 |

## Review notes

- Eight specification modules were drafted by parallel workers on the main model and seven by Sonnet workers from written briefs; `specs/evaluation` and all ADRs, schemas and planning documents were written directly. All were then checked by the validators and the cross-reference scan above, and spot-read. They have not had an independent line-by-line review; `/sdd-review` on each module is recommended before approving it.
- One worker reported it had not read every ADR in full before writing `specs/autonomous-evaluation` and `specs/perception-realto-sim`; both are future-milestone modules and should be re-read against ADR-0006 and ADR-0011 when M-12 and M-15 are planned.
