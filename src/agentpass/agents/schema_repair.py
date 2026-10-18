"""I1: validate tool-call arguments against JSON Schema; on failure, exactly one repair retry.

The check happens *before* the call reaches the environment. If the model's output is
invalid, the agent is re-asked once with the validator's errors. The repair exchange is
ephemeral: it is not kept in the agent's history, so the conversation the environment,
user and grader see is the same shape as in the base condition. If the retry is still
invalid, the retry's output is used anyway (the environment then reports the error, as
in base). This intervention never retries more than once.
"""

from __future__ import annotations

import copy
import json
from typing import Any

from jsonschema import Draft202012Validator
from tau2.agent.llm_agent import LLMAgentState
from tau2.data_model.message import (
    AssistantMessage,
    MultiToolMessage,
    ToolMessage,
    UserMessage,
)
from tau2.environment.tool import Tool
from tau2.utils.llm_utils import generate

from agentpass.agents.base import TracedLLMAgent, tracer

REPAIR_PROMPT_VERSION = 1
REPAIR_NOTE = (
    "[automatic validator] Your previous response was NOT executed because: {errors}. "
    "Reply again, either with a corrected tool call that matches the tool's JSON schema "
    "or with a message to the user."
)


def strict_schema(params: dict[str, Any]) -> dict[str, Any]:
    """Tighten tau2's generated schema to match what the Python tool accepts.

    - Unknown argument names are rejected (the tool signature has no **kwargs).
    - A property whose default is null may be null (Optional[...] in the signature).
    """
    s = copy.deepcopy(params)
    s.setdefault("additionalProperties", False)
    for prop in s.get("properties", {}).values():
        if "default" in prop and prop["default"] is None and "type" in prop:
            t = prop["type"]
            prop["type"] = [*t, "null"] if isinstance(t, list) else [t, "null"]
    return s


def build_validators(tools: list[Tool]) -> dict[str, Draft202012Validator]:
    return {
        t.name: Draft202012Validator(strict_schema(t.openai_schema["function"]["parameters"]))
        for t in tools
    }


def validate_calls(msg: AssistantMessage, validators: dict[str, Draft202012Validator]) -> list[str]:
    errors = []
    for tc in msg.tool_calls or []:
        v = validators.get(tc.name)
        if v is None:
            errors.append(f"unknown tool '{tc.name}' (available: {', '.join(sorted(validators))})")
            continue
        for e in sorted(v.iter_errors(tc.arguments), key=lambda e: list(e.path)):
            where = ".".join(str(p) for p in e.path) or "(arguments)"
            errors.append(f"{tc.name}: {where}: {e.message}")
    return errors


class SchemaRepairAgent(TracedLLMAgent):
    condition = "i1"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.validators = build_validators(self.tools)

    def _ask(self, messages: list[Any]) -> tuple[AssistantMessage | None, list[str]]:
        try:
            msg = generate(model=self.llm, tools=self.tools, messages=messages, **self.llm_args)
        except json.JSONDecodeError as e:
            return None, [f"tool call arguments were not valid JSON ({e})"]
        return msg, validate_calls(msg, self.validators)

    def _generate_next_message(self, message: Any, state: LLMAgentState) -> AssistantMessage:
        if isinstance(message, MultiToolMessage):
            state.messages.extend(message.tool_messages)
        else:
            state.messages.append(message)
        messages = state.system_messages + state.messages
        msg, errors = self._ask(messages)
        if not errors:
            assert msg is not None
            return msg
        with tracer.start_as_current_span("i1.repair") as span:
            span.set_attribute("i1.errors", json.dumps(errors))
            note = REPAIR_NOTE.format(errors="; ".join(errors))
            if msg is not None and msg.tool_calls:
                # Keep the message format valid: every tool call gets a tool response.
                feedback: list[Any] = [msg] + [
                    ToolMessage(
                        id=tc.id, role="tool", content=note, requestor="assistant", error=True
                    )
                    for tc in msg.tool_calls
                ]
            else:
                feedback = [UserMessage(role="user", content=note)]
            retry, retry_errors = self._ask(messages + feedback)
            span.set_attribute("i1.repaired", not retry_errors)
            span.set_attribute("i1.retry_errors", json.dumps(retry_errors))
            if retry is None:  # retry also unparseable: same failure as base
                raise json.JSONDecodeError("repair retry still invalid JSON", "", 0)
            return retry


def create_schema_repair_agent(tools: Any, domain_policy: str, **kwargs: Any) -> SchemaRepairAgent:
    return SchemaRepairAgent(
        tools=tools, domain_policy=domain_policy, llm=kwargs["llm"], llm_args=kwargs.get("llm_args")
    )
