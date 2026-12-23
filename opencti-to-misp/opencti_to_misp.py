#!/usr/bin/env python3
"""
OpenCTI -> MISP: Push OWASP Top-10 Attack Patterns as MISP events.
- Detects OWASP items by AttackPattern.name like "A01:2021-...".
- Creates/updates one MISP event per OWASP item.
- Adds a text attribute with description; if description is a URL, includes it as Reference.
- Tags events with TLP (if any) and an owasp-top10:<year>=<slug> tag.
Requirements:
  pip install pycti pymisp python-dotenv
"""
import os, re, sys, urllib3, time
from typing import List, Dict, Optional
from pycti import OpenCTIApiClient
from pymisp import PyMISP, MISPEvent, MISPAttribute

# --------------------------- CONFIG ---------------------------
OPENCTI_URL = os.getenv("OPENCTI_URL")
OPENCTI_TOKEN = os.getenv("OPENCTI_TOKEN")
MISP_URL = os.getenv("MISP_URL")
MISP_KEY = os.getenv("MISP_API_KEY")
MISP_VERIFY_SSL = os.getenv("MISP_VERIFY_SSL", "false").lower() == "true"

# MISP event fields
MISP_DISTRIBUTION = int(os.getenv("MISP_DISTRIBUTION", "3"))     # 0 org-only, 1 community, 2 connected, 3 all, 4 inherit
MISP_THREAT_LEVEL_ID = int(os.getenv("MISP_THREAT_LEVEL_ID", "4"))  # 1 high, 2 med, 3 low, 4 undef
MISP_ANALYSIS = int(os.getenv("MISP_ANALYSIS", "0"))             # 0 initial, 1 ongoing, 2 completed
EVENT_TITLE = os.getenv("EVENT_TITLE", "OWASP Top 10 • {name}")

# Suppress SSL warning if verification is intentionally disabled
if not MISP_VERIFY_SSL:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        
# --------------------------- HELPERS ---------------------------
OWASP_NAME_RE = re.compile(r"^A\d{2}:\d{4}", re.IGNORECASE)
URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)

def owasp_tag_from_name(name: str) -> str:
    """Convert 'A01:2021-Broken Access Control' -> 'owasp-top10:2021=broken-access-control'."""
    m = re.match(r"A\d{2}:(\d{4})[-\s]*(.+)", name)
    if not m:
        return "owasp-top10:other"
    year = m.group(1)
    slug = re.sub(r"[^a-z0-9]+", "-", m.group(2).lower()).strip("-")
    return f"owasp-top10:{year}={slug}"
        
def first_url_from_description(desc: Optional[str]) -> Optional[str]:
    """If the entire description is a URL, return it; else None."""
    if not desc:
        return None
    s = desc.strip()
    return s if URL_RE.match(s) else None
        
def fetch_owasp_attack_patterns(octi: OpenCTIApiClient) -> List[Dict]:
    """
    Query minimal, version-stable fields and build a normalized list.
    objectMarking is a list in your instance; externalReferences not needed.
    """
    custom_attrs = """
      id
      name
      description
      objectMarking { definition_type definition }
    """
    aps = octi.attack_pattern.list(getAll=True, customAttributes=custom_attrs) or []
    results = []
    for ap in aps:
        name = (ap.get("name") or "").strip()
        if not OWASP_NAME_RE.match(name):
            continue
        # TLPs from objectMarking (list of MarkingDefinition)
        tlps = []
        for m in ap.get("objectMarking") or []:
            if m.get("definition_type") == "TLP" and m.get("definition"):
                tlps.append(m["definition"].lower())
        if not tlps:
            tlps = ["tlp:clear"]
        desc = ap.get("description") or ""
        url = first_url_from_description(desc)
        results.append({
            "name": name,
            "description": desc,
            "url": url,
            "tlps": tlps,
        })
    return results
        
def ensure_event(misp: PyMISP, info: str) -> Dict:
    """Find an event by info or create it."""
    search = misp.search(controller="events", eventinfo=info, return_format="json")
    if isinstance(search, list):
        events = [e.get("Event", e) for e in search]
    else:
        events = (search or {}).get("Event", [])
    if events:
        return events[0]
    evt = MISPEvent()
    evt.info = info
    evt.distribution = MISP_DISTRIBUTION
    evt.threat_level_id = MISP_THREAT_LEVEL_ID
    evt.analysis = MISP_ANALYSIS
    created = misp.add_event(evt)
    return created["Event"]
        
def add_text_attribute_if_new(misp: PyMISP, event_id: str, text_value: str) -> None:
    """Add a text attribute if identical value not already present."""
    if not text_value:
        return
    attrs = misp.search(controller="attributes", eventid=event_id, type_attribute="text", return_format="json")
    if isinstance(attrs, list):
        existing = {(a.get("Attribute", a).get("value") or "").strip() for a in attrs}
    else:
        existing = {(a.get("value") or "").strip() for a in (attrs or {}).get("Attribute", [])}
    if text_value.strip() in existing:
        return
    attr = MISPAttribute()
    attr.type = "text"
    attr.category = "Other"
    attr.value = text_value.strip()
    misp.add_attribute(event_id, attr)
        
# --------------------------- MAIN ---------------------------
def main():
    # Sanity
    if not OPENCTI_TOKEN or OPENCTI_TOKEN == "REPLACE_ME":
        print("ERROR: Set a valid OPENCTI_TOKEN.")
        sys.exit(1)
    if not MISP_KEY or MISP_KEY == "REPLACE_ME":
        print("ERROR: Set a valid MISP_KEY.")
        sys.exit(1)
    print("Connecting to OpenCTI…")
    octi = OpenCTIApiClient(OPENCTI_URL, OPENCTI_TOKEN)
    print("Connecting to MISP…")
    misp = PyMISP(MISP_URL, MISP_KEY, ssl=MISP_VERIFY_SSL)
    print("Fetching OWASP attack-patterns from OpenCTI…")
    items = fetch_owasp_attack_patterns(octi)
    if not items:
        print("No OWASP-style attack-patterns found.")
        return
    print(f"Found {len(items)} OWASP items.")
    # deterministic order
    items.sort(key=lambda x: x["name"])
    for it in items:
        event_info = EVENT_TITLE.format(name=it["name"])
        event = ensure_event(misp, event_info)
        event_id, event_uuid = event["id"], event["uuid"]
        print(f"Ensured event #{event_id}: {event_info}")
        # Build text blob
        url = it.get("url")
        desc = (it.get("description") or "").strip()
        if url and URL_RE.match(desc):
            # description is just the URL → make a short note + reference
            text_blob = f"OWASP Top 10 item: {it['name']}\n\nReference: {url}"
        else:
            text_blob = desc
            if url and url not in desc:
                text_blob = (text_blob + f"\n\nReference: {url}").strip()
        add_text_attribute_if_new(misp, event_id, text_blob)
        # Tags
        misp.tag(event_uuid, owasp_tag_from_name(it["name"]))
        for tlp in it["tlps"]:
            misp.tag(event_uuid, tlp)
    print("Done. OWASP Top-10 items should now be visible in MISP as events.")
        
if __name__ == "__main__":
    while True:
        try:
            main()
        except Exception as e:
            print(f"ERROR: {e}")
        time.sleep(1800)  # 30 minutes