"""Validate the JSON Schema contracts and their example documents.

Runs the same way on Linux, Windows and macOS:

    uv run --with jsonschema python scripts/validate_contracts.py

(or plain `python scripts/validate_contracts.py` if `jsonschema>=4.18` is installed).

What it checks
  1. Every `specs/**/*.schema.json` is itself a valid JSON Schema 2020-12 document.
  2. Every `$ref` between schema files resolves.
  3. Every `specs/**/examples/<name>.<label>.json` validates against `<name>.schema.json`.
  4. Every `specs/**/examples/invalid/<name>.<label>.json` is REJECTED by `<name>.schema.json`
     (these are the negative cases the specs promise, e.g. an absurd force).

This is a check of documents, not of physics, the headset or any application code.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "specs"


def main() -> int:
    try:
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource
    except ImportError:
        print("NOT RUN: needs `jsonschema>=4.18` (try: uv run --with jsonschema python scripts/validate_contracts.py)")
        return 2

    errors: list[str] = []
    schemas: dict[str, dict] = {}  # file stem (without .schema) -> schema
    resources = []
    for path in sorted(SPECS.rglob("*.schema.json")):
        try:
            schema = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{path.relative_to(ROOT)}: not valid JSON: {exc}")
            continue
        name = path.name[: -len(".schema.json")]
        if name in schemas:
            errors.append(f"{path.relative_to(ROOT)}: duplicate schema name '{name}'")
        schemas[name] = schema
        if "$id" not in schema:
            errors.append(f"{path.relative_to(ROOT)}: missing $id")
            continue
        if not schema["$id"].endswith("/" + path.name):
            errors.append(f"{path.relative_to(ROOT)}: $id does not end with the file name")
        try:
            Draft202012Validator.check_schema(schema)
        except Exception as exc:  # jsonschema.SchemaError
            errors.append(f"{path.relative_to(ROOT)}: invalid schema: {exc}")
        resources.append((schema["$id"], Resource.from_contents(schema)))

    registry = Registry().with_resources(resources)

    def validator_for(name: str):
        return Draft202012Validator(schemas[name], registry=registry)

    valid_count = invalid_count = 0
    for path in sorted(SPECS.rglob("examples/**/*.json")):
        rel = path.relative_to(ROOT)
        name = path.name.split(".")[0]
        if name not in schemas:
            errors.append(f"{rel}: no schema named '{name}.schema.json'")
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}: not valid JSON: {exc}")
            continue
        try:
            problems = sorted(validator_for(name).iter_errors(doc), key=lambda e: list(e.absolute_path))
        except Exception as exc:  # unresolved $ref and similar
            errors.append(f"{rel}: could not validate: {exc}")
            continue
        expect_invalid = "invalid" in path.parent.parts[len(SPECS.parts):]
        if expect_invalid:
            invalid_count += 1
            if not problems:
                errors.append(f"{rel}: expected to be REJECTED but it validated")
        else:
            valid_count += 1
            for p in problems[:5]:
                where = "/".join(str(x) for x in p.absolute_path) or "<root>"
                errors.append(f"{rel}: {where}: {p.message[:200]}")

    print(f"Schemas checked: {len(schemas)}")
    print(f"Valid examples checked: {valid_count}")
    print(f"Invalid (must-reject) examples checked: {invalid_count}")
    if errors:
        print("FAILED:")
        for e in errors:
            print(" -", e)
        return 1
    print("PASS: contract validation")
    return 0


if __name__ == "__main__":
    sys.exit(main())
