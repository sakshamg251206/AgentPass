import json
from pathlib import Path

import pytest

from agentpass.audit import audit_run


def _archive(root: Path) -> Path:
    record = {
        "task_id": "a",
        "trial": 0,
        "seed": 7,
        "condition": "base",
        "reward": 1.0,
        "termination_reason": "user_stop",
    }
    (root / "sims/base").mkdir(parents=True)
    (root / "traces/base").mkdir(parents=True)
    (root / "sims/base/a__t0.json").write_text(json.dumps(record))
    (root / "manifest.json").write_text(
        json.dumps(
            {"conditions": {"base": {"task_ids": ["a"], "num_trials": 1, "trial_seeds": [7]}}}
        )
    )
    span = {
        "name": "simulation",
        "attributes": {"sim.task_id": "a", "sim.trial": 0, "sim.seed": 7, "sim.condition": "base"},
    }
    (root / "traces/base/a__t0.jsonl").write_text(json.dumps(span) + "\n")
    return root


def test_audit_accepts_complete_archive_and_hashes_raw_evidence(tmp_path: Path) -> None:
    report = audit_run(_archive(tmp_path))
    assert report["passed"] is True
    assert report["n_records"] == 1
    assert len(report["sha256"]) == 3
    assert len(report["sha256"]["manifest.json"]) == 64


@pytest.mark.parametrize(
    "field,value", [("seed", 8), ("condition", "i1"), ("reward", float("nan"))]
)
def test_audit_rejects_mismatched_record(tmp_path: Path, field: str, value: object) -> None:
    _archive(tmp_path)
    p = tmp_path / "sims/base/a__t0.json"
    record = json.loads(p.read_text())
    record[field] = value
    p.write_text(json.dumps(record))
    report = audit_run(tmp_path)
    assert report["passed"] is False
    assert any(field in e for e in report["errors"])


def test_missing_trace_and_changed_checksum_are_detected(tmp_path: Path) -> None:
    _archive(tmp_path)
    hashes = audit_run(tmp_path)["sha256"]
    (tmp_path / "raw_checksums.json").write_text(json.dumps(hashes))
    (tmp_path / "traces/base/a__t0.jsonl").unlink()
    result = audit_run(tmp_path)
    assert result["passed"] is False
    assert any("trace" in e.lower() for e in result["errors"])
    assert any("checksum" in e.lower() for e in result["errors"])


def test_seed_schedule_must_match_base_seed(tmp_path: Path) -> None:
    _archive(tmp_path)
    path = tmp_path / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["conditions"]["base"]["base_seed"] = 300
    path.write_text(json.dumps(manifest))
    result = audit_run(tmp_path)
    assert result["passed"] is False
    assert any("seed schedule" in e for e in result["errors"])


@pytest.mark.parametrize(
    "relative,payload",
    [
        ("sims/base/a__t0.json", []),
        ("traces/base/a__t0.jsonl", []),
        ("manifest.json", []),
        ("manifest.json", {"conditions": {"base": []}}),
    ],
)
def test_valid_json_with_wrong_shape_is_a_reported_error(
    tmp_path: Path, relative: str, payload: object
) -> None:
    _archive(tmp_path)
    (tmp_path / relative).write_text(json.dumps(payload))
    result = audit_run(tmp_path)
    assert result["passed"] is False
    assert result["errors"]
