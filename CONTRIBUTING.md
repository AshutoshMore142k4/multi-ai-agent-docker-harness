# Contributing

Thanks for helping. Small, focused pull requests are the easiest to review.

## Setup

```bash
uv sync
npm install
docker build -t forge-sandbox:latest -f backend/sandbox.Dockerfile backend
```

## Before you open a pull request

```bash
uv run ruff check . && uv run mypy && uv run pytest
uv run pytest -m docker     # if you touched sandbox/ or evals/
npm run build               # if you touched the frontend or the function
```

## Conventions

- Files starting with `_` are private to their folder.
- Only `brain/` wires modules together; only `harness/_LLM_client.py` knows the provider.
- A schema change is a new file in `backend/DB/migrations/`. Never edit an applied one.
- A new guardrail needs a case that it stops and a case that it allows.
- Never log prompts, file contents, command output or credentials.
- Commit messages follow `type: summary` (`feat`, `fix`, `docs`, `ci`, `test`).

Good first areas: more eval tasks, another sandbox backend, a job queue so the API can run as more than one instance.
