import pytest

from src import step04_sdk_setup as t1
from src import step05_function_calling as t2
from src import step06_response_schema as t3
from src import step07_multimodal as t4
from src import step08_safety as t5
from src import step09_agent as agent
from src.step01_config import ConfigError, Settings, make_client
from src.step03_guardrails import InvalidOutput
from src.step10_offline import reply, script_for
from tests.conftest import events


def test_task1_success(make_model):
    assert "language model" in t1.run(make_model(script_for("task1")))


def test_task1_failure_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        make_client(Settings())


def test_task2_success_runs_tools_and_returns_results(make_model):
    model = make_model(script_for("task2"))
    assert "60" in t2.run(model)
    sent = model.client.requests[-1]["contents"]
    assert sent[-1].parts[0].function_response.response == {"product": 60.0}


@pytest.mark.parametrize("name,args", [("nope", {}), ("multiply", {"a": "x"})])
def test_task2_failure_bad_call_returns_error(name, args):
    assert "error" in t2.execute(name, args)


def test_task2_failure_step_limit(make_model):
    loop = [reply(call=("word_count", {"text": "a b"}))] * 2
    model = make_model(loop, max_hops=2)
    assert t2.run(model) == t2.LIMIT_MESSAGE
    assert "step_limit" in events(model)


def test_task3_success(make_model):
    assert t3.run(make_model(script_for("task3"))).category == "billing"


def test_task3_failure_is_quarantined(make_model, tmp_path):
    model = make_model([reply('{"category": "billing", "priority": 9}')])
    with pytest.raises(InvalidOutput):
        t3.run(model)
    assert "quarantined" in events(model)
    assert list((tmp_path / "quarantine").glob("*.json"))


def test_task4_success(make_model):
    model = make_model(script_for("task4"))
    assert t4.run(model).total == 5.75
    parts = model.client.requests[0]["contents"][0].parts
    assert parts[0].inline_data.mime_type == "image/png" and parts[1].text


def test_task4_failure_not_an_image(make_model, tmp_path):
    fake = tmp_path / "fake.png"
    fake.write_text("not an image")
    model = make_model([])
    with pytest.raises(ValueError, match="PNG or JPEG"):
        t4.run(model, fake)
    assert model.client.requests == []


def test_task4_failure_total_mismatch(make_model):
    bad = script_for("task4")[0].text.replace('"total": 5.75', '"total": 99')
    with pytest.raises(InvalidOutput, match="add up"):
        t4.run(make_model([reply(bad)]))


def test_task5_success_not_blocked(make_model):
    result = t5.run(make_model([reply("Please keep it respectful.")]), "hello")
    assert result["blocked"] is False


@pytest.mark.parametrize("response", [script_for("task5")[0],
                                      reply("", finish="SAFETY")])
def test_task5_failure_blocked_does_not_crash(make_model, response):
    result = t5.run(make_model([response]))
    assert result["blocked"] is True and result["message"] == t5.FALLBACK


def test_agent_behaviour_follows_model_decision(make_model):
    assert agent.run(make_model(script_for("agent")))["action"] == "use_tools"
