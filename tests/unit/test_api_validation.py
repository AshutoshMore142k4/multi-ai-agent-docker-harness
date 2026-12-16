import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import brain
from controller import router


@pytest.fixture
def client(monkeypatch):
    for var in ("NEON_AUTH_BASE_URL", "NEON_AUTH_JWKS_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("FORGE_DEV_NO_AUTH", "1")
    monkeypatch.setattr(brain, "start_project", lambda user, prompt: prompt)
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


@pytest.mark.parametrize("prompt", ["", "   ", "a\u0000b", "x" * 4001])
def test_bad_prompts_are_rejected(client, prompt):
    assert client.post("/projects", json={"prompt": prompt}).status_code == 422


def test_prompt_is_trimmed(client):
    assert client.post("/projects", json={"prompt": "  hi\nthere  "}).json() == {"id": "hi\nthere"}


@pytest.mark.parametrize("path", ["/projects/nope", "/projects/nope/download"])
def test_non_uuid_id_is_rejected_before_the_database(client, path):
    assert client.get(path).status_code == 422
