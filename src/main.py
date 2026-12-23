"""Command line entry point: python -m src.main <task> [--offline]."""
from __future__ import annotations

import argparse
import json
import sys

from pydantic import BaseModel

from . import step04_sdk_setup, step05_function_calling, step06_response_schema
from . import step07_multimodal, step08_safety, step09_agent
from .step01_config import ConfigError, load_settings, make_client
from .step02_tracing import Tracer
from .step03_guardrails import GuardedModel, GuardrailError
from .step10_offline import ScriptedClient, script_for

TASKS = {
    "task1": step04_sdk_setup.run,
    "task2": step05_function_calling.run,
    "task3": step06_response_schema.run,
    "task4": step07_multimodal.run,
    "task5": step08_safety.run,
    "agent": step09_agent.run,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.main")
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("--offline", action="store_true",
                        help="use hand-written responses; no API key needed")
    args = parser.parse_args(argv)
    mode = "offline-simulated" if args.offline else "live"
    try:
        settings = load_settings()
        client = (ScriptedClient(script_for(args.task)) if args.offline
                  else make_client(settings))
        model = GuardedModel(client, settings, Tracer(args.task, mode))
        result = TASKS[args.task](model)
    except (ConfigError, GuardrailError, ValueError) as exc:
        print(f"ERROR {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if isinstance(result, BaseModel):
        result = result.model_dump()
    print("RESULT:", json.dumps(result, indent=2))
    print("trace:", model.tracer.path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
