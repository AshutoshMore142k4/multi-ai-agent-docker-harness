"""Request ids, access logs, HTTP metrics and the /metrics endpoint."""
import logging
import re
import time
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from . import _metrics

log = logging.getLogger("forge.http")
_SAFE_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_QUIET = {"/health", "/ready", "/metrics"}  # probed constantly


def install_http(app: FastAPI) -> None:
    @app.middleware("http")
    async def observe(request: Request, call_next):
        request_id = request.headers.get("x-request-id", "")
        if not _SAFE_ID.fullmatch(request_id):  # it goes into logs, so no arbitrary text
            request_id = uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        start, status = time.perf_counter(), 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            matched = request.scope.get("route")
            route = getattr(matched, "path", "unmatched")  # the template, not the raw path
            seconds = time.perf_counter() - start
            _metrics.HTTP_REQUESTS.labels(request.method, route, str(status)).inc()
            _metrics.HTTP_SECONDS.labels(route).observe(seconds)
            if route not in _QUIET:
                log.info("%s %s %s %.0fms", request.method, route, status, seconds * 1000)

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
