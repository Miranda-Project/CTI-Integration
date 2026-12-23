from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from routers.api.events import router as api_events_router
from routers.api.feeds import router as api_feeds_router
from routers.api.health import router as api_health_router
from routers.api.imports import router as api_imports_router
from routers.api.jobs import router as api_jobs_router

from routers.ui.home import router as ui_home_router
from routers.ui.feeds import router as ui_feeds_router
from routers.ui.events import router as ui_events_router

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI()

# UI routers
app.include_router(ui_home_router)
app.include_router(ui_feeds_router)
app.include_router(ui_events_router)

# API routers
app.include_router(api_feeds_router, prefix="/feeds", tags=["feeds"])
app.include_router(api_events_router, prefix="/events", tags=["events"])
app.include_router(api_imports_router, prefix="/events", tags=["imports"])
app.include_router(api_jobs_router, prefix="/jobs", tags=["jobs"])
app.include_router(api_health_router, tags=["health"])

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
