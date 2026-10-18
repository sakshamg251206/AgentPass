"""Offline end-to-end: real tau2 `mock` environment + grader, scripted agent and user."""

from typing import Any

import pytest
from fakes import ScriptedAgent, ScriptedUser, create_scripted_agent
from tau2.data_model.message import AssistantMessage
from tau2.data_model.simulation import TextRunConfig
from tau2.registry import registry
from tau2.runner.batch import run_single_task
from tau2.runner.helpers import get_tasks

# Gold-action replay should solve every task whose solution is assistant-side only.
# The three zeros need prior message history or user-side tool calls, which the
# scripted fakes do not perform.
EXPECTED = {
    "create_task_1": 1.0,
    "create_task_1_with_env_assertions": 1.0,
    "create_task_1_nl_eval": 1.0,
    "update_task_1": 1.0,
    "update_task_with_message_history": 0.0,
    "update_task_with_initialization_data": 1.0,
    "update_task_with_initialization_actions": 1.0,
    "update_task_with_history_and_env_assertions": 0.0,
    "update_task_with_user_tools": 0.0,
    "impossible_task_1": 1.0,
}


class SilentAgent(ScriptedAgent):
    """Negative control: never calls a tool."""

    def generate_next_message(
        self, message: Any, state: list[Any]
    ) -> tuple[AssistantMessage, list[Any]]:
        msg = AssistantMessage(role="assistant", content="Sorry, I can't help.")
        state.append(msg)
        return msg, state


def _cfg(agent: str) -> TextRunConfig:
    return TextRunConfig(
        domain="mock", agent=agent, user="scripted_user", llm_agent="none", llm_user="none"
    )


@pytest.fixture(scope="module", autouse=True)
def _register() -> None:
    registry.register_agent_factory(create_scripted_agent, "scripted")
    registry.register_agent_factory(
        lambda tools, domain_policy, **kw: SilentAgent(tools, domain_policy, kw["task"]), "silent"
    )
    registry.register_user(ScriptedUser, "scripted_user")


def test_scripted_agent_gets_expected_rewards() -> None:
    tasks = get_tasks("mock")
    assert {t.id for t in tasks} == set(EXPECTED)
    got = {t.id: run_single_task(_cfg("scripted"), t, seed=300).reward_info.reward for t in tasks}
    assert got == EXPECTED


def test_silent_agent_fails_db_task() -> None:
    task = next(t for t in get_tasks("mock") if t.id == "create_task_1")
    assert run_single_task(_cfg("silent"), task, seed=300).reward_info.reward == 0.0
