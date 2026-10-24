"""Offline integrity checks for archived experiments. No model or API access."""

from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any


def audit_run(run_dir: Path) -> dict[str, Any]:
    """Validate raw evidence and optionally compare a previously sealed checksum inventory.

    Hashes detect edits after sealing; they cannot prove that the original run was honest.
    """
    errors: list[str] = []
    hashes: dict[str, str] = {}
    n_records = 0

    def read(path: Path, jsonl: bool = False) -> Any:
        relative = path.relative_to(run_dir).as_posix()
        try:
            raw = path.read_bytes()
            hashes[relative] = hashlib.sha256(raw).hexdigest()
            return (
                [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
                if jsonl
                else json.loads(raw)
            )
        except (OSError, ValueError, UnicodeError) as exc:
            errors.append(f"{relative}: {type(exc).__name__}")
            return None

    manifest = read(run_dir / "manifest.json")
    conditions = manifest.get("conditions", {}) if isinstance(manifest, dict) else {}
    if not isinstance(conditions, dict):
        errors.append("manifest conditions must be an object")
        conditions = {}
    if not conditions:
        errors.append("manifest has no conditions")
    expected_files: set[str] = {"manifest.json"}
    for condition, meta in conditions.items():
        if (
            not isinstance(meta, dict)
            or not isinstance(condition, str)
            or Path(condition).name != condition
            or condition in {".", ".."}
        ):
            errors.append("invalid condition metadata")
            continue
        trials = meta.get("num_trials", 0)
        seeds = meta.get("trial_seeds", [])
        tasks = meta.get("task_ids", [])
        if (
            not isinstance(trials, int)
            or isinstance(trials, bool)
            or trials < 1
            or not isinstance(seeds, list)
            or len(seeds) != trials
            or any(type(seed) is not int for seed in seeds)
            or not isinstance(tasks, list)
            or not tasks
            or any(
                not isinstance(t, str) or not t or Path(t).name != t or t in {".", ".."}
                for t in tasks
            )
            or len(tasks) != len(set(tasks))
        ):
            errors.append(f"{condition}: invalid manifest task/trial/seed design")
            continue
        if "base_seed" in meta:
            if type(meta["base_seed"]) is not int:
                errors.append(f"{condition}: base_seed must be an integer")
            else:
                rng = random.Random(meta["base_seed"])
                if seeds != [rng.randint(0, 1_000_000) for _ in range(trials)]:
                    errors.append(f"{condition}: seed schedule differs from base_seed")
        for task in tasks:
            for trial in range(trials):
                name = f"{task}__t{trial}"
                record_path = run_dir / "sims" / condition / f"{name}.json"
                trace_path = run_dir / "traces" / condition / f"{name}.jsonl"
                expected_files.update(
                    p.relative_to(run_dir).as_posix() for p in (record_path, trace_path)
                )
                record = read(record_path)
                spans = read(trace_path, jsonl=True)
                identity = {
                    "task_id": task,
                    "trial": trial,
                    "seed": seeds[trial],
                    "condition": condition,
                }
                if record is not None and not isinstance(record, dict):
                    errors.append(f"{record_path.name}: record must be an object")
                    record = None
                if record is not None:
                    n_records += 1
                    for key, value in identity.items():
                        if record.get(key) != value:
                            errors.append(f"{record_path.name}: {key} differs from manifest")
                    reward = record.get("reward")
                    if reward is None:
                        if record.get("termination_reason") not in {
                            "user_sim_exception",
                            "user_error",
                        }:
                            errors.append(f"{record_path.name}: null reward without user-sim error")
                    elif (
                        isinstance(reward, bool)
                        or not isinstance(reward, (float, int))
                        or not math.isfinite(reward)
                        or not 0 <= reward <= 1
                    ):
                        errors.append(f"{record_path.name}: invalid reward")
                if spans is not None and any(not isinstance(s, dict) for s in spans):
                    errors.append(f"{trace_path.name}: trace spans must be objects")
                    spans = None
                if spans is not None:
                    simulations = [s for s in spans if s.get("name") == "simulation"]
                    if len(simulations) != 1:
                        errors.append(f"{trace_path.name}: need exactly one simulation span")
                    else:
                        attrs = simulations[0].get("attributes", {})
                        if not isinstance(attrs, dict):
                            errors.append(f"{trace_path.name}: trace attributes must be an object")
                            attrs = {}
                        for key, value in identity.items():
                            if attrs.get(f"sim.{key}") != value:
                                errors.append(
                                    f"{trace_path.name}: trace {key} differs from manifest"
                                )
    raw_files = [*run_dir.glob("sims/**/*.json"), *run_dir.glob("traces/**/*.jsonl")]
    for path in raw_files:
        if path.relative_to(run_dir).as_posix() not in expected_files:
            errors.append(f"Unexpected raw file: {path.relative_to(run_dir)}")
    seal = run_dir / "raw_checksums.json"
    if seal.exists():
        try:
            if json.loads(seal.read_text()) != dict(sorted(hashes.items())):
                errors.append("Raw checksum inventory differs from sealed archive")
        except (OSError, ValueError):
            errors.append("Cannot read raw checksum inventory")
    return {
        "passed": not errors,
        "n_records": n_records,
        "errors": errors,
        "sha256": dict(sorted(hashes.items())),
    }
