"""Step 6 (Task 3): enforce a JSON response schema and validate the object."""
from __future__ import annotations

from typing import Literal, TypeVar

from google.genai import types
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .step03_guardrails import (GuardedModel, InvalidOutput, quarantine,
                                require_text, user_content)

T = TypeVar("T", bound=BaseModel)
TICKET = ("Support ticket: I was charged twice for my subscription this month "
          "and I need the extra payment refunded today.")


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: Literal["billing", "technical", "account", "other"]
    priority: int = Field(ge=1, le=5)
    summary: str = Field(min_length=5, max_length=200)
    needs_human: bool


def generate_validated(model: GuardedModel, parts: list[types.Part],
                       schema: type[T]) -> T:
    """Request schema-constrained JSON, then validate it independently."""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=schema.model_json_schema())
    response = model.generate([user_content(*parts)], config)
    raw = require_text(response)
    try:
        result = schema.model_validate_json(raw, strict=True)
    except ValidationError as exc:
        reason = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'root'}: {e['msg']}"
                           for e in exc.errors())
        quarantine(raw, reason, model.tracer)
        raise InvalidOutput(f"schema validation failed: {reason}") from exc
    model.tracer.log("validated", schema=schema.__name__)
    return result


def run(model: GuardedModel, ticket: str = TICKET) -> Ticket:
    if not ticket.strip():
        raise ValueError("ticket must not be empty")
    prompt = f"Classify this ticket. Priority 5 is most urgent.\n{ticket}"
    return generate_validated(model, [types.Part(text=prompt)], Ticket)
