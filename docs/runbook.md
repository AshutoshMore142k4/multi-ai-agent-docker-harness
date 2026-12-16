# Runbook

Start with `GET /ready`, then the logs. Every run error shown to a user includes its run id; search the logs for `run_id`.

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Startup stops with `Configuration errors:` | A required variable is missing | The message lists each one; see `.env.example` |
| Startup hangs or times out | Postgres unreachable, often outbound port 5432 blocked | Check the network and `DATABASE_URL` |
| `/ready` shows `docker: false` | Docker daemon down or socket not accessible | Start Docker; on Linux check the group of `/var/run/docker.sock` |
| Every run fails with an internal error | Sandbox image missing, or the model call is rejected | `docker build -t forge-sandbox:latest -f backend/sandbox.Dockerfile backend`; check `forge_llm_errors_total` |
| `403` from the Neon AI Gateway | Plan does not include it, or no credits | Upgrade in Neon Billing, or use `OPENAI_API_KEY` |
| Login fails with `401` | Token from another project, or the UI origin is not allowed | Check `NEON_AUTH_BASE_URL`; `neon neon-auth domain add <origin>` |
| Downloads fail | Bucket missing, or browsers cannot reach the storage host | Create the bucket; set `FORGE_S3_PUBLIC_ENDPOINT` |
| Runs stay `queued` | All `FORGE_MAX_PARALLEL` slots busy | Wait, cancel runs, or raise the limit if the host has room |
| Runs end `budget_exceeded` | Task too large for the budget | Raise `FORGE_MAX_TOKENS` or `FORGE_MAX_SECONDS` |
| Leftover containers | The process was killed mid-run | Restart the API; it removes containers labelled `forge=1` |

## Before exposing it to other people

- Use login (never `FORGE_DEV_NO_AUTH`), HTTPS, and a specific `CORS_ORIGINS`.
- Keep `/metrics` private.
- Give the API its own host or VM: access to the Docker socket is root access.
- Set budgets and per-user limits for your spend, and a billing alert with your model provider.
- Back up Postgres and set a lifecycle rule to expire old workspace zips.
