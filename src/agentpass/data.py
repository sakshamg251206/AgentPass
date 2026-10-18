"""Download tau2-bench domain data at the pinned commit (never committed to this repo)."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import httpx

TAU2_COMMIT = "fc0055dc4e0a316c3f83133267fbd6faaa770992"  # tag v1.0.1
TAU2_VERSION = "1.0.1"
TAU2_LICENCE = "MIT (Sierra Research)"
RAW = f"https://raw.githubusercontent.com/sierra-research/tau2-bench/{TAU2_COMMIT}/data/"

FILES = [
    "tau2/user_simulator/simulation_guidelines.md",
    "tau2/user_simulator/simulation_guidelines_tools.md",
    "tau2/domains/mock/db.json",
    "tau2/domains/mock/user_db.json",
    "tau2/domains/mock/policy.md",
    "tau2/domains/mock/policy_solo.md",
    "tau2/domains/mock/tasks.json",
    "tau2/domains/mock/split_tasks.json",
    "tau2/domains/retail/db.json",
    "tau2/domains/retail/policy.md",
    "tau2/domains/retail/tasks.json",
    "tau2/domains/retail/split_tasks.json",
]

DEFAULT_DIR = Path(".cache/tau2-data")


def _rows(path: Path) -> int | None:
    """Row count for manifests: list length for tasks.json, else None."""
    if path.name != "tasks.json":
        return None
    tasks = json.loads(path.read_text())
    return len(tasks) if isinstance(tasks, list) else None


def fetch(dest: Path = DEFAULT_DIR) -> list[dict[str, Any]]:
    """Download missing files and return one manifest entry per file."""
    entries = []
    for rel in FILES:
        path = dest / rel
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            r = httpx.get(RAW + rel, timeout=60, follow_redirects=True)
            r.raise_for_status()
            path.write_bytes(r.content)
        data = path.read_bytes()
        entries.append(
            {
                "path": rel,
                "url": RAW + rel,
                "licence": TAU2_LICENCE,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "rows": _rows(path),
            }
        )
    return entries


def use(dest: Path = DEFAULT_DIR) -> None:
    """Point tau2 at the downloaded data. Must run before `import tau2`."""
    os.environ["TAU2_DATA_DIR"] = str(dest.resolve())
