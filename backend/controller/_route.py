"""HTTP only: parse the request, call brain, shape the response. No Docker, no SQL here."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import brain

from ._auth import current_user

router = APIRouter()


class NewProject(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)


@router.get("/health")
def health():
    return {"ok": True}


@router.post("/projects")  # slice A: run a task
def create_project(body: NewProject, user: str = Depends(current_user)):
    return {"id": brain.start_project(user, body.prompt)}


@router.get("/projects")
def list_projects(user: str = Depends(current_user)):
    return brain.list_projects(user)


@router.get("/projects/{project_id}")  # slice B: check a run
def get_project(project_id: str, user: str = Depends(current_user)):
    project = brain.get_project(user, project_id)
    if not project:
        raise HTTPException(404, "not found")
    return project


@router.get("/projects/{project_id}/download")  # slice C: download files
def download(project_id: str, user: str = Depends(current_user)):
    url = brain.get_download_url(user, project_id)
    if not url:
        raise HTTPException(404, "no files yet")
    return {"url": url}
