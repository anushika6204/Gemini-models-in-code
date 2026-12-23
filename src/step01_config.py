"""Step 1: model configuration, env-only credentials and client construction."""
from __future__ import annotations

import os
from dataclasses import dataclass

from google import genai
from google.genai import types


class ConfigError(RuntimeError):
    """Raised when the environment is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    model: str = "gemini-2.5-flash"
    timeout_s: float = 30.0
    max_attempts: int = 3
    backoff_s: float = 1.0
    max_hops: int = 5
    token_budget: int = 20_000
    max_output_tokens: int = 2048

    def __post_init__(self) -> None:
        numbers = (self.timeout_s, self.max_attempts, self.max_hops,
                   self.token_budget, self.max_output_tokens)
        if min(numbers) <= 0 or self.backoff_s < 0:
            raise ConfigError("limits must be positive")


def load_settings() -> Settings:
    """Read non-secret overrides from the environment."""
    env = os.environ
    try:
        return Settings(
            model=env.get("GEMINI_MODEL", Settings.model),
            timeout_s=float(env.get("GEMINI_TIMEOUT_S", Settings.timeout_s)),
            max_attempts=int(env.get("GEMINI_MAX_ATTEMPTS", Settings.max_attempts)),
            max_hops=int(env.get("GEMINI_MAX_HOPS", Settings.max_hops)),
            token_budget=int(env.get("GEMINI_TOKEN_BUDGET", Settings.token_budget)),
        )
    except ValueError as exc:
        raise ConfigError(f"invalid numeric setting: {exc}") from exc


def make_client(settings: Settings) -> genai.Client:
    """Build a client. The key comes only from GEMINI_API_KEY."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise ConfigError("GEMINI_API_KEY is not set")
    options = types.HttpOptions(
        timeout=int(settings.timeout_s * 1000),  # milliseconds
        retry_options=types.HttpRetryOptions(attempts=1),  # retries are ours
    )
    return genai.Client(api_key=key, http_options=options)
