import time

import pytest
from google.genai import errors, types

from src.step02_tracing import redact
from src.step03_guardrails import (BudgetExceeded, CallTimeout, InvalidOutput,
                                   ModelCallFailed, require_text, user_content)
from src.step10_offline import reply
from tests.conftest import events

ASK = [user_content(types.Part(text="hi"))]


def api_error(cls, code):
    return cls(code, {"error": {"message": "scripted", "status": "SCRIPTED"}})


def test_retry_then_success_with_exponential_backoff(make_model):
    error = api_error(errors.ServerError, 503)
    model = make_model([error, error, reply("ok")], backoff_s=1)
    waits = []
    model.sleep = waits.append
    assert require_text(model.generate(ASK)) == "ok"
    assert waits == [1, 2]


def test_retry_is_capped(make_model):
    model = make_model([api_error(errors.ServerError, 503)] * 3)
    with pytest.raises(ModelCallFailed):
        model.generate(ASK)
    assert len(model.client.requests) == 3


def test_permanent_error_is_not_retried(make_model):
    model = make_model([api_error(errors.ClientError, 400)])
    with pytest.raises(ModelCallFailed):
        model.generate(ASK)
    assert "retry" not in events(model)


def test_timeout_fires(make_model):
    model = make_model([lambda: time.sleep(1)], timeout_s=0.05, max_attempts=1)
    with pytest.raises(CallTimeout):
        model.generate(ASK)
    assert "timeout" in events(model)


def test_budget_rejects_before_calling(make_model):
    model = make_model([], token_budget=100)
    with pytest.raises(BudgetExceeded):
        model.generate(ASK)
    assert model.client.requests == [] and "budget_rejected" in events(model)


def test_truncated_output_is_rejected():
    with pytest.raises(InvalidOutput, match="MAX_TOKENS"):
        require_text(reply("half an ans", finish="MAX_TOKENS"))


def test_key_shaped_strings_are_redacted():
    fake = "AIza" + "x" * 35
    assert fake not in redact(f"failed with key {fake}")
