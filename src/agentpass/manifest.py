"""manifest.json per run: code version, environment, hardware, seeds, data, configs."""

from __future__ import annotations

import importlib.metadata as md
import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agentpass import data
from agentpass.usersim_rule import RULE_VERSION

PACKAGES = ["tau2", "litellm", "jsonschema", "opentelemetry-sdk", "numpy", "pandas", "scipy"]


def _cmd(*args: str) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def hardware() -> dict[str, str]:
    return {
        "machine": platform.machine(),
        "platform": platform.platform(),
        "cpu": _cmd("sysctl", "-n", "machdep.cpu.brand_string") or platform.processor(),
        "mem_bytes": _cmd("sysctl", "-n", "hw.memsize"),
    }


def build(run_meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "created_utc": datetime.now(UTC).isoformat(),
        "git_commit": _cmd("git", "rev-parse", "HEAD"),
        "git_dirty": bool(_cmd("git", "status", "--porcelain", "--untracked-files=no")),
        "python": platform.python_version(),
        "packages": {p: md.version(p) for p in PACKAGES},
        "hardware": hardware(),
        "benchmark": {
            "name": "tau2-bench",
            "version": data.TAU2_VERSION,
            "commit": data.TAU2_COMMIT,
            "licence": data.TAU2_LICENCE,
        },
        "data": data.fetch(),
        "user_sim_error_rule_version": RULE_VERSION,
        **run_meta,
    }


def update(run_dir: Path, condition: str, run_meta: dict[str, Any]) -> None:
    """Merge this condition's metadata into <run_dir>/manifest.json."""
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / "manifest.json"
    m = json.loads(path.read_text()) if path.exists() else {}
    m.setdefault("conditions", {})[condition] = build(run_meta)
    path.write_text(json.dumps(m, indent=2, default=str))
