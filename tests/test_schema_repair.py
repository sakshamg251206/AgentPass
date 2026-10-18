import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import tau2.utils.llm_utils as llm_utils
from litellm.main import ModelResponse
from tau2.data_model.message import UserMessage
from tau2.registry import registry

from agentpass.agents.schema_repair import (
    SchemaRepairAgent,
    build_validators,
    strict_schema,
    validate_calls,
)
from agentpass.tracing import otel

GOOD = {"user_id": "user_1", "title": "Buy milk"}


def _resp(
    name: str | None = None, args: str | None = None, text: str | None = None
) -> ModelResponse:
    msg: dict[str, Any] = {"role": "assistant", "content": text}
    if name is not None:
        msg["tool_calls"] = [
            {"id": "c1", "type": "function", "function": {"name": name, "arguments": args}}
        ]
    return ModelResponse(model="fake", choices=[{"message": msg, "finish_reason": "stop"}])


class Scripted:
    def __init__(self, *responses: ModelResponse) -> None:
        self.responses = list(responses)
        self.requests: list[dict[str, Any]] = []

    def __call__(self, **kwargs: Any) -> ModelResponse:
        self.requests.append(kwargs)
        return self.responses.pop(0)


@pytest.fixture
def tools() -> list[Any]:
    return list(registry.get_env_constructor("mock")().get_tools())


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> Iterator[Scripted]:
    s = Scripted()
    monkeypatch.setattr(llm_utils, "completion", s)
    yield s


def _agent(tools: list[Any]) -> SchemaRepairAgent:
    return SchemaRepairAgent(tools=tools, domain_policy="be nice", llm="openai/fake", llm_args={})


def _call(name: str, args: dict[str, Any], tools: list[Any]) -> list[str]:
    from tau2.data_model.message import AssistantMessage, ToolCall

    msg = AssistantMessage(
        role="assistant", tool_calls=[ToolCall(id="1", name=name, arguments=args)]
    )
    return validate_calls(msg, build_validators(tools))


def test_validator_accepts_valid_and_optional_null(tools: list[Any]) -> None:
    assert _call("create_task", GOOD, tools) == []
    assert _call("create_task", {**GOOD, "description": None}, tools) == []


@pytest.mark.parametrize(
    "args, fragment",
    [
        ({"user_id": "user_1"}, "'title' is a required property"),
        ({"user_id": 5, "title": "x"}, "is not of type"),
        ({**GOOD, "priority": "high"}, "Additional properties are not allowed"),
    ],
)
def test_validator_rejects_invalid(tools: list[Any], args: dict[str, Any], fragment: str) -> None:
    errs = _call("create_task", args, tools)
    assert errs and fragment in errs[0]


def test_unknown_tool_rejected(tools: list[Any]) -> None:
    assert "unknown tool 'delete_everything'" in _call("delete_everything", {}, tools)[0]


def test_strict_schema_does_not_mutate_input() -> None:
    p = {"properties": {"a": {"type": "string", "default": None}}}
    strict_schema(p)
    assert p == {"properties": {"a": {"type": "string", "default": None}}}


def test_invalid_then_valid_is_repaired(tools: list[Any], fake: Scripted) -> None:
    fake.responses = [
        _resp("create_task", json.dumps({"user_id": "user_1"})),
        _resp("create_task", json.dumps(GOOD)),
    ]
    agent = _agent(tools)
    state = agent.get_init_state()
    out, state = agent.generate_next_message(UserMessage(role="user", content="hi"), state)
    assert out.tool_calls[0].arguments == GOOD
    assert len(fake.requests) == 2
    # the retry saw the validator's error; the agent's kept history did not
    assert "required property" in json.dumps(fake.requests[1]["messages"])
    assert "automatic validator" not in json.dumps([m.model_dump() for m in state.messages])
    assert len(state.messages) == 2  # user message + final assistant message


def test_never_retries_more_than_once(tools: list[Any], fake: Scripted) -> None:
    bad = json.dumps({"user_id": "user_1"})
    fake.responses = [_resp("create_task", bad), _resp("create_task", bad), _resp(text="unused")]
    agent = _agent(tools)
    out, _ = agent.generate_next_message(
        UserMessage(role="user", content="hi"), agent.get_init_state()
    )
    assert len(fake.requests) == 2
    assert out.tool_calls[0].arguments == {"user_id": "user_1"}  # passed through to the env


def test_unparseable_json_is_repaired(tools: list[Any], fake: Scripted) -> None:
    fake.responses = [
        _resp("create_task", '{"user_id": "user_1", "title":'),
        _resp("create_task", json.dumps(GOOD)),
    ]
    agent = _agent(tools)
    out, _ = agent.generate_next_message(
        UserMessage(role="user", content="hi"), agent.get_init_state()
    )
    assert out.tool_calls[0].arguments == GOOD
    assert "not valid JSON" in json.dumps(fake.requests[1]["messages"])


def test_valid_first_time_costs_one_call(tools: list[Any], fake: Scripted) -> None:
    fake.responses = [_resp(text="Hello! How can I help?")]
    agent = _agent(tools)
    agent.generate_next_message(UserMessage(role="user", content="hi"), agent.get_init_state())
    assert len(fake.requests) == 1


def test_repair_is_traced(tools: list[Any], fake: Scripted, tmp_path: Path) -> None:
    exp = otel.setup()
    exp.open(tmp_path / "t.jsonl")
    fake.responses = [
        _resp("create_task", json.dumps({"user_id": "user_1"})),
        _resp("create_task", json.dumps(GOOD)),
    ]
    agent = _agent(tools)
    agent.generate_next_message(UserMessage(role="user", content="hi"), agent.get_init_state())
    exp.shutdown()
    spans = otel.read_spans(tmp_path / "t.jsonl")
    names = [s["name"] for s in spans]
    assert names.count("i1.repair") == 1 and "agent.turn" in names and "tool.call" in names
    repair = next(s for s in spans if s["name"] == "i1.repair")
    assert repair["attributes"]["i1.repaired"] is True
