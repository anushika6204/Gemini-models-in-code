"""Step 3: timeout, retry, token budget, validation and quarantine."""
from __future__ import annotations

import json
import queue
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

import httpx2
from google.genai import errors, types

from .step01_config import Settings
from .step02_tracing import Tracer, redact

TRANSIENT_CODES = {408, 429, 500, 502, 503, 504}
IMAGE_TOKEN_ESTIMATE = 1500  # deliberately generous flat estimate


class GuardrailError(RuntimeError):
    """Base class for every controlled failure."""


class BudgetExceeded(GuardrailError):
    pass


class CallTimeout(GuardrailError):
    pass


class ModelCallFailed(GuardrailError):
    pass


class BlockedResponse(GuardrailError):
    pass


class InvalidOutput(GuardrailError):
    pass


def estimate_tokens(contents: list[types.Content]) -> int:
    """Local estimate (about 4 characters per token); no extra API call."""
    total = 0
    for content in contents:
        for part in content.parts or []:
            if part.inline_data is not None:
                total += IMAGE_TOKEN_ESTIMATE
            elif part.text is not None:
                total += len(part.text) // 4 + 1
            else:
                total += len(part.model_dump_json(exclude_none=True)) // 4 + 1
    return total


def call_with_deadline(fn: Callable[[], Any], timeout_s: float) -> Any:
    """Stop waiting after timeout_s, even if the transport timeout fails."""
    box: queue.Queue = queue.Queue(maxsize=1)

    def worker() -> None:
        try:
            box.put((True, fn()))
        except BaseException as exc:  # handed back to the caller
            box.put((False, exc))

    threading.Thread(target=worker, daemon=True).start()
    try:
        ok, value = box.get(timeout=timeout_s)
    except queue.Empty:
        raise CallTimeout(f"no response within {timeout_s}s") from None
    if ok:
        return value
    raise value


def is_transient(exc: BaseException) -> bool:
    if isinstance(exc, (CallTimeout, httpx2.TimeoutException, httpx2.TransportError)):
        return True
    return isinstance(exc, errors.APIError) and exc.code in TRANSIENT_CODES


class GuardedModel:
    """The only route to the model: budget, deadline, retry and trace."""

    def __init__(self, client: Any, settings: Settings, tracer: Tracer,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.client, self.settings, self.tracer = client, settings, tracer
        self.sleep = sleep
        self.tokens_used = 0

    def generate(self, contents: list[types.Content],
                 config: types.GenerateContentConfig | None = None
                 ) -> types.GenerateContentResponse:
        config = (config or types.GenerateContentConfig()).model_copy()
        config.max_output_tokens = self.settings.max_output_tokens
        estimate = estimate_tokens(contents)
        self._check_budget(estimate)
        for attempt in range(1, self.settings.max_attempts + 1):
            started = time.perf_counter()
            try:
                response = call_with_deadline(
                    lambda: self.client.models.generate_content(
                        model=self.settings.model, contents=contents, config=config),
                    self.settings.timeout_s)
            except Exception as exc:
                self._handle_failure(exc, attempt)
                continue
            self._record(response, estimate, attempt, started)
            return response
        raise ModelCallFailed("retry loop ended without a result")

    def _check_budget(self, estimate: int) -> None:
        projected = self.tokens_used + estimate + self.settings.max_output_tokens
        if projected > self.settings.token_budget:
            self.tracer.log("budget_rejected", projected=projected,
                            budget=self.settings.token_budget)
            raise BudgetExceeded(
                f"projected {projected} tokens > budget {self.settings.token_budget}")

    def _handle_failure(self, exc: Exception, attempt: int) -> None:
        timed_out = isinstance(exc, (CallTimeout, httpx2.TimeoutException))
        if timed_out:
            self.tracer.log("timeout", attempt=attempt,
                            limit_s=self.settings.timeout_s)
        if not is_transient(exc) or attempt >= self.settings.max_attempts:
            self.tracer.log("call_failed", attempt=attempt,
                            error=type(exc).__name__, detail=redact(str(exc))[:200])
            if timed_out:
                raise CallTimeout(str(exc)) from exc
            raise ModelCallFailed(redact(str(exc))[:200]) from exc
        delay = self.settings.backoff_s * 2 ** (attempt - 1)
        self.tracer.log("retry", attempt=attempt, wait_s=delay,
                        error=type(exc).__name__)
        self.sleep(delay)

    def _record(self, response: types.GenerateContentResponse, estimate: int,
                attempt: int, started: float) -> None:
        usage = response.usage_metadata
        total = (usage.total_token_count if usage else None) or estimate
        self.tokens_used += total
        self.tracer.log(
            "model_call", model=self.settings.model, attempt=attempt,
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
            prompt_tokens=usage.prompt_token_count if usage else None,
            output_tokens=usage.candidates_token_count if usage else None,
            total_tokens=total)


def require_text(response: types.GenerateContentResponse) -> str:
    """Return text only from a complete, unblocked, non-empty response."""
    feedback = response.prompt_feedback
    if feedback and feedback.block_reason:
        raise BlockedResponse(f"prompt blocked: {feedback.block_reason.name}")
    if not response.candidates:
        raise InvalidOutput("no candidates returned")
    candidate = response.candidates[0]
    reason = candidate.finish_reason
    if reason and reason.name in {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT",
                                  "SPII", "IMAGE_SAFETY"}:
        raise BlockedResponse(f"response blocked: {reason.name}")
    if reason and reason.name != "STOP":
        raise InvalidOutput(f"incomplete response: {reason.name}")
    parts = candidate.content.parts if candidate.content else None
    text = "".join(p.text for p in parts or [] if p.text and not p.thought).strip()
    if not text:
        raise InvalidOutput("empty response")
    return text


def quarantine(raw: str, reason: str, tracer: Tracer,
               directory: Path | str = "quarantine") -> Path:
    """Store rejected output for inspection; it is never returned."""
    path = Path(directory) / f"{tracer.task}-{uuid.uuid4().hex[:8]}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"reason": redact(reason), "raw": redact(raw)},
                               indent=2), encoding="utf-8")
    tracer.log("quarantined", file=path.name, reason=redact(reason)[:160])
    return path


def user_content(*parts: types.Part) -> types.Content:
    return types.Content(role="user", parts=list(parts))
