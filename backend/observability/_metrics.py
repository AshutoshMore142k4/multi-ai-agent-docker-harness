"""Prometheus metrics. Labels are small fixed sets: never user ids or prompts."""
from prometheus_client import Counter, Gauge, Histogram

_SECONDS = (0.1, 0.5, 1, 2.5, 5, 10, 30, 60, 120, 300, 900)

RUNS = Counter("forge_runs_total", "Finished runs", ["status"])
RUN_SECONDS = Histogram("forge_run_duration_seconds", "Run duration", buckets=_SECONDS)
ACTIVE_SANDBOXES = Gauge("forge_active_sandboxes", "Sandboxes running now")
LLM_SECONDS = Histogram("forge_llm_request_seconds", "Model call latency", ["model"], buckets=_SECONDS)
LLM_TOKENS = Counter("forge_llm_tokens_total", "Tokens used", ["model", "kind"])
LLM_ERRORS = Counter("forge_llm_errors_total", "Failed model calls", ["model", "error"])
TOOL_CALLS = Counter("forge_tool_calls_total", "Tool calls", ["tool", "outcome"])
BLOCKED = Counter("forge_guardrail_blocks_total", "Requests or actions a guardrail stopped", ["rule"])
HTTP_REQUESTS = Counter("forge_http_requests_total", "HTTP requests", ["method", "route", "status"])
HTTP_SECONDS = Histogram("forge_http_request_seconds", "HTTP latency", ["route"], buckets=_SECONDS)
