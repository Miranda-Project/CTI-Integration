"""Import service functions for JSON, STIX, and custom STIX-to-MISP workflows."""

import json
import logging
import os
import tempfile
import time
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

try:
    import orjson
except ImportError:  # pragma: no cover - optional runtime acceleration
    orjson = None

from clients.misp_client import (
    create_event,
    get_event,
    import_stix_file,
    misp,
    publish_event,
    search_attributes,
    tag_event,
)
from services.cache_service import clear_cache
from helpers.datetime_utils import normalize_iso_datetime
from helpers.misp_utils import (
    build_rich_attribute_comment,
    get_event_publication_state,
    infer_attr_type_and_value,
    infer_category,
    normalize_event_response,
    safe_attr_result,
)
from helpers.pattern_extractors import (
    extract_network_traffic_refs,
    extract_ports_from_pattern,
    extract_protocol_from_pattern,
)
from helpers.validation import validate_json_upload, validate_stix_upload

logger = logging.getLogger(__name__)

RESERVED_CUSTOM_STIX_KEYS = {"relationships", "eventID"}
EXTERNAL_EVENT_ID_ATTR_TYPE = "text"
EXTERNAL_EVENT_ID_PREFIX = "external_event_id="


def add_misp_attribute(event_id: int, attr: dict):
    """Add an attribute to a MISP event."""
    return misp.add_attribute(event_id, attr)


def _iter_attribute_results(search_result: Any):
    """Yield attribute dictionaries from common MISP attribute search response shapes."""
    if isinstance(search_result, list):
        for item in search_result:
            if isinstance(item, dict):
                yield item.get("Attribute", item)
        return

    if not isinstance(search_result, dict):
        return

    response = search_result.get("response", search_result)
    if isinstance(response, dict):
        attributes = response.get("Attribute") or response.get("attributes") or []
        if isinstance(attributes, dict):
            attributes = [attributes]
        for item in attributes:
            if isinstance(item, dict):
                yield item.get("Attribute", item)
        return

    if isinstance(response, list):
        for item in response:
            if isinstance(item, dict):
                yield item.get("Attribute", item)


def find_existing_custom_stix_event(event_external_id: Any) -> Optional[Dict[str, Any]]:
    """
    Return the existing MISP event imported from a custom STIX event ID, if any.

    Custom STIX imports store the source ID as a text attribute with the value
    ``external_event_id=<eventID>``. Searching for that exact value makes repeat
    imports idempotent without depending on the generated MISP event ID.
    """
    if event_external_id in (None, ""):
        return None

    attr_value = f"{EXTERNAL_EVENT_ID_PREFIX}{event_external_id}"
    search_result = search_attributes(
        {
            "type": EXTERNAL_EVENT_ID_ATTR_TYPE,
            "value": attr_value,
            "limit": 1,
        }
    )

    for attribute in _iter_attribute_results(search_result):
        if not isinstance(attribute, dict) or attribute.get("value") != attr_value:
            continue

        event_id = attribute.get("event_id") or attribute.get("Event", {}).get("id")
        if event_id:
            event_data = get_event(event_id)
            event_obj = normalize_event_response(event_data)
            return {
                "event_id": event_obj.get("id", event_id),
                "event": event_data,
                "published": get_event_publication_state(event_data),
            }

    return None


async def import_event_from_json_upload(file: UploadFile):
    """Read an uploaded JSON file and return the decoded payload."""
    validate_json_upload(file)

    try:
        contents = await file.read()
        if orjson is not None:
            return orjson.loads(contents)
        return json.loads(contents)
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid JSON")


def import_stix_contents(contents: bytes, filename: str, publish: bool = False):
    """Import STIX file bytes into MISP."""
    tmp_path: Optional[str] = None

    try:
        suffix = validate_stix_upload(filename)

        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        version = "stix2" if suffix == ".json" else "stix1"
        result = import_stix_file(tmp_path, version=version)

        if isinstance(result, dict):
            if "errors" in result:
                raise HTTPException(status_code=400, detail=result["errors"])

            event_id = None
            if "Event" in result and isinstance(result["Event"], dict):
                event_id = result["Event"].get("id")

            published_state = None
            if publish and event_id:
                publish_result = publish_event(event_id)
                if isinstance(publish_result, dict) and "errors" in publish_result:
                    raise HTTPException(status_code=400, detail=publish_result["errors"])
                event_after_publish = get_event(event_id)
                published_state = get_event_publication_state(event_after_publish)

            if "Event" in result:
                ev = result["Event"]
                clear_cache()
                return {
                    "status": "success",
                    "id": ev.get("id"),
                    "info": ev.get("info"),
                    "org": ev.get("Orgc", {}).get("name") if isinstance(ev.get("Orgc"), dict) else None,
                    "date": ev.get("date"),
                    "published": published_state if publish else False,
                }

            clear_cache()
            return {
                "status": "success",
                "result": result,
                "published": published_state if publish else False,
            }

        clear_cache()
        return {
            "status": "success",
            "result": str(result),
            "published": False,
        }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                logger.warning("Could not remove temp file: %s", tmp_path)


async def import_stix_upload(file: UploadFile, publish: bool = False):
    """Import a STIX XML or JSON file into MISP."""
    filename = file.filename or ""
    validate_stix_upload(filename)
    contents = await file.read()
    return await run_in_threadpool(import_stix_contents, contents, filename, publish)


def import_custom_stix_payload(payload: Dict[str, Any], publish: bool = True):
    """
    Import a custom STIX-like payload into MISP and optionally publish the event.

    The expected payload is a JSON object containing top-level indicator objects,
    an optional ``eventID`` value, and an optional ``relationships`` list. The
    import creates one MISP event, converts indicator patterns into MISP
    attributes, records relationship details as attributes, adds useful tags,
    skips duplicate type/value pairs, and returns a summary of added, skipped,
    invalid, and published data.
    """
    event_id = None

    try:
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Payload must be a JSON object")

        event_external_id = payload.get("eventID")
        relationships = payload.get("relationships", [])
        top_level_indicators = {
            k: v
            for k, v in payload.items()
            if k not in RESERVED_CUSTOM_STIX_KEYS and isinstance(v, dict)
        }

        if not top_level_indicators and not relationships:
            raise HTTPException(status_code=400, detail="No indicators or relationships found")

        existing_event = find_existing_custom_stix_event(event_external_id)
        if existing_event:
            return {
                "status": "already_imported",
                "event_id": existing_event["event_id"],
                "external_event_id": event_external_id,
                "published": existing_event["published"],
                "publish_requested": publish,
                "attributes_added": 0,
                "relationships_added": 0,
                "added": [],
                "relationship_values": [],
                "skipped_duplicates": [],
                "invalid_items": [],
                "tags_added": [],
                "event_after_publish": existing_event["event"],
            }

        relationship_names = [
            rel.get("name")
            for rel in relationships
            if isinstance(rel, dict) and rel.get("name")
        ]
        summary_name = relationship_names[0] if relationship_names else "Imported custom STIX event"
        event_info = (
            f"{summary_name} | external_event_id={event_external_id}"
            if event_external_id
            else summary_name
        )

        event_payload = {
            "info": event_info[:240],
            "distribution": 0,
            "analysis": 0,
            "threat_level_id": 2,
        }

        event_result = create_event(event_payload)
        if isinstance(event_result, dict) and "errors" in event_result:
            raise HTTPException(status_code=400, detail=event_result["errors"])
        clear_cache()

        event_obj = normalize_event_response(event_result)
        raw_id = event_obj.get("id") or (
            event_result.get("id") if isinstance(event_result, dict) else None
        )

        if not raw_id:
            raise HTTPException(status_code=500, detail="Event created but no event ID returned")

        try:
            event_id = int(raw_id)
        except (TypeError, ValueError):
            raise HTTPException(status_code=500, detail=f"Unexpected event ID format: {raw_id!r}")

        added_attributes: List[str] = []
        relationship_notes: List[str] = []
        skipped_duplicates: List[str] = []
        invalid_items: List[str] = []
        seen_attributes = set()
        added_tags = set()

        def add_unique_attribute(attr: dict, record_value: Optional[str] = None):
            """
            Add a MISP attribute once per type/value pair.

            Duplicate attributes are tracked locally and also tolerated when MISP
            reports that a similar attribute already exists.
            """
            key = (attr.get("type"), attr.get("value"))

            if key in seen_attributes:
                skipped_duplicates.append(f"{attr.get('type')}:{attr.get('value')}")
                return

            resp = add_misp_attribute(event_id, attr)
            err = safe_attr_result(resp)

            if err:
                err_text = str(err)
                if "similar attribute already exists" in err_text.lower():
                    skipped_duplicates.append(f"{attr.get('type')}:{attr.get('value')}")
                    seen_attributes.add(key)
                    return
                raise HTTPException(status_code=400, detail=err_text)

            seen_attributes.add(key)
            added_attributes.append(record_value or f"{attr.get('type')}:{attr.get('value')}")

        def add_event_tag_safe(tag: str):
            """
            Add an event tag without failing the full import.
            """
            if not tag or tag in added_tags:
                return
            try:
                resp = tag_event(event_id, tag)
                if not (isinstance(resp, dict) and ("errors" in resp or "error" in resp)):
                    added_tags.add(tag)
            except Exception:
                logger.warning("Could not add tag %s to event %s", tag, event_id)

        if event_external_id:
            ext_attr = {
                "type": EXTERNAL_EVENT_ID_ATTR_TYPE,
                "category": "Other",
                "value": f"{EXTERNAL_EVENT_ID_PREFIX}{event_external_id}",
                "comment": "Original eventID from custom STIX payload",
                "to_ids": False,
            }
            add_unique_attribute(ext_attr, ext_attr["value"])
            add_event_tag_safe(f'external_event_id:"{event_external_id}"')

        for indicator_key, indicator_obj in top_level_indicators.items():
            pattern = indicator_obj.get("pattern", "")
            if not pattern:
                invalid_items.append(f"{indicator_key}: missing pattern")
                continue

            attr_type, attr_value = infer_attr_type_and_value(indicator_key, indicator_obj)
            if not attr_value:
                invalid_items.append(f"{indicator_key}: no usable value extracted")
                continue

            attr = {
                "type": attr_type,
                "category": infer_category(attr_type),
                "value": attr_value[:255],
                "comment": build_rich_attribute_comment(indicator_key, indicator_obj),
                "to_ids": indicator_obj.get("type") == "indicator",
                "first_seen": normalize_iso_datetime(
                    indicator_obj.get("valid_from") or indicator_obj.get("created")
                ),
                "last_seen": normalize_iso_datetime(indicator_obj.get("modified")),
            }
            add_unique_attribute(attr, f"{attr_type}:{attr_value}")

            if indicator_obj.get("spec_version"):
                add_event_tag_safe(f"stix:spec_version:{indicator_obj.get('spec_version')}")
            if indicator_obj.get("pattern_type"):
                add_event_tag_safe(f"stix:pattern_type:{indicator_obj.get('pattern_type')}")
            if indicator_obj.get("pattern_version"):
                add_event_tag_safe(f"stix:pattern_version:{indicator_obj.get('pattern_version')}")
            if attr_type:
                add_event_tag_safe(f"misp:type:{attr_type}")

        if isinstance(relationships, list):
            for rel in relationships:
                if not isinstance(rel, dict):
                    invalid_items.append("relationship: invalid object")
                    continue

                rel_name = rel.get("name", "relationship")
                rel_desc = (rel.get("description", "") or "")[:500]
                rel_pattern = rel.get("pattern", "")
                rel_protocol = extract_protocol_from_pattern(rel_pattern)
                rel_ports = extract_ports_from_pattern(rel_pattern)
                refs = extract_network_traffic_refs(rel_pattern)

                first_seen = normalize_iso_datetime(rel.get("valid_from") or rel.get("created"))
                last_seen = normalize_iso_datetime(rel.get("modified"))

                if "src" in refs:
                    add_unique_attribute(
                        {
                            "type": "ip-src",
                            "category": "Network activity",
                            "value": refs["src"],
                            "comment": f"relationship_name={rel_name} | description={rel_desc}"[:800],
                            "to_ids": True,
                            "first_seen": first_seen,
                            "last_seen": last_seen,
                        },
                        f"ip-src:{refs['src']}",
                    )

                if "dst" in refs:
                    add_unique_attribute(
                        {
                            "type": "ip-dst",
                            "category": "Network activity",
                            "value": refs["dst"],
                            "comment": f"relationship_name={rel_name} | description={rel_desc}"[:800],
                            "to_ids": True,
                            "first_seen": first_seen,
                            "last_seen": last_seen,
                        },
                        f"ip-dst:{refs['dst']}",
                    )

                if rel_protocol:
                    proto_attr = {
                        "type": "text",
                        "category": "Network activity",
                        "value": f"protocol={rel_protocol}",
                        "comment": f"relationship_name={rel_name} | pattern={rel_pattern}"[:800],
                        "to_ids": False,
                    }
                    add_unique_attribute(proto_attr, proto_attr["value"])

                for port_key in ("src_port", "dst_port"):
                    if port_key in rel_ports:
                        port_attr = {
                            "type": "text",
                            "category": "Network activity",
                            "value": f"{port_key}={rel_ports[port_key]}",
                            "comment": f"relationship_name={rel_name} | pattern={rel_pattern}"[:800],
                            "to_ids": False,
                        }
                        add_unique_attribute(port_attr, port_attr["value"])

                rel_attr = {
                    "type": "comment",
                    "category": "Other",
                    "value": (rel_name or "relationship")[:255],
                    "comment": (
                        f"type={rel.get('type')} | spec_version={rel.get('spec_version')} | "
                        f"id={rel.get('id')} | description={rel_desc} | "
                        f"pattern_type={rel.get('pattern_type')} | "
                        f"pattern_version={rel.get('pattern_version')} | "
                        f"created={rel.get('created')} | modified={rel.get('modified')} | "
                        f"valid_from={rel.get('valid_from')} | pattern={rel_pattern}"
                    )[:800],
                    "to_ids": False,
                    "first_seen": first_seen,
                    "last_seen": last_seen,
                }
                add_unique_attribute(rel_attr, rel_name or "relationship")
                relationship_notes.append(rel_name or "relationship")

                if rel.get("spec_version"):
                    add_event_tag_safe(f"stix:spec_version:{rel.get('spec_version')}")
                if rel.get("pattern_type"):
                    add_event_tag_safe(f"stix:pattern_type:{rel.get('pattern_type')}")
                if rel.get("pattern_version"):
                    add_event_tag_safe(f"stix:pattern_version:{rel.get('pattern_version')}")
                if rel_protocol:
                    add_event_tag_safe(f"network:protocol:{rel_protocol}")

        publish_response = None
        published_state = False

        if publish:
            time.sleep(0.5)
            publish_response = publish_event(event_id)

            if isinstance(publish_response, dict) and (
                "errors" in publish_response or "error" in publish_response
            ):
                err = publish_response.get("errors") or publish_response.get("error")
                raise HTTPException(status_code=400, detail=str(err))

        event_after_publish = get_event(event_id)
        published_state = get_event_publication_state(event_after_publish)
        clear_cache()

        return {
            "status": "success",
            "event_id": event_id,
            "external_event_id": event_external_id,
            "published": published_state,
            "publish_requested": publish,
            "publish_response": publish_response,
            "attributes_added": len(added_attributes),
            "relationships_added": len(relationship_notes),
            "added": added_attributes,
            "relationship_values": relationship_notes,
            "skipped_duplicates": skipped_duplicates,
            "invalid_items": invalid_items,
            "tags_added": sorted(list(added_tags)),
            "event_after_publish": event_after_publish,
        }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
