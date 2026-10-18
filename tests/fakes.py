"""Offline fakes: a scripted agent that replays a task's gold actions, and a scripted user.

No LLM, no network. Used for the offline end-to-end test of the tau2 `mock` domain.
"""

from __future__ import annotations

from typing import Any

from tau2.agent.base_agent import HalfDuplexAgent
from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage
from tau2.data_model.tasks import Task
from tau2.user.user_simulator import UserSimulator
from tau2.user.user_simulator_base import STOP


class ScriptedAgent(HalfDuplexAgent[list[Any]]):
    """Emits the task's gold assistant actions one per turn, then states the required info."""

    def __init__(self, tools: Any, domain_policy: str, task: Task) -> None:
        super().__init__(tools=tools, domain_policy=domain_policy)
        crit = task.evaluation_criteria
        self.actions = (
            [a for a in (crit.actions or []) if a.requestor == "assistant"] if crit else []
        )
        self.info = list(crit.communicate_info or []) if crit else []

    def get_init_state(self, message_history: Any = None) -> list[Any]:
        return list(message_history or [])

    def generate_next_message(
        self, message: Any, state: list[Any]
    ) -> tuple[AssistantMessage, list[Any]]:
        i = sum(1 for m in state if isinstance(m, AssistantMessage) and m.tool_calls)
        if i < len(self.actions):
            a = self.actions[i]
            call = ToolCall(id=f"call_{i}", name=a.name, arguments=a.arguments)
            msg = AssistantMessage(role="assistant", content=None, tool_calls=[call])
        else:
            text = "Done. " + " ".join(self.info) if self.info else "Done."
            msg = AssistantMessage(role="assistant", content=text)
        state.append(msg)
        return msg, state

    def set_seed(self, seed: int) -> None:
        pass


def create_scripted_agent(tools: Any, domain_policy: str, **kwargs: Any) -> ScriptedAgent:
    return ScriptedAgent(tools=tools, domain_policy=domain_policy, task=kwargs["task"])


class ScriptedUser(UserSimulator):
    """States its request once, then ends the conversation. Never calls an LLM."""

    def generate_next_message(self, message: Any, state: Any) -> tuple[UserMessage, Any]:
        said = sum(1 for m in state.messages if isinstance(m, UserMessage))
        content = "I need help with my request." if said == 0 else STOP
        msg = UserMessage(role="user", content=content)
        state.messages.append(msg)
        return msg, state

    def set_seed(self, seed: int) -> None:
        pass
