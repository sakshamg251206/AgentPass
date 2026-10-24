import json
from pathlib import Path
from typing import Any

import pytest

from agentpass import manifest


def test_resume_preserves_original_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def build(meta: dict[str, Any]) -> dict[str, Any]:
        return {"created_utc": "original", **meta}

    monkeypatch.setattr(manifest, "build", build)
    manifest.update(tmp_path, "base", {"num_trials": 4, "agent_llm": "local"})
    before = (tmp_path / "manifest.json").read_bytes()
    monkeypatch.setattr(manifest, "build", lambda meta: {"created_utc": "new", **meta})
    manifest.update(tmp_path, "base", {"num_trials": 4, "agent_llm": "local"})
    assert (tmp_path / "manifest.json").read_bytes() == before


def test_resume_rejects_changed_design(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(manifest, "build", lambda meta: meta)
    manifest.update(tmp_path, "base", {"num_trials": 4})
    with pytest.raises(ValueError, match="num_trials"):
        manifest.update(tmp_path, "base", {"num_trials": 8})
    assert json.loads((tmp_path / "manifest.json").read_text())["conditions"]["base"] == {
        "num_trials": 4
    }


def test_resume_rejects_changed_implementation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        manifest, "build", lambda meta: {"source_sha256": {"agent.py": "old"}, **meta}
    )
    manifest.update(tmp_path, "base", {"num_trials": 4})
    monkeypatch.setattr(
        manifest, "build", lambda meta: {"source_sha256": {"agent.py": "new"}, **meta}
    )
    with pytest.raises(ValueError, match="source_sha256"):
        manifest.update(tmp_path, "base", {"num_trials": 4})


def test_manifest_omits_agent_and_simulator_credentials() -> None:
    result = manifest.build(
        {
            "agent_llm_args": {"api_key": "fake-agent-secret", "temperature": 0.0},
            "user_llm_args": {
                "api_key": "fake-user-secret",
                "temperature": 1.0,
                "extra_headers": {"Authorization": "fake-bearer-secret"},
            },
        }
    )
    serialized = json.dumps(result)
    assert "fake-agent-secret" not in serialized
    assert "fake-user-secret" not in serialized
    assert "fake-bearer-secret" not in serialized
    assert result["user_llm_args"]["temperature"] == 1.0
