"""Validation helpers for IPs, domains, and uploaded JSON/STIX files."""

import ipaddress
import re

from fastapi import HTTPException, UploadFile


JSON_MIME_TYPES = {
    "application/json",
    "application/octet-stream",
    "text/plain",
}


def is_valid_ip(value: str) -> bool:
    """Return True when the given value is a valid IPv4 or IPv6 address."""
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def is_valid_domain(value: str) -> bool:
    """Return True when the given value looks like a valid domain name."""
    if not value or len(value) > 253:
        return False

    return re.fullmatch(
        r"(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))+",
        value,
    ) is not None


def validate_json_upload(file: UploadFile) -> None:
    """Raise HTTPException if the uploaded file does not look like JSON."""
    is_json_type = file.content_type in JSON_MIME_TYPES
    is_json_name = (file.filename or "").lower().endswith(".json")

    if not (is_json_type or is_json_name):
        raise HTTPException(status_code=400, detail="File must be JSON")


def validate_stix_upload(filename: str) -> str:
    """
    Validate a STIX upload filename.

    Returns the file suffix: '.json' or '.xml'.
    """
    lower_name = (filename or "").lower()

    if lower_name.endswith(".json"):
        return ".json"
    if lower_name.endswith(".xml"):
        return ".xml"

    raise HTTPException(status_code=400, detail="File must be STIX JSON or XML")
