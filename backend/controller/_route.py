"""HTTP only: parse the request, call brain, shape the response. No Docker, no SQL here."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator

import brain
from guardrails import find_secret
from observability import metrics

from ._auth import current_user

router = APIRouter()


class NewProject(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)

    @field_validator("prompt")
    @classmethod
    def clean(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("prompt is empty")
        if any(ord(c) < 32 and c not in "\n\r\t" for c in value):
            raise ValueError("prompt contains control characters")
        found = find_secret(value)
        if found:
            metrics.BLOCKED.labels("secret_in_prompt").inc()
            raise ValueError(f"prompt looks like it contains a credential ({found}); remove it")
        return value


@router.get("/health")  # is the process alive
def health():
    return {"ok": True}


@router.get("/ready")  # can it do work
def ready(response: Response):
    checks = brain.readiness()
    if not all(checks.values()):
        response.status_code = 503
    return checks


@router.post("/projects")  # slice A: run a task
def create_project(body: NewProject, user: str = Depends(current_user)):
    try:
        return {"id": brain.start_project(user, body.prompt)}
    except brain.RateLimited as e:
        metrics.BLOCKED.labels("rate_limit").inc()
        raise HTTPException(429, str(e)) from e


@router.get("/projects")
def list_projects(user: str = Depends(current_user)):
    return brain.list_projects(user)


@router.get("/projects/{project_id}")  # slice B: check a run
def get_project(project_id: UUID, user: str = Depends(current_user)):
    project = brain.get_project(user, str(project_id))
    if not project:
        raise HTTPException(404, "not found")
    return project


@router.get("/projects/{project_id}/download")  # slice C: download files
def download(project_id: UUID, user: str = Depends(current_user)):
    url = brain.get_download_url(user, str(project_id))
    if not url:
        raise HTTPException(404, "no files yet")
    return {"url": url}


@router.post("/projects/{project_id}/cancel", status_code=202)
def cancel(project_id: UUID, user: str = Depends(current_user)):
    result = brain.cancel_project(user, str(project_id))
    if result is None:
        raise HTTPException(404, "not found")
    if not result:
        raise HTTPException(409, "the run has already finished")
    return {"cancelling": True}
