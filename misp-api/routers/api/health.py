"""Health-check routes for the API process and the configured MISP connection."""

from fastapi import APIRouter, HTTPException

from clients.misp_client import misp

router = APIRouter()


@router.get("/health")
def health():
    """Basic liveness probe."""
    return {"status": "ok"}


@router.get("/health/misp")
def health_misp():
    """Check whether MISP is reachable."""
    try:
        version_info = misp.direct_call("servers/getVersion")
        return {
            "status": "ok",
            "misp": "reachable",
            "version": version_info,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
