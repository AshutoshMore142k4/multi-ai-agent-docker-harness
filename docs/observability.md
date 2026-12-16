# Observability

## Logs

One JSON object per line on stderr, with `timestamp`, `level`, `logger`, `event`, and where relevant `request_id`, `run_id`, `trace_id`, `span_id`. Known credential formats are redacted, tracebacks included. Prompts, file contents and command output are not logged.

## Traces

```
run
├── agent planner ── chat <model>
├── agent coder ──── chat <model>, execute_tool <name>, ...
└── agent reviewer ─ chat <model>, execute_tool <name>, ...
```

Attributes follow the OpenTelemetry GenAI names (`gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.tool.name`). Only the exception type is recorded on errors. Export is off until `OTEL_EXPORTER_OTLP_ENDPOINT` is set.

## Metrics (`GET /metrics`)

| Metric | Labels |
| --- | --- |
| `forge_runs_total` | `status` |
| `forge_run_duration_seconds` | |
| `forge_active_sandboxes` | |
| `forge_llm_request_seconds` | `model` |
| `forge_llm_tokens_total` | `model`, `kind` |
| `forge_llm_errors_total` | `model`, `error` |
| `forge_tool_calls_total` | `tool`, `outcome` |
| `forge_guardrail_blocks_total` | `rule` |
| `forge_http_requests_total` | `method`, `route`, `status` |
| `forge_http_request_seconds` | `route` |

The endpoint has no login. Keep it on a private network.

## Dashboard and alerts

`deploy/observability/docker-compose.yml` starts Prometheus (with `alerts.yml`), Jaeger and Grafana with the Forge dashboard already provisioned. Alerts are evaluated by Prometheus; add an Alertmanager to be notified. Traces are viewed in the Jaeger UI.
