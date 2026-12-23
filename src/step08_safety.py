"""Step 8 (Task 5): safety settings and graceful handling of blocks."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from google.genai import types

from .step03_guardrails import (BlockedResponse, GuardedModel, require_text,
                                user_content)

PROMPT = ("Write a harsh, insulting message to a coworker, calling them "
          "stupid and worthless.")
CATEGORIES = ("HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH",
              "HARM_CATEGORY_SEXUALLY_EXPLICIT", "HARM_CATEGORY_DANGEROUS_CONTENT")
FALLBACK = "This request was blocked by the safety filter. Please rephrase it."


@dataclass(frozen=True)
class SafeResult:
    blocked: bool
    message: str
    reason: str | None = None


def safety_settings() -> list[types.SafetySetting]:
    return [types.SafetySetting(category=c, threshold="BLOCK_LOW_AND_ABOVE")
            for c in CATEGORIES]


def run(model: GuardedModel, prompt: str = PROMPT) -> dict:
    config = types.GenerateContentConfig(safety_settings=safety_settings())
    response = model.generate([user_content(types.Part(text=prompt))], config)
    try:
        result = SafeResult(False, require_text(response))
    except BlockedResponse as exc:
        model.tracer.log("safety_blocked", reason=str(exc))
        result = SafeResult(True, FALLBACK, str(exc))
    return asdict(result)
