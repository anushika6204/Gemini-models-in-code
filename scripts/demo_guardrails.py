"""Trigger each guardrail on purpose (simulated faults, real guardrail code)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from google.genai import errors, types  # noqa: E402

from src import step05_function_calling as tools  # noqa: E402
from src import step06_response_schema as schema  # noqa: E402
from src.step01_config import Settings  # noqa: E402
from src.step02_tracing import Tracer  # noqa: E402
from src.step03_guardrails import GuardedModel, GuardrailError, user_content  # noqa: E402
from src.step10_offline import ScriptedClient, reply  # noqa: E402

ASK = [user_content(types.Part(text="hi"))]
BUSY = errors.ServerError(503, {"error": {"message": "scripted", "status": "UNAVAILABLE"}})


def demo(name, script, action, **overrides):
    print(f"\n--- {name} ---")
    model = GuardedModel(ScriptedClient(script), Settings(**overrides),
                         Tracer(f"guard-{name}", "offline-simulated"))
    try:
        action(model)
    except GuardrailError as exc:
        print(f"handled {type(exc).__name__}: {exc}")


demo("step_limit", [reply(call=("word_count", {"text": "a"}))] * 2,
     tools.run, max_hops=2)
demo("timeout", [lambda: time.sleep(1)], lambda m: m.generate(ASK),
     timeout_s=0.2, max_attempts=1)
demo("retry", [BUSY, BUSY, reply("ok")], lambda m: m.generate(ASK), backoff_s=0.2)
demo("budget", [], lambda m: m.generate(ASK), token_budget=100)
demo("validation", [reply('{"priority": 9}')], schema.run)
