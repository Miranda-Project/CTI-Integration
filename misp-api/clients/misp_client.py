"""Thin MISP client wrapper used by service modules and health checks.

This module:
- loads MISP connection settings from environment variables
- initializes a shared PyMISP client
- exposes small wrapper functions for common feed and event operations

The goal is to keep HTTP route code free of direct PyMISP calls.
"""

import os
import threading
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from pymisp import ExpandedPyMISP

load_dotenv()

MISP_URL = os.getenv("MISP_URL")
MISP_API_KEY = os.getenv("MISP_API_KEY")
MISP_SSL_VERIFY = os.getenv("MISP_SSL_VERIFY", "false").lower() == "true"
MISP_OUTPUT_FORMAT = "json"

if not MISP_URL or not MISP_API_KEY:
    raise RuntimeError("Missing MISP_URL or MISP_API_KEY in environment")

_thread_local = threading.local()


def get_misp_client() -> ExpandedPyMISP:
    """Return a reusable PyMISP client scoped to the current thread."""
    client = getattr(_thread_local, "misp", None)
    if client is None:
        client = ExpandedPyMISP(MISP_URL, MISP_API_KEY, MISP_SSL_VERIFY, MISP_OUTPUT_FORMAT)
        _thread_local.misp = client
    return client


class MISPClientProxy:
    """Compatibility proxy for modules that call methods on ``misp`` directly."""

    def __getattr__(self, name: str) -> Any:
        return getattr(get_misp_client(), name)


misp = MISPClientProxy()


def direct_call(path: str, data: Optional[Dict[str, Any]] = None) -> Any:
    """
    Execute a raw MISP API call through PyMISP.

    Args:
        path: MISP API path, for example 'events/index'.
        data: Optional request payload or query parameters.

    Returns:
        Raw response returned by PyMISP.
    """
    if data is None:
        return get_misp_client().direct_call(path)
    return get_misp_client().direct_call(path, data)


# =========================
# Feed operations
# =========================

def list_feeds() -> Any:
    """Return all configured MISP feeds."""
    return direct_call("feeds/index")


def get_feed(feed_id: int) -> Any:
    """Return a single feed by ID."""
    return direct_call(f"feeds/view/{feed_id}")


def add_feed(feed_data: Dict[str, Any]) -> Any:
    """
    Create a new feed.

    Args:
        feed_data: Feed payload expected by MISP.

    Returns:
        Raw MISP response.
    """
    return direct_call("feeds/add", feed_data)


def enable_feed(feed_id: int) -> Any:
    """Enable a feed by ID."""
    return direct_call(f"feeds/enable/{feed_id}")


def disable_feed(feed_id: int) -> Any:
    """Disable a feed by ID."""
    return direct_call(f"feeds/disable/{feed_id}")


def fetch_feed(feed_id: int) -> Any:
    """Trigger a feed fetch for the given feed ID."""
    return direct_call(f"feeds/fetchFromFeed/{feed_id}")


# =========================
# Event operations
# =========================

def list_events() -> Any:
    """Return the default event index from MISP."""
    return direct_call("events/index")


def list_events_paginated(
    page: int = 1,
    limit: int = 20,
    filters: Optional[Dict[str, Any]] = None,
) -> Any:
    """
    Return paginated events sorted by newest event ID first.

    Args:
        page: 1-based page number.
        limit: Number of results per page.
        filters: Optional MISP search filters such as tag, org, datefrom, dateuntil.

    Returns:
        Raw MISP response.
    """
    params: Dict[str, Any] = {
        "page": page,
        "limit": limit,
        "sort": "id",
        "direction": "desc",
    }

    if filters:
        params.update(filters)

    return direct_call("events/index", params)


def get_event(event_id: int) -> Any:
    """Return a single event by ID."""
    return direct_call(f"events/view/{event_id}")


def create_event(event_data: Dict[str, Any]) -> Any:
    """
    Create a new event.

    Args:
        event_data: Event payload expected by MISP.

    Returns:
        Raw MISP response.
    """
    return direct_call("events/add", event_data)


def search_attributes(search_params: Dict[str, Any]) -> Any:
    """
    Search MISP attributes.

    Args:
        search_params: Attribute search filters accepted by MISP.

    Returns:
        Raw MISP response.
    """
    return direct_call("attributes/restSearch", search_params)


def publish_event(event_id: int) -> Any:
    """
    Publish an event.

    MISP expects a POST body here. Passing an empty dict forces PyMISP
    to send a POST request instead of a GET.
    """
    return direct_call(f"events/publish/{event_id}", {})


def unpublish_event(event_id: int) -> Any:
    """
    Unpublish an event.

    MISP expects a POST body here. Passing an empty dict forces PyMISP
    to send a POST request instead of a GET.
    """
    return direct_call(f"events/unpublish/{event_id}", {})


def delete_event(event_id: int) -> Any:
    """Delete an event by ID."""
    return direct_call(f"events/delete/{event_id}")


# =========================
# Export / import
# =========================

def export_event_to_json(event_id: int) -> Any:
    """Export an event using the native MISP event view response."""
    return direct_call(f"events/view/{event_id}")


def export_event_stix(event_id: int, version: str = "stix2") -> Any:
    """
    Export an event in STIX format.

    Args:
        event_id: MISP event ID.
        version: Export format. Common values are 'stix' and 'stix2'.

    Returns:
        Raw MISP response.
    """
    params = {
        "returnFormat": version,
        "eventid": event_id,
    }
    return direct_call("events/restSearch", params)


def import_stix_file(filepath: str, version: str = "stix2") -> Any:
    """
    Import a STIX file into MISP.

    Args:
        filepath: Path to the local STIX file.
        version: STIX version, usually 'stix1' or 'stix2'.

    Returns:
        Raw MISP response.
    """
    with open(filepath, "rb") as file_obj:
        return misp.upload_stix(file_obj, version=version)


def tag_event(event_id: int, tag: str) -> Any:
    """
    Attach a tag to an event.

    Args:
        event_id: MISP event ID.
        tag: Tag name to attach.

    Returns:
        Raw MISP response.
    """
    return direct_call(f"events/addTag/{event_id}", {"tag": tag})
