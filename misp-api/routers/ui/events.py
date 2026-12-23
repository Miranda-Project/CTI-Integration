"""UI routes for rendering event tables, details, creation, upload, and publish actions."""

import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.templating import Jinja2Templates

from helpers.misp_utils import normalize_event_response
from services.event_service import (
    build_event_filters,
    create_event_or_raise,
    get_event_by_id,
    list_events,
    publish_event_or_raise,
    unpublish_event_or_raise,
)
from services.import_service import import_event_from_json_upload

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[2] / "templates")


@router.get("/ui/events", include_in_schema=False)
def ui_events_partial(
    request: Request,
    page: int = 1,
    limit: int = 20,
    tag: Optional[str] = None,
    org: Optional[str] = None,
    datefrom: Optional[str] = None,
    dateuntil: Optional[str] = None,
    event_id: Optional[str] = None,
    value: Optional[str] = None,
    attribute_type: Optional[str] = None,
    category: Optional[str] = None,
):
    """Render events table partial with filters and pagination."""
    filters = build_event_filters(
        tag=tag,
        org=org,
        datefrom=datefrom,
        dateuntil=dateuntil,
        event_id=event_id,
        value=value,
        attribute_type=attribute_type,
        category=category,
    )
    data = list_events(page=page, limit=limit, filters=filters)

    events = []
    total = None

    if isinstance(data, dict):
        raw_events = data.get("events") or data.get("results") or data.get("data") or []
        total = data.get("total")

        if isinstance(raw_events, dict):
            raw_events = [raw_events]

        events = [e.get("Event", e) for e in raw_events]
    elif isinstance(data, list):
        events = [e.get("Event", e) for e in data]

    pages = ((total + limit - 1) // limit) if isinstance(total, int) and total > 0 else None

    return templates.TemplateResponse(
        request=request,
        name="events_table.html",
        context={
            "request": request,
            "events": events,
            "page": page,
            "limit": limit,
            "pages": pages,
            "filters": {
                "tag": tag or "",
                "org": org or "",
                "datefrom": datefrom or "",
                "dateuntil": dateuntil or "",
                "event_id": event_id or "",
                "value": value or "",
                "attribute_type": attribute_type or "",
                "category": category or "",
            },
        },
    )


@router.post("/ui/events/create", include_in_schema=False)
def ui_create_event(
    request: Request,
    info: str = Form(...),
    date: Optional[str] = Form(None),
    threat_level_id: int = Form(2),
    analysis: int = Form(0),
    distribution: int = Form(0),
    tags: Optional[str] = Form(None),
):
    """Create an event from the UI form."""
    payload = {
        "info": info,
        "date": date,
        "threat_level_id": threat_level_id,
        "analysis": analysis,
        "distribution": distribution,
    }

    if tags:
        payload["tags"] = [t.strip() for t in tags.split(",") if t.strip()]

    try:
        res = create_event_or_raise(payload)
        event_obj = normalize_event_response(res)
        event_id = event_obj.get("id", res.get("id", "?") if isinstance(res, dict) else "?")

        resp = templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={
                "request": request,
                "kind": "success",
                "message": f"Event created (id: {event_id}).",
            },
        )
        resp.headers["HX-Trigger"] = "refreshEvents"
        return resp
    except Exception as exc:
        return templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "error", "message": str(exc)},
        )


@router.post("/ui/events/upload-json", include_in_schema=False)
async def ui_upload_event_json(request: Request, file: UploadFile = File(...)):
    """Create an event from an uploaded JSON file."""
    try:
        data = await import_event_from_json_upload(file)
        res = create_event_or_raise(data)

        event_obj = normalize_event_response(res)
        event_id = event_obj.get("id", res.get("id", "?") if isinstance(res, dict) else "?")

        resp = templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={
                "request": request,
                "kind": "success",
                "message": f"Event created (id: {event_id}).",
            },
        )
        resp.headers["HX-Trigger"] = "refreshEvents"
        return resp
    except Exception as exc:
        return templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "error", "message": str(exc)},
        )


@router.get("/ui/events/{event_id}", include_in_schema=False)
def ui_event_detail(request: Request, event_id: int):
    """Render a raw JSON event detail view."""
    data = get_event_by_id(event_id)
    return templates.TemplateResponse(
        request=request,
        name="event_detail.html",
        context={"request": request, "content": json.dumps(data, indent=2)},
    )


@router.post("/ui/events/{event_id}/publish", include_in_schema=False)
def ui_publish_event(request: Request, event_id: int):
    """Publish an event from the UI."""
    try:
        publish_event_or_raise(event_id)
        resp = templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={
                "request": request,
                "kind": "success",
                "message": f"Event {event_id} published.",
            },
        )
        resp.headers["HX-Trigger"] = "refreshEvents"
        return resp
    except Exception as exc:
        return templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "error", "message": str(exc)},
        )


@router.post("/ui/events/{event_id}/unpublish", include_in_schema=False)
def ui_unpublish_event(request: Request, event_id: int):
    """Unpublish an event from the UI."""
    try:
        unpublish_event_or_raise(event_id)
        resp = templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={
                "request": request,
                "kind": "success",
                "message": f"Event {event_id} unpublished.",
            },
        )
        resp.headers["HX-Trigger"] = "refreshEvents"
        return resp
    except Exception as exc:
        return templates.TemplateResponse(
            request=request,
            name="notice.html",
            context={"request": request, "kind": "error", "message": str(exc)},
        )
