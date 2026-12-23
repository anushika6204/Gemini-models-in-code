"""Step 5 (Task 2): function declarations and the tool execution loop."""
from __future__ import annotations

from typing import Any, Callable

from google.genai import types
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .step03_guardrails import GuardedModel, require_text, user_content

LIMIT_MESSAGE = "hop limit reached"
GOAL = ("Use the tools: count the words in 'the quick brown fox jumps', "
        "then multiply that count by 12.")


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WordCountArgs(_Args):
    text: str = Field(max_length=10_000)


class MultiplyArgs(_Args):
    a: float
    b: float


def word_count(args: WordCountArgs) -> dict[str, Any]:
    return {"count": len(args.text.split())}


def multiply(args: MultiplyArgs) -> dict[str, Any]:
    return {"product": args.a * args.b}


TOOLS: dict[str, tuple[type[_Args], Callable[[Any], dict], str]] = {
    "word_count": (WordCountArgs, word_count, "Count the words in a text."),
    "multiply": (MultiplyArgs, multiply, "Multiply two numbers."),
}


def declarations() -> list[types.FunctionDeclaration]:
    result = []
    for name, (args_model, _, description) in TOOLS.items():
        schema = args_model.model_json_schema()
        schema.pop("additionalProperties", None)
        result.append(types.FunctionDeclaration(
            name=name, description=description, parameters_json_schema=schema))
    return result


def execute(name: str, raw_args: dict[str, Any] | None) -> dict[str, Any]:
    """Run one tool. Errors go back to the model instead of crashing."""
    if name not in TOOLS:
        return {"error": f"unknown tool: {name}"}
    args_model, function, _ = TOOLS[name]
    try:
        return function(args_model.model_validate(raw_args or {}))
    except ValidationError as exc:
        return {"error": f"invalid arguments: {exc.error_count()} problem(s)"}


def run(model: GuardedModel, goal: str = GOAL) -> str:
    contents = [user_content(types.Part(text=goal))]
    config = types.GenerateContentConfig(
        tools=[types.Tool(function_declarations=declarations())])
    for hop in range(1, model.settings.max_hops + 1):
        response = model.generate(contents, config)
        calls = response.function_calls or []
        if not calls:
            return require_text(response)
        contents.append(response.candidates[0].content)
        parts = []
        for call in calls:
            result = execute(call.name, call.args)
            model.tracer.log("tool_call", hop=hop, name=call.name,
                             args=call.args, result=result)
            parts.append(types.Part(function_response=types.FunctionResponse(
                id=call.id, name=call.name, response=result)))
        contents.append(user_content(*parts))
    model.tracer.log("step_limit", message=LIMIT_MESSAGE,
                     max_hops=model.settings.max_hops)
    return LIMIT_MESSAGE
