"""Step 4 (Task 1): first guarded call through the google-genai SDK."""
from __future__ import annotations

from google.genai import types

from .step03_guardrails import GuardedModel, require_text, user_content

PROMPT = "In one sentence, say what a large language model is."


def run(model: GuardedModel, prompt: str = PROMPT) -> str:
    if not prompt.strip():
        raise ValueError("prompt must not be empty")
    response = model.generate([user_content(types.Part(text=prompt))])
    return require_text(response)
