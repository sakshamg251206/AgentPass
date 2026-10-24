import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from scripts import run_experiment


def test_check_only_stops_before_inference(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", run)
    assert run_experiment.main(["--run-id", "test", "--check-only"]) == 0
    assert len(calls) == 2
    assert all("--check-only" in c for c in calls)
    assert [c[c.index("--condition") + 1] for c in calls] == ["base", "i1"]


def test_failed_preflight_stops_experiment(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 2)

    monkeypatch.setattr(subprocess, "run", run)
    assert run_experiment.main(["--run-id", "test"]) == 2


def test_help_does_not_fetch_data(tmp_path: Path) -> None:
    script = Path("scripts/run_condition.py").resolve()
    result = subprocess.run(
        [sys.executable, str(script), "--help"], cwd=tmp_path, text=True, capture_output=True
    )
    assert result.returncode == 0
    assert "--check-only" in result.stdout
    assert not (tmp_path / ".cache").exists()


def test_experiment_generates_report_then_detects_missing_trials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    run_dir = tmp_path / "results" / "test"
    run_dir.mkdir(parents=True)
    (run_dir / "summary.json").write_text(
        json.dumps({"complete": False, "conditions": {"base": {}, "i1": {}}})
    )
    calls: list[list[str]] = []

    def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", run)
    assert run_experiment.main(["--run-id", "test"]) == 1
    assert len(calls) == 5
    assert calls[-1][1].endswith("make_report.py")


def test_replication_uses_explicit_cache_directory(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", run)
    assert (
        run_experiment.main(["--run-id", "new", "--check-only", "--cache-dir", ".cache/new"]) == 0
    )
    assert all(c[c.index("--cache-dir") + 1] == ".cache/new" for c in calls)
