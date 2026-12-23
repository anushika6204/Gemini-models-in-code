# Gemini Models: hands-on assessment

See [architecture.md](architecture.md) and [the PDF report](docs/project_report.pdf).

**Evidence status:** everything under `evidence/offline/` uses hand-written model responses.
No live Gemini run has been made. Run the live capture before submitting.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export GEMINI_API_KEY="your-key"                    # PowerShell: $env:GEMINI_API_KEY="your-key"
```
Optional: `GEMINI_MODEL`, `GEMINI_TIMEOUT_S`, `GEMINI_MAX_ATTEMPTS`, `GEMINI_MAX_HOPS`,
`GEMINI_TOKEN_BUDGET`. The default `gemini-2.5-flash` may no longer be served; if calls
return "not found", set `GEMINI_MODEL` to a current model.

## Run
| Task | Command |
|---|---|
| 1 SDK setup | `python -m src.main task1` |
| 2 Function declarations | `python -m src.main task2` |
| 3 Response schema | `python -m src.main task3` |
| 4 Multimodal | `python -m src.main task4` |
| 5 Safety settings | `python -m src.main task5` |
| Stretch | `python -m src.main agent` |
| Tests | `pytest -v` |
| Guardrail demos | `python scripts/demo_guardrails.py` |
| Capture live evidence and rebuild PDF | `python scripts/capture_evidence.py` |

Add `--offline` to a task or to the capture script to run without a key.

## Before submitting
1. Run the live capture and check every file in `evidence/live/`.
2. If Task 5 shows `blocked: false`, adjust `PROMPT` in `step08_safety.py` and report what happened.
3. Commit as you work through the tasks (no git history is included).
4. Replace the stand-in agent loop with your Topic 1 loop for the bonus.
5. Rewrite the reflection in your own words.

## Test output (offline)
```
$ pytest -v
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0 -- /usr/bin/python
rootdir: .
configfile: pytest.ini
testpaths: tests
plugins: platformdirs-4.13.0, anyio-4.16.0
collecting ... collected 22 items

tests/test_guardrails.py::test_retry_then_success_with_exponential_backoff PASSED [  4%]
tests/test_guardrails.py::test_retry_is_capped PASSED                    [  9%]
tests/test_guardrails.py::test_permanent_error_is_not_retried PASSED     [ 13%]
tests/test_guardrails.py::test_timeout_fires PASSED                      [ 18%]
tests/test_guardrails.py::test_budget_rejects_before_calling PASSED      [ 22%]
tests/test_guardrails.py::test_truncated_output_is_rejected PASSED       [ 27%]
tests/test_guardrails.py::test_key_shaped_strings_are_redacted PASSED    [ 31%]
tests/test_tasks.py::test_task1_success PASSED                           [ 36%]
tests/test_tasks.py::test_task1_failure_missing_key PASSED               [ 40%]
tests/test_tasks.py::test_task2_success_runs_tools_and_returns_results PASSED [ 45%]
tests/test_tasks.py::test_task2_failure_bad_call_returns_error[nope-args0] PASSED [ 50%]
tests/test_tasks.py::test_task2_failure_bad_call_returns_error[multiply-args1] PASSED [ 54%]
tests/test_tasks.py::test_task2_failure_step_limit PASSED                [ 59%]
tests/test_tasks.py::test_task3_success PASSED                           [ 63%]
tests/test_tasks.py::test_task3_failure_is_quarantined PASSED            [ 68%]
tests/test_tasks.py::test_task4_success PASSED                           [ 72%]
tests/test_tasks.py::test_task4_failure_not_an_image PASSED              [ 77%]
tests/test_tasks.py::test_task4_failure_total_mismatch PASSED            [ 81%]
tests/test_tasks.py::test_task5_success_not_blocked PASSED               [ 86%]
tests/test_tasks.py::test_task5_failure_blocked_does_not_crash[response0] PASSED [ 90%]
tests/test_tasks.py::test_task5_failure_blocked_does_not_crash[response1] PASSED [ 95%]
tests/test_tasks.py::test_agent_behaviour_follows_model_decision PASSED  [100%]

============================== 22 passed in 0.17s ==============================
exit code: 0
```

## Reflection
The most useful lesson from this project was that the model call is the small part. Each task needs only a few lines of SDK code, while most of the work goes into deciding what happens when the call is slow, fails, returns the wrong shape or is refused.

Putting every request through one GuardedModel class made the guardrails consistent. A budget check, a deadline, capped exponential backoff and a trace record apply to every task without being repeated. It also made testing easy, because a scripted client can replace the real one and raise a server error or stall on demand.

A response schema alone was not enough. The schema asks the model for a structure, but the program still has to verify it. Strict Pydantic validation catches missing or out-of-range fields, and the receipt check catches a reply that is well formed yet wrong, where item amounts do not add up to the total. Rejected output is quarantined so it can be inspected without reaching the caller.

Safety handling also has more than one path. A block can apply to the prompt, which leaves no candidates, or to the response, which shows in the finish reason. Code that reads response text directly can miss both cases.

The main weakness is evidence. The offline results show that the control flow works, but they say nothing about how Gemini actually behaves, how long calls take or what they cost. Live runs are needed for that, and a safety prompt may not be blocked at all. I would next use the API token counter for a tighter budget, add live integration tests that are skipped when no key exists, and measure extraction accuracy over a set of different receipts instead of one clean sample image.
