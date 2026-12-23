"""UI routes for rendering feed tables and handling feed form actions."""

from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.templating import Jinja2Templates

from services.feed_service import (
    create_feed_or_raise,
    disable_feed_or_raise,
    enable_feed_or_raise,
    fetch_feed_or_raise,
    list_all_feeds,
)

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[2] / "templates")


@router.get("/ui/feeds", include_in_schema=False)
def ui_feeds_partial(request: Request):
    """Render feeds partial for the dashboard."""
    raw = list_all_feeds() or []
    feeds = [item.get("Feed", item) for item in raw] if isinstance(raw, list) else []
    return templates.TemplateResponse(
        request=request,
        name="feeds_table.html",
        context={"request": request, "feeds": feeds},
    )


@router.post("/ui/feeds/create", include_in_schema=False)
def ui_create_feed(
    request: Request,
    name: str = Form(...),
    url: str = Form(...),
    provider: str = Form(""),
    distribution: int = Form(0),
    enabled: bool = Form(False),
):
    """Create a feed from the UI form."""
    try:
        res = create_feed_or_raise(
            {
                "name": name,
                "url": url,
                "provider": provider,
                "distribution": distribution,
                "enabled": enabled,
            }
        )

        resp = templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={
                "request": request,
                "kind": "success",
                "message": f"Feed created (id: {res.get('id', '?') if isinstance(res, dict) else '?'}).",
            },
        )
        resp.headers["HX-Trigger"] = "refreshFeeds"
        return resp

    except Exception as exc:
        return templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "error", "message": str(exc)},
        )


@router.post("/ui/feeds/{feed_id}/toggle", include_in_schema=False)
def ui_toggle_feed(request: Request, feed_id: int, enable: bool = Form(...)):
    """Enable or disable a feed from the UI."""
    try:
        if enable:
            enable_feed_or_raise(feed_id)
            message = "Feed enabled."
        else:
            disable_feed_or_raise(feed_id)
            message = "Feed disabled."

        resp = templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "success", "message": message},
        )
        resp.headers["HX-Trigger"] = "refreshFeeds"
        return resp

    except Exception as exc:
        return templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "error", "message": str(exc)},
        )


@router.post("/ui/feeds/{feed_id}/fetch", include_in_schema=False)
def ui_fetch_feed(request: Request, feed_id: int):
    """Trigger a feed fetch from the UI."""
    try:
        res = fetch_feed_or_raise(feed_id)
        message = res.get("result", "Pull initiated") if isinstance(res, dict) else "Pull initiated"
        return templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "info", "message": message},
        )
    except Exception as exc:
        return templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "error", "message": str(exc)},
        )
