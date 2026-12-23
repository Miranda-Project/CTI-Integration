"""Datetime normalization helpers used while importing STIX timestamps."""

from datetime import datetime
from typing import Optional


def normalize_iso_datetime(value: Optional[str]) -> Optional[str]:
    """
    Normalize a datetime string into ISO-8601 format.

    Returns None when the input is missing or invalid.
    """
    if not value:
        return None

    try:
        value = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(value)
        return dt.isoformat()
    except Exception:
        return None
