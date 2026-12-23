"""Regex-based extractors for pulling MISP attributes from STIX pattern strings."""

import re
from typing import Dict, List, Optional, Tuple

from helpers.validation import is_valid_ip


def extract_ips_from_pattern(pattern: str) -> List[str]:
    """Extract unique IPs from a STIX pattern string."""
    if not pattern:
        return []

    candidates = re.findall(r"'([^']+)'", pattern)
    ips = [value for value in candidates if is_valid_ip(value)]
    return list(dict.fromkeys(ips))


def extract_domain_from_pattern(pattern: str) -> Optional[str]:
    """Extract a domain-name:value from a STIX pattern."""
    if not pattern:
        return None

    match = re.search(r"domain-name:value\s*=\s*'([^']+)'", pattern)
    return match.group(1) if match else None


def extract_url_from_pattern(pattern: str) -> Optional[str]:
    """Extract a url:value from a STIX pattern."""
    if not pattern:
        return None

    match = re.search(r"url:value\s*=\s*'([^']+)'", pattern)
    return match.group(1) if match else None


def extract_email_from_pattern(pattern: str) -> Optional[str]:
    """Extract an email-addr:value from a STIX pattern."""
    if not pattern:
        return None

    match = re.search(r"email-addr:value\s*=\s*'([^']+)'", pattern)
    return match.group(1) if match else None


def extract_hash_from_pattern(pattern: str) -> Optional[Tuple[str, str]]:
    """
    Extract a file hash from a STIX pattern.

    Returns:
        (misp_type, hash_value) or None
    """
    if not pattern:
        return None

    mappings = [
        (r"file:hashes\.'MD5'\s*=\s*'([^']+)'", "md5"),
        (r"file:hashes\.'SHA-1'\s*=\s*'([^']+)'", "sha1"),
        (r"file:hashes\.'SHA-256'\s*=\s*'([^']+)'", "sha256"),
    ]

    for regex, misp_type in mappings:
        match = re.search(regex, pattern)
        if match:
            return misp_type, match.group(1)

    return None


def extract_hostname_from_pattern(pattern: str) -> Optional[str]:
    """Extract x-oca-asset:hostname from a STIX pattern."""
    if not pattern:
        return None

    match = re.search(r"x-oca-asset:hostname\s*=\s*'([^']+)'", pattern)
    return match.group(1) if match else None


def extract_filename_from_pattern(pattern: str) -> Optional[str]:
    """Extract file:name from a STIX pattern."""
    if not pattern:
        return None

    match = re.search(r"file:name\s*=\s*'([^']+)'", pattern)
    return match.group(1) if match else None


def extract_protocol_from_pattern(pattern: str) -> Optional[str]:
    """Extract network-traffic protocol from a STIX pattern."""
    if not pattern:
        return None

    match = re.search(r"network-traffic:protocols\[\*\]\s*=\s*'([^']+)'", pattern)
    return match.group(1).lower() if match else None


def extract_ports_from_pattern(pattern: str) -> Dict[str, int]:
    """Extract src_port and dst_port from a STIX pattern."""
    result: Dict[str, int] = {}

    if not pattern:
        return result

    src = re.search(r"src_port\s*=\s*'?(\d+)'?", pattern)
    dst = re.search(r"dst_port\s*=\s*'?(\d+)'?", pattern)

    if src:
        result["src_port"] = int(src.group(1))
    if dst:
        result["dst_port"] = int(dst.group(1))

    return result


def extract_network_traffic_refs(pattern: str) -> Dict[str, str]:
    """Extract source and destination IP references from network-traffic patterns."""
    refs: Dict[str, str] = {}

    if not pattern:
        return refs

    src = re.search(r"src_ref\.value\s*=\s*'([^']+)'", pattern)
    dst = re.search(r"dst_ref\.value\s*=\s*'([^']+)'", pattern)

    if src and is_valid_ip(src.group(1)):
        refs["src"] = src.group(1)

    if dst and is_valid_ip(dst.group(1)):
        refs["dst"] = dst.group(1)

    return refs
