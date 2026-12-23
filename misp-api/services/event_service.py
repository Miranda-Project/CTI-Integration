"""Event service functions that coordinate MISP event operations for routers."""

from typing import Dict, Optional

from fastapi import HTTPException

from clients.misp_client import (
    create_event,
    delete_event,
    get_event,
    list_events_paginated,
    publish_event,
    unpublish_event,
)
from services.cache_service import clear_cache, get_cached, make_cache_key, set_cached
from helpers.misp_utils import get_event_publication_state


def build_event_filters(
    tag: Optional[str] = None,
    org: Optional[str] = None,
    datefrom: Optional[str] = None,
    dateuntil: Optional[str] = None,
    event_id: Optional[str] = None,
    value: Optional[str] = None,
    attribute_type: Optional[str] = None,
    category: Optional[str] = None,
) -> Dict[str, str]:
    """Build a MISP event filter dictionary from optional parameters."""
    filters: Dict[str, str] = {}

    if tag:
        filters["tag"] = tag
    if org:
        filters["org"] = org
    if datefrom:
        filters["datefrom"] = datefrom
    if dateuntil:
        filters["dateuntil"] = dateuntil
    if event_id:
        filters["eventid"] = event_id
    if value:
        filters["value"] = value
    if attribute_type:
        filters["type"] = attribute_type
    if category:
        filters["category"] = category

    return filters


def list_events(page: int = 1, limit: int = 20, filters: Optional[Dict[str, str]] = None):
    """Return paginated events from MISP."""
    normalized_filters = filters or {}
    key = make_cache_key("events", page, limit, normalized_filters)
    cached = get_cached(key)
    if cached is not None:
        return cached

    result = list_events_paginated(page=page, limit=limit, filters=normalized_filters)
    set_cached(key, result)
    return result


def get_event_by_id(event_id: int):
    """Return a single event by ID."""
    key = make_cache_key("event", event_id)
    cached = get_cached(key)
    if cached is not None:
        return cached

    result = get_event(event_id)
    set_cached(key, result)
    return result


def create_event_or_raise(payload: dict):
    """Create a MISP event or raise HTTPException on error."""
    response = create_event(payload)
    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    clear_cache()
    return response


def publish_event_or_raise(event_id: int):
    """Publish an event and return both response and updated event."""
    response = publish_event(event_id)
    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    clear_cache()

    event_after = get_event(event_id)
    return {
        "status": "success",
        "message": f"Event {event_id} published",
        "published": get_event_publication_state(event_after),
        "publish_response": response,
        "event": event_after,
    }


def unpublish_event_or_raise(event_id: int):
    """Unpublish an event and return both response and updated event."""
    response = unpublish_event(event_id)
    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    clear_cache()

    event_after = get_event(event_id)
    return {
        "status": "success",
        "message": f"Event {event_id} unpublished",
        "published": get_event_publication_state(event_after),
        "unpublish_response": response,
        "event": event_after,
    }


def set_publication_or_raise(event_id: int, published: bool):
    """Set event publication state using a boolean flag."""
    response = publish_event(event_id) if published else unpublish_event(event_id)

    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    clear_cache()

    event_after = get_event(event_id)
    return {
        "status": "success",
        "event_id": event_id,
        "published": get_event_publication_state(event_after),
        "response": response,
        "event": event_after,
    }


def delete_event_or_raise(event_id: int):
    """Delete a MISP event or raise HTTPException on error."""
    response = delete_event(event_id)
    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    clear_cache()

    return {
        "status": "success",
        "message": f"Event {event_id} deleted",
        "response": response,
    }
