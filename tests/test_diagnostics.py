from typing import Any

from agentpass.diagnostics import diagnose_trial


def test_grader_signals_are_separate_from_tool_errors() -> None:
    record: dict[str, Any] = {
        "task_id": "create",
        "trial": 0,
        "reward": 0.0,
        "termination_reason": "user_stop",
        "simulation": {
            "reward_info": {"reward_breakdown": {"DB": 0.0, "COMMUNICATE": 1.0}},
            "messages": [
                {
                    "role": "tool",
                    "requestor": "assistant",
                    "error": True,
                    "content": "Error: User 1 not found",
                },
                {"role": "tool", "requestor": "user", "error": True, "content": "user-side error"},
            ],
        },
    }
    result = diagnose_trial(record)
    assert result["failed_reward_components"] == ["DB"]
    assert result["assistant_tool_errors"] == 1
    assert result["tool_error_messages"] == ["Error: User 1 not found"]
    assert result["success"] is False


def test_early_termination_has_no_invented_grader_cause() -> None:
    result = diagnose_trial(
        {
            "task_id": "a",
            "trial": 1,
            "reward": 0.0,
            "termination_reason": "too_many_errors",
            "simulation": {"reward_info": {"reward_breakdown": None}},
        }
    )
    assert result["failed_reward_components"] == []
    assert result["termination_reason"] == "too_many_errors"


def test_user_sim_failure_is_not_classified_as_agent_success() -> None:
    result = diagnose_trial(
        {
            "task_id": "a",
            "trial": 0,
            "reward": None,
            "termination_reason": "user_sim_exception",
            "simulation": None,
        }
    )
    assert result["user_sim_error"] == "U1"
    assert result["success"] is False
