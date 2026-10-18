from agentpass.usersim_rule import user_sim_error


def _rec(term: str, first_user: str = "Hi, I need to update a task.") -> dict[str, object]:
    msgs = [
        {"role": "assistant", "content": "Hi! How can I help you today?"},
        {"role": "user", "content": first_user},
        {"role": "user", "content": "thanks ###STOP###"},
    ]
    return {"termination_reason": term, "simulation": {"messages": msgs}}


def test_clean_trial_is_not_an_error() -> None:
    assert user_sim_error(_rec("user_stop")) is None


def test_rules_fire() -> None:
    assert user_sim_error({"termination_reason": "user_sim_exception"}) == "U1"
    assert user_sim_error(_rec("user_error")) == "U2"
    assert user_sim_error(_rec("user_stop", first_user="###STOP###")) == "U3"


def test_agent_crash_is_never_excluded() -> None:
    assert user_sim_error({"termination_reason": "agent_crash", "simulation": None}) is None
