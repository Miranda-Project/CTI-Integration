"""Export service functions that format MISP event exports as downloadable responses."""

import io
import json

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from clients.misp_client import export_event_stix, export_event_to_json


def export_event_response(event_id: int, format: str):
    """Return a StreamingResponse for JSON or STIX event exports."""
    try:
        if format == "json":
            event = export_event_to_json(event_id)

            if isinstance(event, dict) and "errors" in event:
                raise HTTPException(status_code=404, detail=event["errors"])

            buf = io.BytesIO(json.dumps(event, indent=2).encode("utf-8"))
            return StreamingResponse(
                buf,
                media_type="application/json",
                headers={"Content-Disposition": f"attachment; filename=event_{event_id}.json"},
            )

        data = export_event_stix(event_id, version=format)

        if not data:
            raise HTTPException(status_code=404, detail="Event not found or empty export")

        if isinstance(data, (dict, list)):
            content = json.dumps(data, indent=2).encode("utf-8")
            media_type = "application/json"
            ext = "stix.json"
        else:
            content = str(data).encode("utf-8")
            media_type = "application/octet-stream"
            ext = "stix.xml" if format == "stix" else "stix.json"

        buf = io.BytesIO(content)
        return StreamingResponse(
            buf,
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename=event_{event_id}.{ext}"},
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
