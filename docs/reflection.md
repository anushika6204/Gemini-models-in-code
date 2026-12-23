The most useful lesson from this project was that the model call is the small part. Each task needs only a few lines of SDK code, while most of the work goes into deciding what happens when the call is slow, fails, returns the wrong shape or is refused.

Putting every request through one GuardedModel class made the guardrails consistent. A budget check, a deadline, capped exponential backoff and a trace record apply to every task without being repeated. It also made testing easy, because a scripted client can replace the real one and raise a server error or stall on demand.

A response schema alone was not enough. The schema asks the model for a structure, but the program still has to verify it. Strict Pydantic validation catches missing or out-of-range fields, and the receipt check catches a reply that is well formed yet wrong, where item amounts do not add up to the total. Rejected output is quarantined so it can be inspected without reaching the caller.

Safety handling also has more than one path. A block can apply to the prompt, which leaves no candidates, or to the response, which shows in the finish reason. Code that reads response text directly can miss both cases.

The main weakness is evidence. The offline results show that the control flow works, but they say nothing about how Gemini actually behaves, how long calls take or what they cost. Live runs are needed for that, and a safety prompt may not be blocked at all. I would next use the API token counter for a tighter budget, add live integration tests that are skipped when no key exists, and measure extraction accuracy over a set of different receipts instead of one clean sample image.
