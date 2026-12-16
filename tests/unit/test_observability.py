import json
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

import brain
from controller import router
from observability import install_http, metrics
from observability._logging import formatter


def _line(message, *args, **kwargs):
    record = logging.LogRecord("t", logging.ERROR, __file__, 1, message, args, kwargs.get("exc_info"))
    return json.loads(formatter().format(record))


def test_logs_are_json_and_redacted():
    key = "AKIA" + "Z" * 16
    try:
        raise RuntimeError(f"boom {key}")
    except RuntimeError as e:
        line = _line("using %s", key, exc_info=(type(e), e, e.__traceback__))
    assert line["level"] == "error" and "boom" in line["exception"]
    assert key not in json.dumps(line)


def client():
    app = FastAPI()
    install_http(app)
    app.include_router(router)
    return TestClient(app)


def test_metrics_use_route_templates_and_requests_get_an_id():
    c = client()
    first = c.get("/health", headers={"X-Request-ID": "abc-123"})
    assert first.headers["x-request-id"] == "abc-123"
    assert c.get("/health", headers={"X-Request-ID": "bad id\t"}).headers["x-request-id"] != "bad id"
    c.get("/projects/not-a-uuid")
    body = c.get("/metrics").text
    assert 'route="/projects/{project_id}"' in body and "not-a-uuid" not in body


def test_ready_reports_what_is_down(monkeypatch):
    def down():
        raise ConnectionError("nope")

    monkeypatch.setattr(brain._main.DB, "ping", down)
    monkeypatch.setattr(brain._main.sandboxes, "ping", lambda: None)
    response = client().get("/ready")
    assert response.status_code == 503 and response.json() == {"database": False, "docker": True}


def test_refused_commands_are_counted():
    from harness._execute_tools import execute

    before = metrics.BLOCKED.labels("command_policy")._value.get()
    assert "refused" in execute(None, "run_command", '{"command": "rm -rf /"}')
    assert metrics.BLOCKED.labels("command_policy")._value.get() == before + 1
