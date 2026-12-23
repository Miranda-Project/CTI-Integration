"""UI route for rendering the main dashboard page."""

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[2] / "templates")


@router.get("/", include_in_schema=False)
def ui_home(request: Request):
    """Render the main dashboard page."""
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"request": request},
    )
