"""Check archived records/traces and optionally seal their raw SHA-256 inventory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from agentpass.audit import audit_run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument(
        "--seal", action="store_true", help="create raw_checksums.json after validation"
    )
    args = parser.parse_args()
    report = audit_run(args.run_dir)
    if report["passed"] and args.seal:
        seal = args.run_dir / "raw_checksums.json"
        if not seal.exists():
            seal.write_text(json.dumps(report["sha256"], indent=2) + "\n")
    if args.run_dir.is_dir():
        (args.run_dir / "audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "sha256"}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
