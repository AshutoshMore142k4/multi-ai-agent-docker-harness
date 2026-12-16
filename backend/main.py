"""Entry point: `uvicorn main:app --port 8000` from the backend/ folder."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

# neon deploy / neon env pull write .env.local (or .env) in the project root. Load before other imports.
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / ".env.local")

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

import DB  # noqa: E402
import sandbox  # noqa: E402
from config import get_settings  # noqa: E402
from controller import router  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("forge")


@asynccontextmanager
async def lifespan(_app):
    problems = get_settings().problems()
    if problems:
        raise RuntimeError("Configuration errors:\n - " + "\n - ".join(problems))
    DB.init_schema()
    DB.fail_stuck_projects()
    try:
        sandbox.cleanup_leftovers()
    except Exception:  # Docker down: keep serving history and downloads; new runs will fail
        log.exception("could not reach Docker to clean up old sandboxes")
    yield


app = FastAPI(title="Forge", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins.split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(router)
