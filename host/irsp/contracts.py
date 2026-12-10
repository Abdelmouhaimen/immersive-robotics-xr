"""JSON Schema contracts (canonical, under specs/) - loading, validation, canonical digests.

REQ-API: the schema files are the source of truth; code validates documents against them.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from .paths import SPECS


class ContractError(ValueError):
    """A document does not satisfy its schema. `problems` lists (json_path, message)."""

    def __init__(self, schema: str, problems: list[tuple[str, str]]):
        self.schema = schema
        self.problems = problems
        head = "; ".join(f"{p}: {m}" for p, m in problems[:3])
        super().__init__(f"{schema}: {len(problems)} problem(s): {head}")


@lru_cache(maxsize=1)
def _schemas() -> tuple[dict[str, dict], Registry]:
    schemas: dict[str, dict] = {}
    resources = []
    for path in sorted(SPECS.rglob("*.schema.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        name = path.name[: -len(".schema.json")]
        schemas[name] = doc
        resources.append((doc["$id"], Resource.from_contents(doc)))
    return schemas, Registry().with_resources(resources)


@lru_cache(maxsize=None)
def validator(name: str) -> Draft202012Validator:
    schemas, registry = _schemas()
    if name not in schemas:
        raise KeyError(f"no schema named {name!r}; known: {sorted(schemas)}")
    return Draft202012Validator(schemas[name], registry=registry)


def problems(doc: Any, name: str) -> list[tuple[str, str]]:
    errs = sorted(validator(name).iter_errors(doc), key=lambda e: list(e.absolute_path))
    return [("/" + "/".join(str(x) for x in e.absolute_path), e.message[:300]) for e in errs]


def problems_at(doc: Any, name: str, def_name: str) -> list[tuple[str, str]]:
    """Validate against one $defs entry of a schema (gives specific messages where a oneOf would not)."""
    schemas, registry = _schemas()
    v = Draft202012Validator({"$ref": f"{schemas[name]['$id']}#/$defs/{def_name}"}, registry=registry)
    errs = sorted(v.iter_errors(doc), key=lambda e: list(e.absolute_path))
    return [("/" + "/".join(str(x) for x in e.absolute_path), e.message[:300]) for e in errs]


def validate(doc: Any, name: str) -> None:
    found = problems(doc, name)
    if found:
        raise ContractError(name, found)


def canonical_json(doc: Any) -> bytes:
    """Deterministic serialisation used for digests: sorted keys, no whitespace, UTF-8."""
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest_doc(doc: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(doc)).hexdigest()


def digest_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()
