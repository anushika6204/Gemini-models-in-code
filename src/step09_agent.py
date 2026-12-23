"""Step 9 (stretch): a plan -> act loop whose route Gemini decides.

The Topic 1 agent loop was not supplied, so this is a minimal stand-in.
"""
from __future__ import annotations

from typing import Literal

from google.genai import types
from pydantic import BaseModel, ConfigDict

from . import step05_function_calling as tools
from . import step06_response_schema as schema
from .step03_guardrails import GuardedModel


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["use_tools", "classify_ticket"]
    reason: str


def run(model: GuardedModel, goal: str = tools.GOAL) -> dict:
    prompt = ("Pick the action for this goal: use_tools for counting or "
              f"arithmetic, classify_ticket for support messages.\nGoal: {goal}")
    plan = schema.generate_validated(model, [types.Part(text=prompt)], Plan)
    model.tracer.log("agent_decision", action=plan.action)
    if plan.action == "use_tools":
        outcome: object = tools.run(model, goal)
    else:
        outcome = schema.run(model, goal).model_dump()
    return {"action": plan.action, "outcome": outcome}
