"""Pre-registered user-simulator error rule (v1). Fixed before any real run; see docs/PREREG.md.

A trial is a *user-sim error* if any of:
  U1  the user simulator raised a non-transient exception (record termination "user_sim_exception");
  U2  tau2 classified the termination as `user_error`;
  U3  the user simulator's first message contains the stop token (it ended the
      conversation before stating its request).
Primary analysis excludes these trials; a task keeps its remaining n' trials for pass^k
if n' >= k, otherwise it is dropped for that k (counts reported). Sensitivity analysis
counts them as failures instead. Agent crashes (`agent_crash`) are never excluded.
"""

from __future__ import annotations

from typing import Any

RULE_VERSION = 1
STOP = "###STOP###"


def user_sim_error(record: dict[str, Any]) -> str | None:
    """Return the rule id (U1/U2/U3) that fires for a trial record, or None."""
    term = record.get("termination_reason")
    if term == "user_sim_exception":
        return "U1"
    if term == "user_error":
        return "U2"
    sim = record.get("simulation") or {}
    users = [m for m in sim.get("messages", []) if m.get("role") == "user"]
    if users and STOP in (users[0].get("content") or ""):
        return "U3"
    return None
