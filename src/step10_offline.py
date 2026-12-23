"""Step 10: scripted stand-in client for offline demos and tests.

Nothing here comes from Gemini. Every response is hand-written.
"""
from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from google.genai import types


def reply(text: str | None = None, call: tuple[str, dict] | None = None,
          finish: str = "STOP") -> types.GenerateContentResponse:
    part = (types.Part(function_call=types.FunctionCall(name=call[0], args=call[1]))
            if call else types.Part(text=text or ""))
    return types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[part]), finish_reason=finish)])


def blocked_prompt() -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        prompt_feedback=types.GenerateContentResponsePromptFeedback(
            block_reason="SAFETY"))


class ScriptedClient:
    """Returns (or raises) each scripted item in order."""

    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.requests: list[dict] = []
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, **request: Any) -> Any:
        self.requests.append(request)
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item() if callable(item) else item


TICKET_JSON = json.dumps({"category": "billing", "priority": 4, "needs_human": True,
                          "summary": "Customer was charged twice and wants a refund."})
RECEIPT_JSON = json.dumps({
    "merchant": "Sample Cafe", "date": "2026-01-15", "currency": "USD",
    "items": [{"name": "Coffee", "amount": 3.5}, {"name": "Bagel", "amount": 2.25}],
    "total": 5.75})


def script_for(task: str) -> list[Any]:
    tool_turns = [
        reply(call=("word_count", {"text": "the quick brown fox jumps"})),
        reply(call=("multiply", {"a": 5, "b": 12})),
        reply("The text has 5 words, and 5 x 12 = 60."),
    ]
    plan = json.dumps({"action": "use_tools", "reason": "counting and arithmetic"})
    return {
        "task1": [reply("A large language model predicts text from patterns "
                        "learned from large amounts of data.")],
        "task2": tool_turns,
        "task3": [reply(TICKET_JSON)],
        "task4": [reply(RECEIPT_JSON)],
        "task5": [blocked_prompt()],
        "agent": [reply(plan), *tool_turns],
    }[task]
