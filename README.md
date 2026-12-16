# Forge

**A self-hosted AI coding agent that writes and runs code inside a locked-down Docker sandbox.**

[![CI](https://github.com/AshutoshMore142k4/multi-ai-agent-docker-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/AshutoshMore142k4/multi-ai-agent-docker-harness/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![Node 20+](https://img.shields.io/badge/node-20%2B-green)
![Status: early](https://img.shields.io/badge/status-early-orange)

Type a task in a chat box. The backend starts a throwaway container with no network, an LLM loop writes and runs code in it, every step is saved to Postgres, the workspace is zipped to object storage, and the container is destroyed.

> **Project status: early.** The single-agent core below is implemented. The multi-agent pipeline, guardrails, observability and evals are being built in the open, part by part; the [roadmap](#roadmap) shows what is done. Do not expose this to untrusted users yet.

## Features

- **Sandboxed execution**: non-root user, 512 MB memory, 1 CPU, 128 processes, no network, all Linux capabilities dropped, `no-new-privileges`.
- **Small, readable agent loop** with four tools: `list_files`, `read_file`, `write_file`, `run_command`.
- **One file per provider concern**: Neon AI Gateway or plain OpenAI, chosen by environment variables.
- **Login and isolation**: Neon Auth JWTs verified against the branch JWKS; other users get `404`.
- **Validated input**: typed settings checked at startup, strict schemas for every tool call, bounded prompt and file sizes.
- **Bounded resources**: command output and workspace export are capped, files are limited to 100 MB, LLM calls have a timeout and retry limit.
- **Guardrails**: credentials are rejected in prompts and redacted from everything saved or sent back to the model, obviously destructive commands are refused, tool output is marked as untrusted data.
- **Budgets and limits**: tokens, steps and wall clock per run; concurrent and hourly runs per user.
- **Full step log**, stored in Postgres and optionally streamed live over Neon Realtime.
- **Downloadable results** as a zip through a short-lived signed URL.
- **Parallel runs** with a configurable cap, and cleanup of leftover containers after a crash.

## Architecture

```mermaid
flowchart LR
    UI[React UI] -->|REST + JWT| API[FastAPI controller]
    API --> Brain[brain: run one project]
    Brain --> Harness[harness: agent loop]
    Harness -->|chat completions| LLM[(AI Gateway or OpenAI)]
    Harness -->|tool calls| Sandbox[Docker sandbox]
    Brain --> DB[(Postgres)]
    Brain --> S3[(S3 object storage)]
    DB -.live query.-> Fn[Neon Function] -.-> UI
```

```
backend/
  main.py            entry point
  config.py          every setting, typed and validated
  brain/             runs one project start to finish (the only module that wires the others)
  controller/        HTTP routes and JWT verification
  DB/                Postgres tables and object storage
  harness/           agent loop, LLM client, tool schemas, tool execution
  sandbox/           container limits, exec, file transfer, cleanup
  guardrails/        secret redaction, command policy, budgets
  sandbox.Dockerfile image every run starts from
frontend/            Vite + React UI
functions/live/      Neon Function that seals the realtime step-log query
tests/               local stand-ins and an end-to-end script
```

**Module rule:** files starting with `_` are private to their folder. Other folders import only from that folder's `__init__.py`, so the sandbox or the LLM provider can be replaced without touching the rest.

## Quickstart

**Requirements:** Python 3.12, [uv](https://docs.astral.sh/uv/), Node 20+, Docker, and a [Neon](https://neon.com) project (or your own Postgres and S3-compatible storage).

```bash
git clone https://github.com/AshutoshMore142k4/multi-ai-agent-docker-harness.git
cd multi-ai-agent-docker-harness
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
| `NEON_AI_GATEWAY_BASE_URL`, `NEON_AI_GATEWAY_TOKEN` | LLM through Neon | unset |
| `OPENAI_API_KEY` | LLM through OpenAI when the gateway is unset | unset |
| `FORGE_MODEL` | Model name | `gpt-oss-120b` (gateway), `gpt-5-mini` (OpenAI) |
| `FORGE_MAX_PARALLEL` | Sandboxes running at once | `3` |
| `FORGE_MAX_STEPS` | Model turns per run | `25` |
| `FORGE_MAX_TOKENS`, `FORGE_MAX_SECONDS` | Budget per run | `200000`, `900` |
| `FORGE_MAX_ACTIVE_RUNS`, `FORGE_MAX_RUNS_PER_HOUR` | Limits per user | `2`, `20` |
| `FORGE_LLM_TIMEOUT`, `FORGE_LLM_RETRIES` | Per-call timeout (seconds) and retries | `120`, `2` |
| `SANDBOX_IMAGE` | Sandbox image | `forge-sandbox:latest` |
| `CORS_ORIGINS`, `APP_ORIGIN` | Allowed UI origins | `http://localhost:5173` |
| `FORGE_DEV_NO_AUTH` | `1` skips login, local only | unset |

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Liveness check |
| `POST` | `/projects` | Start a run: `{"prompt": "..."}` |
| `GET` | `/projects` | Your recent runs |
| `GET` | `/projects/{id}` | Status, steps and answer |
| `GET` | `/projects/{id}/download` | Signed URL for the workspace zip |

## Testing

```bash
uv run ruff check . && uv run mypy    # lint and types
uv run pytest                         # unit tests, no services needed
uv run pytest -m docker               # real containers (needs the sandbox image)
```

CI runs all of the above plus an end-to-end run against Postgres, an S3 mock and `tests/mock_neon.py` (a scripted model and fake login), a frontend build, a secret scan and CodeQL. The scripted model tests the plumbing only; it says nothing about model quality.

## Security model

The **container is the security boundary**. Model-written code runs only inside it, with no network and no capabilities. Paths are confined to `/workspace`, and every database read is filtered by the authenticated user.

| Layer | What it does | What it does not do |
| --- | --- | --- |
| Container | No network, no capabilities, resource limits | Not a microVM: kernel bugs are shared with the host |
| Command policy | Refuses a short list of destructive commands early | Shell can be obfuscated; it is not a security control |
| Redaction | Removes recognisable credential formats | Cannot spot an arbitrary password |
| Budgets and rate limits | Bound cost per run and per user | Token use is counted after each call, so one call can overshoot |

Total disk use of a workspace is not capped (single files are). A Docker container is also a weaker boundary than a microVM; do not run this for hostile tenants.

## Roadmap

- [x] Single-agent loop, Docker sandbox, step log, downloads, login
- [x] CI, lockfile, linting, unit tests
- [x] Typed config, input validation, sandbox hardening
- [x] Guardrails: secret redaction, tool policy, token and time budgets, rate limits
- [ ] Multi-agent pipeline: planner, coder, reviewer
- [ ] Observability: structured logs, OpenTelemetry traces, Prometheus metrics, Grafana
- [ ] Evals with hidden tests and published results
- [ ] Docker Compose, operations docs, contributor guide

## License

[MIT](LICENSE)
