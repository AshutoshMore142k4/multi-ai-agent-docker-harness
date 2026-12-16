# Architecture

## Modules

| Folder | Owns | May import |
| --- | --- | --- |
| `controller/` | HTTP, request validation, JWT verification | `brain` |
| `brain/` | The life of one run: the only module that wires the others | everything below |
| `harness/` | Roles, tool loop, orchestrator, LLM client, tool schemas | `guardrails`, `observability` |
| `sandbox/` | Containers: limits, exec, files, export, cleanup | `config` |
| `DB/` | Migrations, queries, object storage | `config` |
| `guardrails/` | Secrets, command policy, untrusted-output wrapping, budgets | nothing |
| `observability/` | Logs, traces, metrics | `guardrails` (redaction) |

Files starting with `_` are private to their folder; import through `__init__.py`. The harness never imports the database: `brain` passes it an `on_step` callback.

## One run

```mermaid
sequenceDiagram
    participant U as UI
    participant A as API
    participant B as brain
    participant H as harness
    participant S as sandbox
    participant D as Postgres / S3
    U->>A: POST /projects
    A->>B: start_project (rate limits checked)
    B->>D: insert run (queued)
    A-->>U: id
    B->>S: create container
    B->>H: run_pipeline
    H->>H: planner
    loop until approved or out of revisions
        H->>S: coder tool calls
        H->>S: reviewer tool calls
        H->>D: save each step
    end
    B->>S: export zip, destroy
    B->>D: upload zip, final status
    U->>A: poll GET /projects/{id}
```

## Decisions and their limits

| Decision | Why | What it costs |
| --- | --- | --- |
| Runs are threads in the API process | No queue to operate | One API instance; a restart fails in-flight runs (marked `failed` at next start) |
| Docker containers, not microVMs | Runs anywhere Docker does | Weaker isolation: not for hostile tenants |
| The UI polls every 1.5 s (live query optional) | Works without extra services | Some delay and repeated requests |
| Roles share one tool loop | Little code, one place for budgets and checks | Roles differ only by prompt, tools and model |

To swap Docker for another sandbox, rewrite the private files in `sandbox/` and keep the `Sandbox` class. To swap the LLM provider, change `harness/_LLM_client.py`.
