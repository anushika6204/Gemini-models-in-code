# Architecture

## Layers

```mermaid
flowchart TD
    CLI[main.py] --> T[step04-08 tasks, step09 agent]
    T --> G[step03 GuardedModel]
    G -->|live| S[google-genai Client] --> API[Gemini API]
    G -->|--offline / tests| F[step10 ScriptedClient]
    C[step01 config] --> CLI
    G --> TR[step02 Tracer] --> J[(traces/*.json)]
    T --> TR
    G --> Q[(quarantine/)]
```

## Modules (read in order)

| File | Responsibility |
|---|---|
| step01_config.py | Settings, env-only key, SDK client |
| step02_tracing.py | JSON traces with key redaction |
| step03_guardrails.py | Budget, deadline, retry, output checks, quarantine |
| step04_sdk_setup.py | Task 1 |
| step05_function_calling.py | Task 2: declarations and hop loop |
| step06_response_schema.py | Task 3: schema plus independent validation |
| step07_multimodal.py | Task 4: image checks and receipt extraction |
| step08_safety.py | Task 5: safety settings and block handling |
| step09_agent.py | Stretch: model chooses the route |
| step10_offline.py | Hand-written responses for tests and demos |
| main.py | Command line entry point |

## Function calling sequence

```mermaid
sequenceDiagram
    participant A as Tool loop
    participant G as GuardedModel
    participant M as Gemini
    participant T as Local tool
    loop at most max_hops
        A->>G: contents + declarations
        G->>M: generate_content
        M-->>G: function_call or text
        G-->>A: response
        A->>T: validated arguments
        T-->>A: result or error
    end
```

## Design decisions

- **One gateway.** Every model call goes through `GuardedModel`, so no task can skip a limit.
- **Retries are owned here.** SDK retry is set to one attempt to avoid multiplied retries.
- **Two timeouts.** An HTTP timeout plus a hard thread deadline. An abandoned thread may finish in the background.
- **Validate twice.** The API is given a schema and Pydantic checks the reply strictly. Receipt totals must also add up.
- **Errors return to the model.** Bad tool arguments become a tool error, not a crash.
- **Injectable client.** Tests use the same code path as live runs, with a scripted client.

## Trust boundaries

Model output, tool arguments and image contents are untrusted. Tools are a fixed allow-list with no file, shell or network access. The API key is read only in `step01_config.py`.

## Limitations

- Token budget uses a local estimate before the call and reported usage after it. It can overshoot.
- Failed or timed-out attempts are not added to the token total.
- Offline runs prove control flow, not Gemini behaviour, latency or cost.
