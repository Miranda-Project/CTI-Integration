"""REST API routes for listing, creating, enabling, disabling, and fetching feeds."""

from fastapi import APIRouter

from models import FeedCreate
from services.feed_service import (
    create_feed_or_raise,
    disable_feed_or_raise,
    enable_feed_or_raise,
    fetch_feed_or_raise,
    list_all_feeds,
)

router = APIRouter()


@router.get("")
def get_all_feeds():
    """Return all feeds."""
    return list_all_feeds()


@router.post("")
def create_feed(feed: FeedCreate):
    """Create a feed."""
    return create_feed_or_raise(feed.dict())


@router.post("/{feed_id}/enable")
def enable_feed_endpoint(feed_id: int):
    """Enable a feed."""
    return enable_feed_or_raise(feed_id)


@router.post("/{feed_id}/disable")
def disable_feed_endpoint(feed_id: int):
    """Disable a feed."""
    return disable_feed_or_raise(feed_id)


@router.post("/{feed_id}/fetch")
def fetch_feed_endpoint(feed_id: int):
    """Trigger a feed fetch."""
    result = fetch_feed_or_raise(feed_id)
    message = result.get("result", "Pull initiated") if isinstance(result, dict) else "Pull initiated"

    return {
        "message": message,
        "note": "Feed fetch is running in the background. You can check job status with /jobs or view events later.",
    }
