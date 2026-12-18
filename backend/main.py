from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from .data import load
from .metrics import Dashboard, dashboard

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "service-usage.json"


def _ensure_dataset():
    if not hasattr(app.state, "dataset"):
        try:
            app.state.dataset = load(SOURCE)
        except (OSError, ValueError, RecursionError):
            # Keep the shell reachable so the reviewer can see the failure.
            app.state.dataset = None
    return app.state.dataset


@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_dataset()
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/api/dashboard")
def overview(service: str | None = Query(None, min_length=1, max_length=100)) -> Dashboard:
    data = _ensure_dataset()
    if data is None:
        raise HTTPException(503, "Usage data unavailable. Check the dataset and restart the server.")
    if service is not None:
        service = service.strip().casefold()
        if not service:
            raise HTTPException(422, "Select a service.")
        if service not in data.services:
            raise HTTPException(404, "Unknown service.")
    return dashboard(data, service)


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
