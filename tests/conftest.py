import pytest

from src.step01_config import Settings
from src.step02_tracing import Tracer
from src.step03_guardrails import GuardedModel
from src.step10_offline import ScriptedClient


@pytest.fixture(autouse=True)
def isolated_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # test traces and quarantine stay out of the repo


@pytest.fixture
def make_model(tmp_path):
    def build(script, **overrides):
        settings = Settings(**{"backoff_s": 0, **overrides})
        tracer = Tracer("test", "test", tmp_path, echo=False)
        return GuardedModel(ScriptedClient(script), settings, tracer)
    return build


def events(model):
    return [e["event"] for e in model.tracer.events]
