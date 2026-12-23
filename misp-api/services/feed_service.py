"""Feed service functions that wrap MISP feed operations with HTTP error handling."""

from fastapi import HTTPException

from clients.misp_client import add_feed, disable_feed, enable_feed, fetch_feed, list_feeds


def list_all_feeds():
    """Return all MISP feeds."""
    return list_feeds()


def create_feed_or_raise(payload: dict):
    """Create a MISP feed or raise HTTPException on error."""
    response = add_feed(payload)
    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    return response


def enable_feed_or_raise(feed_id: int):
    """Enable a MISP feed."""
    response = enable_feed(feed_id)
    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    return response


def disable_feed_or_raise(feed_id: int):
    """Disable a MISP feed."""
    response = disable_feed(feed_id)
    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    return response


def fetch_feed_or_raise(feed_id: int):
    """Trigger a feed fetch or raise HTTPException on error."""
    response = fetch_feed(feed_id)
    if isinstance(response, dict) and "errors" in response:
        raise HTTPException(status_code=400, detail=response["errors"])
    return response
