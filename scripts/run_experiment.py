"""Run the pre-registered mock base/I1 experiment and build its report, sequentially."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--model", default="qwen3-1.7b")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path(".cache/llm"),
        help="separate cache for a fresh replication",
    )
    parser.add_argument(
        "--check-only", action="store_true", help="check readiness without inference"
    )
    args = parser.parse_args(argv)
    if not args.run_id or Path(args.run_id).name != args.run_id or args.run_id in {".", ".."}:
        parser.error("--run-id must be a single directory name")
    commands = [
        [
            sys.executable,
            str(SCRIPTS / "run_condition.py"),
            "--run-id",
            args.run_id,
            "--condition",
            condition,
            "--model",
            args.model,
            "--domain",
            "mock",
            "--trials",
            "4",
            "--cache-dir",
            str(args.cache_dir),
        ]
        for condition in ("base", "i1")
    ]
    for command in commands:
        result = subprocess.run([*command, "--check-only"], check=False)
        if result.returncode:
            return result.returncode
    if args.check_only:
        return 0
    for command in commands:
        result = subprocess.run(command, check=False)
        if result.returncode:
            return result.returncode
    run_dir = Path("results") / args.run_id
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "make_report.py"), str(run_dir)], check=False
    )
    if result.returncode:
        return result.returncode
    summary = json.loads((run_dir / "summary.json").read_text())
    if not summary["complete"] or set(summary["conditions"]) != {"base", "i1"}:
        print(
            "Incomplete experiment. Report saved; repeat this command to resume.", file=sys.stderr
        )
        return 1
    print(f"Experiment complete: {run_dir / 'tables.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
