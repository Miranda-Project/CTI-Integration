"""MISP response and STIX indicator helpers used by service-layer imports."""

from typing import Any, Dict, Optional, Tuple

from helpers.pattern_extractors import (
    extract_domain_from_pattern,
    extract_email_from_pattern,
    extract_filename_from_pattern,
    extract_hash_from_pattern,
    extract_hostname_from_pattern,
    extract_ips_from_pattern,
    extract_url_from_pattern,
)
from helpers.validation import is_valid_domain


NETWORK_ACTIVITY_TYPES = {"ip-src", "ip-dst", "domain", "hostname", "url", "email-src"}
PAYLOAD_DELIVERY_TYPES = {"md5", "sha1", "sha256", "filename"}


def normalize_event_response(event_result: Any) -> Dict[str, Any]:
    """Extract a plain Event object from a MISP response."""
    if isinstance(event_result, dict):
        if "Event" in event_result and isinstance(event_result["Event"], dict):
            return event_result["Event"]
        return event_result
    return {}


def safe_attr_result(response: Any) -> Optional[str]:
    """Extract an error message from a MISP attribute response."""
    if not isinstance(response, dict):
        return None
    if "errors" in response:
        return str(response["errors"])
    if "error" in response and "id" not in response:
        return str(response["error"])
    return None


def get_event_publication_state(event_data: Any) -> Optional[bool]:
    """Best-effort parser for MISP event publication state."""
    if not isinstance(event_data, dict):
        return None

    event_obj = event_data.get("Event", event_data)
    if not isinstance(event_obj, dict):
        return None

    published = event_obj.get("published")
    if published is None:
        return None

    if isinstance(published, bool):
        return published
    if isinstance(published, str):
        return published == "1" or published.lower() == "true"
    if isinstance(published, int):
        return published == 1

    return None


def infer_attr_type_and_value(indicator_key: str, indicator_obj: dict) -> Tuple[str, Optional[str]]:
    """Infer the most suitable MISP attribute type and value from a custom STIX indicator."""
    pattern = indicator_obj.get("pattern", "")
    key_lower = (indicator_key or "").lower()

    ips = extract_ips_from_pattern(pattern)
    if ips:
        ip = ips[0]
        if "source" in key_lower:
            return "ip-src", ip
        if "destination" in key_lower or "dest" in key_lower:
            return "ip-dst", ip
        return "ip-dst", ip

    domain = extract_domain_from_pattern(pattern)
    if domain and is_valid_domain(domain):
        return "domain", domain

    url = extract_url_from_pattern(pattern)
    if url:
        return "url", url

    email = extract_email_from_pattern(pattern)
    if email:
        return "email-src", email

    file_hash = extract_hash_from_pattern(pattern)
    if file_hash:
        return file_hash[0], file_hash[1]

    hostname = extract_hostname_from_pattern(pattern)
    if hostname:
        return "hostname", hostname

    filename = extract_filename_from_pattern(pattern)
    if filename:
        return "filename", filename

    fallback_name = indicator_obj.get("name")
    if fallback_name:
        return "text", str(fallback_name)[:255]

    return "text", pattern[:255] if pattern else None


def infer_category(attr_type: str) -> str:
    """Map MISP attribute type to a MISP category."""
    if attr_type in NETWORK_ACTIVITY_TYPES:
        return "Network activity"
    if attr_type in PAYLOAD_DELIVERY_TYPES:
        return "Payload delivery"
    return "Other"


def build_rich_attribute_comment(indicator_key: str, indicator_obj: dict) -> str:
    """Build a compact comment string from STIX metadata."""
    parts = [indicator_key]

    for field in [
        "type",
        "spec_version",
        "id",
        "name",
        "description",
        "pattern_type",
        "pattern_version",
        "created",
        "modified",
        "valid_from",
    ]:
        value = indicator_obj.get(field)
        if value not in (None, ""):
            parts.append(f"{field}={value}")

    return " | ".join(parts)[:800]
