"""manifest.json per run: code version, environment, hardware, seeds, data, configs."""

from __future__ import annotations

import hashlib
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


def source_hashes(root: Path = Path(".")) -> dict[str, str]:
    """Fingerprint source/configs used for new runs, including uncommitted files."""
    files = [
        *root.glob("src/**/*.py"),
        *root.glob("scripts/*.py"),
        *root.glob("configs/*.yaml"),
        root / "pyproject.toml",
        root / "uv.lock",
        root / ".python-version",
    ]
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(files)
        if p.is_file()
    }


def without_credentials(metadata: dict[str, Any]) -> dict[str, Any]:
    """Omit explicit credential fields from nested model arguments and headers."""
    private = {"api_key", "authorization", "access_token", "secret_key", "password", "token"}
    return {
        key: without_credentials(value) if isinstance(value, dict) else value
        for key, value in metadata.items()
        if key.lower().replace("-", "_") not in private
    }


def build(run_meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "created_utc": datetime.now(UTC).isoformat(),
        "source_sha256": source_hashes(),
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
        **without_credentials(run_meta),
    }


def update(run_dir: Path, condition: str, run_meta: dict[str, Any]) -> None:
    """Merge this condition's metadata into <run_dir>/manifest.json."""
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / "manifest.json"
    m = json.loads(path.read_text()) if path.exists() else {}
    conditions = m.setdefault("conditions", {})
    run_meta = without_credentials(run_meta)
    candidate = build(run_meta)
    if condition in conditions:
        provenance = (
            "source_sha256",
            "packages",
            "data",
            "benchmark",
            "user_sim_error_rule_version",
            "python",
        )
        changed = [k for k, v in run_meta.items() if conditions[condition].get(k) != v]
        changed += [k for k in provenance if conditions[condition].get(k) != candidate.get(k)]
        if changed:
            raise ValueError(f"Resume changes {changed}; use a new run ID")
        return
    conditions[condition] = candidate
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(m, indent=2, default=str))
    temporary.replace(path)
