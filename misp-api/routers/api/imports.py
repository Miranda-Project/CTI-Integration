"""REST API routes for importing event JSON, STIX files, and custom STIX payloads."""

from typing import Any, Dict

from fastapi import APIRouter, File, Query, UploadFile
from starlette.concurrency import run_in_threadpool

from services.event_service import create_event_or_raise
from services.job_service import submit_job
from services.import_service import (
    import_custom_stix_payload,
    import_event_from_json_upload,
    import_stix_contents,
    import_stix_upload,
)

router = APIRouter()


@router.post("/upload-json")
async def upload_event_json(file: UploadFile = File(...), async_mode: bool = Query(False)):
    """Create an event from an uploaded JSON file."""
    data = await import_event_from_json_upload(file)
    if async_mode:
        job = submit_job("upload-json", create_event_or_raise, data)
        return {"message": "Event creation queued", "job": job}

    result = await run_in_threadpool(create_event_or_raise, data)
    return {"message": "Event created", "event": result}


@router.post("/import/stix")
async def import_stix(
    file: UploadFile = File(...),
    publish: bool = Query(False),
    async_mode: bool = Query(False),
):
    """Import a STIX file into MISP."""
    if async_mode:
        filename = file.filename or ""
        contents = await file.read()
        job = submit_job("import-stix", import_stix_contents, contents, filename, publish)
        return {"message": "STIX import queued", "job": job}

    return await import_stix_upload(file=file, publish=publish)


@router.post("/import-custom-stix")
async def import_custom_stix(
    payload: Dict[str, Any],
    publish: bool = Query(True),
    async_mode: bool = Query(False),
):
    """Import a custom STIX-like JSON payload into MISP."""
    if async_mode:
        job = submit_job("import-custom-stix", import_custom_stix_payload, payload, publish)
        return {"message": "Custom STIX import queued", "job": job}

    return await run_in_threadpool(import_custom_stix_payload, payload, publish)
