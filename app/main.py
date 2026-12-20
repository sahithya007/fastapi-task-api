"""Application entry point: builds the FastAPI app and mounts routers.

Run locally with::

    uvicorn app.main:app --reload
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import init_db
from app.routers import auth, tasks


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    # Create the SQLite tables on startup (no-op if they already exist).
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    description=(
        "A task-management REST API with JWT authentication. "
        "Register, log in, then manage your own tasks."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(tasks.router)


@app.get("/", tags=["health"])
def health() -> dict[str, str]:
    """Health check: confirms the API is up."""
    return {"status": "ok", "service": settings.app_name}
