"""Structural and traceability validator for the planning foundation.

Runs the same way on Linux, Windows and macOS, with the standard library only:

    python scripts/validate_foundation.py

It checks DOCUMENTS: required files, skills, capability coverage, requirement IDs,
milestone references, ADR numbering and the no-shell-scripts rule (ADR-0001).
It is NOT a physics, Windows or Quest test, and passing it says nothing about any
application behaviour.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    'README.md', 'PLAN.md', 'START_HERE_FOR_CLAUDE.md', 'CLAUDE.md', 'AGENTS.md',
    '.sdd/context/DECISIONS.md', '.sdd/context/assumptions.md', '.sdd/context/project.md',
    'docs/project/PRODUCT_VISION.md',
    'docs/project/CAPABILITY_INVENTORY.md',
    'docs/project/DEMONSTRATION_CONTRACT.md',
    'docs/project/SCENARIO_EXAMPLES.md',
    'docs/product/PRD.md',
    'docs/product/DIFFERENTIATION.md',
    'docs/architecture/TECHNICAL_CONSTRAINTS.md',
    'docs/architecture/CONVENTIONS.md',
    'docs/architecture/SYSTEM_OVERVIEW.md',
    'docs/architecture/TECHNOLOGY_DECISIONS.md',
    'docs/architecture/THREAT_MODEL.md',
    'docs/architecture/PLATFORM_COMPATIBILITY_MATRIX.md',
    'docs/planning/SDD_DELIVERABLES.md',
    'docs/planning/MILESTONES.md',
    'docs/planning/BACKLOG_TRACEABILITY.md',
    'docs/planning/RISK_REGISTER.md',
    'docs/validation/TEST_STRATEGY.md',
    'docs/validation/EVIDENCE_RULES.md',
    'docs/references/INSPIRATION_AND_PROVENANCE.md',
    # docs/references/USER_PROVIDED_DEMO_TRANSCRIPTS.md is third-party text kept locally, not in the public repo
    'scripts/validate_contracts.py',
]
REQUIRED_SKILLS = [
    'understand-me', 'interrogate', 'sdd-bootstrap', 'sdd-specify',
    'sdd-design', 'sdd-plan', 'sdd-implement', 'sdd-verify',
    'sdd-reconcile', 'sdd-review', 'sdd-change', 'sdd-release',
    'sdd-drive', 'project-windows-compat', 'project-microduck-physics',
    'project-quest-interaction', 'project-scenario-compiler',
    'project-robot-evaluate', 'project-rl-training',
    'project-motion-dataset', 'project-realto-sim'
]
# spec module directory -> requirement domain code (docs/architecture/CONVENTIONS.md section 4)
SPEC_MODULES = {
    'scenario-engine': 'SCN', 'physics-runtime': 'PHY', 'robot-microduck': 'RBT',
    'xr-runtime': 'XRR', 'xr-interactions': 'XRI', 'evaluation': 'EVL',
    'agent-orchestrator': 'AGT', 'object-authoring': 'OBJ', 'mr-and-real-object': 'MRO',
    'perception-realto-sim': 'PER', 'dataset-recording': 'REC', 'rl-training': 'RLT',
    'autonomous-evaluation': 'AEV', 'connectors': 'CNX', 'platform-devex': 'DEV',
    'api-contracts': 'API',
}
# Directories in which shell scripts are forbidden (ADR-0001). Third-party and skill
# content is excluded.
SCRIPT_SCAN_EXCLUDE = {'.git', '.claude', 'node_modules', '.venv', 'runs', 'assets', 'inspiration'}
FORBIDDEN_SCRIPT_SUFFIXES = {'.sh', '.ps1', '.bat', '.cmd'}

errors = []
warnings = []


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


# 1. Required files -----------------------------------------------------------
for f in REQUIRED_FILES:
    p = ROOT / f
    if not p.is_file():
        errors.append(f'Missing required file: {f}')
    elif p.stat().st_size < 100:
        errors.append(f'Suspiciously empty: {f}')

# 2. Skills ---------------------------------------------------------------------
skillsdir = ROOT / '.claude' / 'skills'
found = [p.name for p in skillsdir.iterdir() if p.is_dir()] if skillsdir.is_dir() else []
for name in REQUIRED_SKILLS:
    path = skillsdir / name / 'SKILL.md'
    if not path.exists():
        errors.append(f'Missing skill: {name}')
        continue
    content = path.read_text(encoding='utf-8-sig')
    if not content.startswith('---\n'):
        errors.append(f'YAML front matter missing: {name}')
        continue
    fm = content.split('---', 2)[1]
    if not re.search(rf'(?m)^name:\s*{re.escape(name)}\s*$', fm):
        errors.append(f'Wrong YAML name: {name}')
    if not re.search(r'(?m)^description:\s*\S', fm):
        errors.append(f'Description missing: {name}')
    for ref in ('common.md', 'playbook.md'):
        if not (skillsdir / name / 'references' / ref).exists():
            errors.append(f'Skill reference missing: {name}/{ref}')
extra = sorted(set(found) - set(REQUIRED_SKILLS))
if extra:
    print('Additional skills:', ', '.join(extra))

# 3. Capability ledger ----------------------------------------------------------
capids = []
if (ROOT / 'docs/project/CAPABILITY_INVENTORY.md').is_file():
    caps = read('docs/project/CAPABILITY_INVENTORY.md')
    capids = re.findall(r'(?m)^\|\s*((?:SIM|XR|ROB|VIS|CON|DATA)-\d{2})\s*\|', caps)
    if len(set(capids)) != len(capids):
        errors.append('Duplicate capability IDs in CAPABILITY_INVENTORY.md')
    if len(capids) < 60:
        errors.append(f'Too few capability records: {len(capids)}')

# 4. Milestones -------------------------------------------------------------------
milestones = set()
if (ROOT / 'docs/planning/MILESTONES.md').is_file():
    ms = read('docs/planning/MILESTONES.md')
    milestones = set(re.findall(r'(?m)^\|\s*(M-\d{2})\s*\|', ms))
    if len(milestones) < 8:
        errors.append(f'Too few milestones in overview table: {len(milestones)}')

# 5. Capability -> milestone coverage -------------------------------------------
if (ROOT / 'docs/planning/BACKLOG_TRACEABILITY.md').is_file():
    bt = read('docs/planning/BACKLOG_TRACEABILITY.md')
    mapped = {}
    for cap, first in re.findall(
            r'(?m)^\|\s*((?:SIM|XR|ROB|VIS|CON|DATA)-\d{2})\s*\|\s*(M-\d{2}|PARKED)\s*\|', bt):
        if cap in mapped:
            errors.append(f'Capability mapped twice in BACKLOG_TRACEABILITY.md: {cap}')
        mapped[cap] = first
    for cap in capids:
        if cap not in mapped:
            errors.append(f'Capability not assigned to a milestone or PARKED: {cap}')
    for cap, first in mapped.items():
        if cap not in capids:
            errors.append(f'BACKLOG_TRACEABILITY.md maps unknown capability: {cap}')
        if first != 'PARKED' and first not in milestones:
            errors.append(f'{cap} mapped to unknown milestone {first}')
    parked = sorted(c for c, m in mapped.items() if m == 'PARKED')
else:
    mapped, parked = {}, []

# 6. Spec modules and requirement IDs ----------------------------------------------
all_reqs = {}
req_milestones = set()
for module, code in SPEC_MODULES.items():
    rel = f'specs/{module}/requirements.md'
    p = ROOT / rel
    if not p.is_file():
        errors.append(f'Missing spec module: {rel}')
        continue
    text = p.read_text(encoding='utf-8')
    if 'PROPOSED' not in text.split('\n', 5)[2] if len(text.split('\n')) > 2 else True:
        warnings.append(f'{rel}: status line does not say PROPOSED')
    blocks = re.split(r'(?m)^### ', text)[1:]
    count = 0
    for block in blocks:
        m = re.match(r'(REQ-([A-Z]{3})-(\d{3}))\b', block)
        if not m:
            continue
        rid, rcode = m.group(1), m.group(2)
        count += 1
        if rcode != code:
            errors.append(f'{rel}: {rid} uses domain code {rcode}, expected {code}')
        if rid in all_reqs:
            errors.append(f'Duplicate requirement ID {rid} ({rel} and {all_reqs[rid]})')
        all_reqs[rid] = rel
        body = block.split('\n### ')[0]
        mm = re.findall(r'\*\*Milestone:\*\*\s*(M-\d{2})', body)
        if len(mm) != 1:
            errors.append(f'{rel}: {rid} must name exactly one milestone (found {len(mm)})')
        else:
            req_milestones.add(mm[0])
            if mm[0] not in milestones:
                errors.append(f'{rel}: {rid} names unknown milestone {mm[0]}')
        if 'SHALL' not in body:
            errors.append(f'{rel}: {rid} has no SHALL statement')
        if not re.search(rf'AC-{code}-{m.group(3)}[A-Z]', body):
            errors.append(f'{rel}: {rid} has no acceptance criterion AC-{code}-{m.group(3)}x')
        if rid not in text.split('## Traceability')[-1]:
            errors.append(f'{rel}: {rid} missing from the Traceability table')
    if count < 5:
        errors.append(f'{rel}: only {count} requirements found')
    # every capability the module header claims must exist in the ledger
    header = '\n'.join(text.split('\n')[:6])
    for cap in re.findall(r'\b((?:SIM|XR|ROB|VIS|CON|DATA)-\d{2})\b', header):
        if capids and cap not in capids:
            errors.append(f'{rel}: header names unknown capability {cap}')
    if re.search(r'\b(TESTED_ON_(LINUX|WINDOWS|QUEST))\b.*\bPASS\b', text):
        warnings.append(f'{rel}: contains a PASS next to a TESTED_ON label; nothing has been run')

# 7. ADRs --------------------------------------------------------------------------
adr_dir = ROOT / 'docs/architecture/adr'
adr_numbers = []
if adr_dir.is_dir():
    for p in sorted(adr_dir.glob('ADR-*.md')):
        m = re.match(r'ADR-(\d{4})-', p.name)
        if not m:
            errors.append(f'ADR file name not in ADR-NNNN-title.md form: {p.name}')
            continue
        adr_numbers.append(m.group(1))
        first = p.read_text(encoding='utf-8').split('\n', 1)[0]
        if f'ADR-{m.group(1)}' not in first:
            errors.append(f'{p.name}: title line does not carry its ADR number')
    if len(set(adr_numbers)) != len(adr_numbers):
        errors.append('Duplicate ADR numbers')
else:
    errors.append('Missing directory docs/architecture/adr')

# 8. No shell scripts in required paths (ADR-0001) -------------------------------------
for p in ROOT.rglob('*'):
    if not p.is_file() or p.suffix.lower() not in FORBIDDEN_SCRIPT_SUFFIXES:
        continue
    if set(p.relative_to(ROOT).parts) & SCRIPT_SCAN_EXCLUDE:
        continue
    errors.append(f'Shell script in a required path (ADR-0001): {p.relative_to(ROOT)}')

# 9. Milestones without any requirement (informational) ---------------------------------
unreferenced = sorted(milestones - req_milestones)

print(f'Foundation path: {ROOT}')
print(f'Required foundation files: {len(REQUIRED_FILES)}')
print(f'Skills found: {len(found)} ({len(REQUIRED_SKILLS)} required)')
print(f'Capabilities: {len(capids)}; mapped: {len(mapped)}; parked: {len(parked)} {parked}')
print(f'Milestones: {len(milestones)}')
print(f'Spec modules: {len(SPEC_MODULES)}; requirements: {len(all_reqs)}')
print(f'ADRs: {len(adr_numbers)}')
if unreferenced:
    print('Milestones not named as first milestone by any requirement (informational):',
          ', '.join(unreferenced))
for w in warnings:
    print('WARNING:', w)
print('Note: this validator checks documents, not physics, Windows, or Quest functionality.')
if errors:
    print('FAILED:')
    for err in errors:
        print(' -', err)
    sys.exit(1)
print('PASS: structural validation')
