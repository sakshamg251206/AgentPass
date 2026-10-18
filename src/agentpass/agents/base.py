"""Base condition: tau2's own LLMAgent, unchanged, plus tracing and crash classification."""

from __future__ import annotations

import json
from typing import Any

from opentelemetry import trace
from tau2.agent.llm_agent import LLMAgent, LLMAgentState
from tau2.data_model.message import AssistantMessage, MultiToolMessage, ToolMessage

from agentpass.llm.cache import TRANSIENT

tracer = trace.get_tracer("agentpass.agent")


class AgentCrash(RuntimeError):
    """The agent's model produced output the loop cannot use (e.g. unparseable tool JSON).

    Counted as a task failure (reward 0), never as an infrastructure error: a deployed
    agent that crashes has failed the customer.
    """


def _tool_messages(message: Any) -> list[ToolMessage]:
    if isinstance(message, MultiToolMessage):
        return list(message.tool_messages)
    return [message] if isinstance(message, ToolMessage) else []


class TracedLLMAgent(LLMAgent[LLMAgentState]):
    condition = "base"

    def generate_next_message(
        self, message: Any, state: LLMAgentState
    ) -> tuple[AssistantMessage, LLMAgentState]:
        with tracer.start_as_current_span("agent.turn") as span:
            span.set_attribute("agent.condition", self.condition)
            span.set_attribute("agent.input", type(message).__name__ if message else "None")
            for tm in _tool_messages(message):
                with tracer.start_as_current_span("tool.result") as ts:
                    ts.set_attribute("tool.call_id", tm.id)
                    ts.set_attribute("tool.error", bool(tm.error))
                    ts.set_attribute("tool.content", (tm.content or "")[:500])
            try:
                out, state = super().generate_next_message(message, state)
            except TRANSIENT:
                raise
            except Exception as e:  # model-output problem -> task failure
                span.record_exception(e)
                raise AgentCrash(f"{type(e).__name__}: {e}") from e
            for tc in out.tool_calls or []:
                with tracer.start_as_current_span("tool.call") as cs:
                    cs.set_attribute("tool.call_id", tc.id)
                    cs.set_attribute("tool.name", tc.name)
                    cs.set_attribute("tool.arguments", json.dumps(tc.arguments, default=str))
            span.set_attribute("agent.text", (out.content or "")[:1000])
            return out, state


def create_base_agent(tools: Any, domain_policy: str, **kwargs: Any) -> TracedLLMAgent:
    return TracedLLMAgent(
        tools=tools, domain_policy=domain_policy, llm=kwargs["llm"], llm_args=kwargs.get("llm_args")
    )
