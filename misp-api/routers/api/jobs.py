"""REST API routes for background job status."""

from fastapi import APIRouter

from services.job_service import get_job

router = APIRouter()


@router.get("/{job_id}")
def get_background_job(job_id: str):
    """Return status, result, or error for a queued background job."""
    return get_job(job_id)
