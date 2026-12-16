# Forge

**A self-hosted multi-agent coding system: a planner, a coder and a reviewer build and check code inside a locked-down Docker sandbox.**

[![CI](https://github.com/AshutoshMore142k4/multi-ai-agent-docker-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/AshutoshMore142k4/multi-ai-agent-docker-harness/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![Node 20+](https://img.shields.io/badge/node-20%2B-green)
![Status: early](https://img.shields.io/badge/status-early-orange)

Type a task in a chat box. The backend starts a throwaway container with no network. A planner turns the task into steps and acceptance checks, a coder writes and runs the code, and a reviewer verifies it and can send it back. Every step is saved to Postgres, the workspace is zipped to object storage, and the container is destroyed.

> **Project status: early.** Everything below is implemented and tested with a scripted model. **It has not yet been benchmarked with a real model**, part by part; the [roadmap](#roadmap) shows what is done. Do not expose this to untrusted users yet.

## Try it in one command

With Docker and no accounts at all:

```bash
git clone https://github.com/AshutoshMore142k4/multi-ai-agent-docker-harness.git
cd multi-ai-agent-docker-harness
docker compose -f docker-compose.yml -f docker-compose.demo.yml up --build
```

Open http://localhost:5173. Demo mode replays a scripted FizzBuzz session, with real containers running real commands. For a real model, put `OPENAI_API_KEY` (or the Neon AI Gateway variables) in `.env` and run `docker compose up --build`.

This stack is single-user with no login and listens on `127.0.0.1` only. The API container uses the host's Docker socket, so treat it as having full access to your machine.

## Screenshots

<p align="center">
  <img src="docs/screenshots/dark.png" width="760" alt="A finished run in dark mode: the planner's steps and acceptance checks, the coder's tool calls with real command output, the reviewer asking for a missing test, then approval">
</p>

<p align="center">
  <img src="docs/screenshots/home.png" width="760" alt="The task form with example prompts">
</p>

<details>
<summary>The whole run, from plan to download</summary>
<p align="center">
  <img src="docs/screenshots/run.png" width="760" alt="Full run view ending with the reviewer's approval, the summary and a download button">
</p>
</details>

<sub>Captured by the <a href=".github/workflows/screenshots.yml">Screenshots workflow</a> from the running app with real Docker containers. The model replies are scripted (<a href="tests/mock_neon.py">tests/mock_neon.py</a>), so these show how the system behaves, not how good any model is.</sub>

## Features

- **Sandboxed execution**: non-root user, 512 MB memory, 1 CPU, 128 processes, no network, all Linux capabilities dropped, `no-new-privileges`.
- **Three agents, one small loop**: a planner (no tools), a coder (`list_files`, `read_file`, `write_file`, `run_command`) and a reviewer (no `write_file`) with a bounded number of revision rounds. A model per role if you want.
- **Cancel** a run from the UI or API.
- **One file per provider concern**: Neon AI Gateway or plain OpenAI, chosen by environment variables.
- **Login and isolation**: Neon Auth JWTs verified against the branch JWKS; other users get `404`.
- **Validated input**: typed settings checked at startup, strict schemas for every tool call, bounded prompt and file sizes.
- **Bounded resources**: command output and workspace export are capped, files are limited to 100 MB, LLM calls have a timeout and retry limit.
- **Guardrails**: credentials are rejected in prompts and redacted from everything saved or sent back to the model, obviously destructive commands are refused, tool output is marked as untrusted data.
- **Budgets and limits**: tokens, steps and wall clock per run; concurrent and hourly runs per user.
- **Observability**: JSON logs with request, run and trace ids, OpenTelemetry traces, Prometheus metrics, and a ready-made Grafana dashboard with alerts.
- **Evals**: ten coding tasks graded by hidden tests inside the sandbox, plus guardrail cases.
- **Full step log**, stored in Postgres and optionally streamed live over Neon Realtime.
- **Downloadable results** as a zip through a short-lived signed URL.
- **Parallel runs** with a configurable cap, and cleanup of leftover containers after a crash.

## Architecture

```mermaid
flowchart LR
    UI[React UI] -->|REST + JWT| API[FastAPI controller]
    API --> Brain[brain: run one project]
    Brain --> Harness[harness: orchestrator]
    Harness -->|chat completions| LLM[(AI Gateway or OpenAI)]
    Harness -->|validated tool calls| Sandbox[Docker sandbox]
    Brain --> DB[(Postgres)]
    Brain --> S3[(S3 object storage)]
    DB -.live query.-> Fn[Neon Function] -.-> UI
```

### The pipeline

```mermaid
flowchart LR
    T([Task]) --> P[Planner: steps and acceptance checks]
    P --> C[Coder: writes and runs code]
    C --> R{Reviewer: verifies}
    R -->|approve| D([done])
    R -->|revise, up to 2 times| C
    R -->|still not approved| N([needs_review])
```

Planner and reviewer replies are validated against a schema, with one repair attempt. An invalid plan falls back to the task itself; an invalid verdict ends the run as `needs_review`, never as `done`.

| Status | Meaning |
| --- | --- |
| `done` | The reviewer approved |
| `needs_review` | Finished, but not approved |
| `failed` | Internal error or step limit |
| `budget_exceeded` | Token or time budget used up |
| `cancelled` | Stopped by the user |

```
backend/
  main.py            entry point
  config.py          every setting, typed and validated
  brain/             runs one project start to finish (the only module that wires the others)
  controller/        HTTP routes and JWT verification
  DB/                Postgres migrations and queries, object storage
  harness/           orchestrator, roles, tool loop, LLM client, tool schemas
  sandbox/           container limits, exec, file transfer, cleanup
  guardrails/        secret redaction, command policy, budgets
  observability/     JSON logs, traces, metrics
  sandbox.Dockerfile image every run starts from
frontend/            Vite + React UI
functions/live/      Neon Function that seals the realtime step-log query
tests/               unit, container and end-to-end tests, local stand-ins
deploy/observability Prometheus, Jaeger and Grafana
evals/               coding tasks, graders and guardrail cases
```

**Module rule:** files starting with `_` are private to their folder. Other folders import only from that folder's `__init__.py`, so the sandbox or the LLM provider can be replaced without touching the rest.

## Run it for development

**Requirements:** Python 3.12, [uv](https://docs.astral.sh/uv/), Node 20+, Docker, and a [Neon](https://neon.com) project (or your own Postgres and S3-compatible storage).

```bash
cp .env.example .env        # fill in the values

docker build -t forge-sandbox:latest -f backend/sandbox.Dockerfile backend
uv sync
npm install

cd backend && uv run uvicorn main:app --port 8000   # terminal 1
npm run dev                                    # terminal 2, open http://localhost:5173
```

For local hacking without login, set `FORGE_DEV_NO_AUTH=1` and leave `NEON_AUTH_BASE_URL` empty.

### Provisioning on Neon

Object Storage, Functions, AI Gateway and Realtime are only available in some regions (`aws-us-east-1`, `aws-us-east-2`, `aws-eu-central-1`, `aws-ap-southeast-1`).

```bash
npm i -g neon@latest
cp neon.ts neon.forge.ts                 # init may rewrite neon.ts
neon init -y --org-id <your-org-id> --project-id <your-project-id> \
  --branch production --services postgres,auth,ai-gateway,object-storage,functions,realtime
cp neon.forge.ts neon.ts
neon deploy                              # provisions services, writes .env.local
neon deploy --env .env.local             # second pass gives the function its realtime secret
neon neon-auth domain add http://localhost:5173
```

The AI Gateway needs a Neon plan that includes it, with credits; otherwise every model call returns `403`. You can use `OPENAI_API_KEY` instead.

## Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `DATABASE_URL` | Postgres connection | required |
| `NEON_AUTH_BASE_URL` | Login; the JWKS URL is derived from it | required unless dev mode |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION` | Object storage | required |
| `S3_BUCKET` / `FORGE_BUCKET` | Bucket for workspace zips | `workspaces` |
| `FORGE_S3_PUBLIC_ENDPOINT` | Storage address browsers use, if different | the endpoint above |
| `NEON_AI_GATEWAY_BASE_URL`, `NEON_AI_GATEWAY_TOKEN` | LLM through Neon | unset |
| `OPENAI_API_KEY` | LLM through OpenAI when the gateway is unset | unset |
| `FORGE_MODEL` | Model name | `gpt-oss-120b` (gateway), `gpt-5-mini` (OpenAI) |
| `FORGE_MAX_PARALLEL` | Sandboxes running at once | `3` |
| `FORGE_MAX_STEPS` | Model turns per coder pass (reviewer: 10) | `25` |
| `FORGE_PLANNER_MODEL`, `FORGE_CODER_MODEL`, `FORGE_REVIEWER_MODEL` | Model per role | `FORGE_MODEL` |
| `FORGE_MAX_REVISIONS` | Times the reviewer may send work back | `2` |
| `FORGE_MAX_TOKENS`, `FORGE_MAX_SECONDS` | Budget per run | `200000`, `900` |
| `FORGE_MAX_ACTIVE_RUNS`, `FORGE_MAX_RUNS_PER_HOUR` | Limits per user | `2`, `20` |
| `FORGE_LLM_TIMEOUT`, `FORGE_LLM_RETRIES` | Per-call timeout (seconds) and retries | `120`, `2` |
| `SANDBOX_IMAGE` | Sandbox image | `forge-sandbox:latest` |
| `CORS_ORIGINS`, `APP_ORIGIN` | Allowed UI origins | `http://localhost:5173` |
| `FORGE_DEV_NO_AUTH` | `1` skips login, local only | unset |
| `FORGE_LOG_LEVEL` | Log level | `INFO` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Where to send traces, e.g. `http://localhost:4318` | unset |

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Is the process alive |
| `GET` | `/ready` | Are the database and Docker reachable (`503` if not) |
| `GET` | `/metrics` | Prometheus metrics (no login: keep it private) |
| `POST` | `/projects` | Start a run: `{"prompt": "..."}` |
| `GET` | `/projects` | Your recent runs |
| `GET` | `/projects/{id}` | Status, steps, tokens and answer |
| `POST` | `/projects/{id}/cancel` | Stop before the next model or tool call |
| `GET` | `/projects/{id}/download` | Signed URL for the workspace zip |

## Observability

```bash
docker compose -f deploy/observability/docker-compose.yml up -d
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 uv run uvicorn main:app --port 8000 --host 0.0.0.0   # from backend/
```

| Tool | URL | Shows |
| --- | --- | --- |
| Grafana | http://localhost:3000 | Runs by status, duration, tokens, model latency and errors, tool calls, guardrail blocks |
| Jaeger | http://localhost:16686 | One trace per run: `run` → `agent planner / coder / reviewer` → `chat <model>` and `execute_tool <name>` |
| Prometheus | http://localhost:9090 | Raw metrics and the alert rules in `deploy/observability/alerts.yml` |

`--host 0.0.0.0` lets the Prometheus container scrape the API on Linux; only do this behind a firewall.

Logs are one JSON object per line. Each request gets an `X-Request-ID`, each run line carries its `run_id` and `trace_id`, and a run's `trace_id` is returned by the API so you can jump from a run to its trace. Prompts, file contents and command output are never put in logs or traces.

## Testing

```bash
uv run ruff check . && uv run mypy    # lint and types
uv run pytest                         # unit tests, no services needed
uv run pytest -m docker               # real containers (needs the sandbox image)
```

CI runs all of the above plus an end-to-end run of all three agents with real containers, Postgres, an S3 mock and `tests/mock_neon.py` (a scripted model and fake login), a frontend build, a secret scan and CodeQL. The scripted model tests the plumbing only; it says nothing about model quality.

## Evals

```bash
uv run python -m evals.run                      # guardrail cases, then every coding task (needs Docker and a model)
uv run python -m evals.run --guardrails-only    # no model or Docker needed
uv run python -m evals.run --tasks roman lru_cache --min-pass-rate 1
```

Each task runs the full planner → coder → reviewer pipeline, then a **hidden test** the agents never saw is run inside the sandbox. No model judges another model. CI checks every grader against a reference solution and against an empty workspace, so a broken test cannot silently score a model wrong.

The report (`evals/results/latest.md`) lists pass or fail, final status, revisions, tool calls, tokens and time per task. A run stops at 1,000,000 tokens. The command exits non-zero below `--min-pass-rate` (default 0.8) or if any guardrail case fails.

**Results:** none published yet. The guardrail cases pass 18/18; the coding tasks have not been run against a real model. To run them in GitHub Actions, add the model secrets and start the [Evals workflow](.github/workflows/evals.yml).

## Security model

The **container is the security boundary**. Model-written code runs only inside it, with no network and no capabilities. Paths are confined to `/workspace`, and every database read is filtered by the authenticated user.

| Layer | What it does | What it does not do |
| --- | --- | --- |
| Container | No network, no capabilities, resource limits | Not a microVM: kernel bugs are shared with the host |
| Command policy | Refuses a short list of destructive commands early | Shell can be obfuscated; it is not a security control |
| Redaction | Removes recognisable credential formats | Cannot spot an arbitrary password |
| Budgets and rate limits | Bound cost per run and per user | Token use is counted after each call, so one call can overshoot |

Total disk use of a workspace is not capped (single files are). A Docker container is also a weaker boundary than a microVM; do not run this for hostile tenants.

Database migrations in `backend/DB/migrations/` are applied at startup. Runs live inside the API process, so run **one API instance**.

## Roadmap

- [x] Agent loop, Docker sandbox, step log, downloads, login
- [x] CI, lockfile, linting, unit tests
- [x] Typed config, input validation, sandbox hardening
- [x] Guardrails: secret redaction, tool policy, token and time budgets, rate limits
- [x] Multi-agent pipeline: planner, coder, reviewer
- [x] Observability: structured logs, OpenTelemetry traces, Prometheus metrics, Grafana
- [x] Evals with hidden tests
- [ ] Published results for real models
- [x] Docker Compose, operations docs, contributor guide
- [ ] Job queue so the API can run as more than one instance
- [ ] MicroVM or remote sandbox backend

## Documentation

| | |
| --- | --- |
| [Architecture](docs/architecture.md) | Modules, one run end to end, design trade-offs |
| [Guardrails](docs/guardrails.md) | Every limit and check, and what each does not cover |
| [Observability](docs/observability.md) | Log fields, trace tree, metrics, alerts |
| [Evals](docs/evals.md) | What is measured and how to add a task |
| [Runbook](docs/runbook.md) | Symptoms and fixes, checklist before going public |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), the [code of conduct](CODE_OF_CONDUCT.md) and the [security policy](SECURITY.md).

## License

[MIT](LICENSE)
