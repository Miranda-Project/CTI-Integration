"""REST API routes for listing, creating, publishing, deleting, and exporting events."""

from typing import Optional

from fastapi import APIRouter, Query

from models import EventCreate
from services.job_service import submit_job
from services.event_service import (
    build_event_filters,
    create_event_or_raise,
    delete_event_or_raise,
    get_event_by_id,
    list_events,
    publish_event_or_raise,
    set_publication_or_raise,
    unpublish_event_or_raise,
)
from services.export_service import export_event_response

router = APIRouter()


@router.get("")
def get_events(
    page: int = Query(1, ge=1),
    limit: int = Query(20, le=100),
    tag: Optional[str] = None,
    org: Optional[str] = None,
    datefrom: Optional[str] = None,
    dateuntil: Optional[str] = None,
    value: Optional[str] = None,
    attribute_type: Optional[str] = Query(None, alias="type"),
    category: Optional[str] = None,
):
    """Return paginated events with optional event and attribute filters."""
    filters = build_event_filters(
        tag=tag,
        org=org,
        datefrom=datefrom,
        dateuntil=dateuntil,
        value=value,
        attribute_type=attribute_type,
        category=category,
    )
    return list_events(page=page, limit=limit, filters=filters)


@router.get("/{event_id}")
def get_single_event(event_id: int):
    """Return a single event by ID."""
    return get_event_by_id(event_id)


@router.post("")
def create_new_event(event: EventCreate, async_mode: bool = Query(False)):
    """Create a new event."""
    payload = event.dict()
    if async_mode:
        return {
            "message": "Event creation queued",
            "job": submit_job("create-event", create_event_or_raise, payload),
        }

    return create_event_or_raise(payload)


@router.post("/{event_id}/publish")
def publish_existing_event(event_id: int):
    """Publish an existing event."""
    return publish_event_or_raise(event_id)


@router.post("/{event_id}/unpublish")
def unpublish_existing_event(event_id: int):
    """Unpublish an existing event."""
    return unpublish_event_or_raise(event_id)


@router.delete("/{event_id}")
def delete_existing_event(event_id: int):
    """Delete an existing event."""
    return delete_event_or_raise(event_id)


@router.post("/{event_id}/publication")
def set_event_publication(event_id: int, published: bool = Query(...)):
    """Set publication state using a boolean query parameter."""
    return set_publication_or_raise(event_id, published)


@router.get("/{event_id}/export")
def export_event(event_id: int, format: str = Query("json", enum=["json", "stix", "stix2"])):
    """Export an event as JSON or STIX."""
    return export_event_response(event_id, format)
