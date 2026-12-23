"""In-process background job registry for long-running MISP operations."""

import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict

from fastapi import HTTPException


MAX_WORKERS = int(os.getenv("MISP_API_JOB_WORKERS", "4"))
MAX_JOBS = int(os.getenv("MISP_API_MAX_JOBS", "512"))

_executor = ThreadPoolExecutor(max_workers=MAX_WORKERS, thread_name_prefix="misp-api-job")
_jobs: Dict[str, Dict[str, Any]] = {}
_lock = threading.RLock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _trim_jobs() -> None:
    if len(_jobs) < MAX_JOBS:
        return

    finished = [
        (job_id, job)
        for job_id, job in _jobs.items()
        if job.get("status") in {"completed", "failed"}
    ]
    if not finished:
        return

    finished.sort(key=lambda item: item[1].get("updated_at", ""))
    _jobs.pop(finished[0][0], None)


def submit_job(operation: str, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Submit work to the background executor and return the public job record."""
    job_id = str(uuid.uuid4())
    job = {
        "id": job_id,
        "operation": operation,
        "status": "queued",
        "created_at": _now(),
        "updated_at": _now(),
        "result": None,
        "error": None,
    }

    with _lock:
        _trim_jobs()
        _jobs[job_id] = job

    def run_job() -> None:
        with _lock:
            _jobs[job_id]["status"] = "running"
            _jobs[job_id]["updated_at"] = _now()

        try:
            result = func(*args, **kwargs)
            with _lock:
                _jobs[job_id]["status"] = "completed"
                _jobs[job_id]["result"] = result
                _jobs[job_id]["updated_at"] = _now()
        except Exception as exc:
            error = getattr(exc, "detail", None) or str(exc)
            with _lock:
                _jobs[job_id]["status"] = "failed"
                _jobs[job_id]["error"] = {
                    "message": error,
                    "type": exc.__class__.__name__,
                }
                _jobs[job_id]["updated_at"] = _now()

    _executor.submit(run_job)
    return get_job(job_id)


def get_job(job_id: str) -> Dict[str, Any]:
    """Return a job record or raise 404."""
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return dict(job)
