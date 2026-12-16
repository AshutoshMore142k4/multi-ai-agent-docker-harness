"""Entry point: `uvicorn main:app --port 8000` from the backend/ folder."""
import os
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
from controller import router  # noqa: E402


@asynccontextmanager
async def lifespan(_app):
    DB.init_schema()
    DB.fail_stuck_projects()
    sandbox.cleanup_leftovers()
    yield


app = FastAPI(title="Forge", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
