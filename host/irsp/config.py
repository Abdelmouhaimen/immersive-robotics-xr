"""Runtime configuration. Secrets come from the environment or the git-ignored .env file; they are never
printed, logged, journalled or written anywhere (DEC-020)."""
from __future__ import annotations

import os

from .paths import ROOT

_loaded = False


def load_env() -> None:
    """Read KEY=VALUE lines from ROOT/.env into os.environ without overriding variables already set."""
    global _loaded
    if _loaded:
        return
    _loaded = True
    path = ROOT / ".env"
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():      # utf-8-sig: Windows Notepad may add a BOM
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def get(name: str, default: str | None = None) -> str | None:
    load_env()
    return os.environ.get(name, default)


def has(name: str) -> bool:
    return bool(get(name))
