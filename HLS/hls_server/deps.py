"""Estado compartido: locks, jobs ToDus y helper _run_blocking."""
import asyncio
import threading
from datetime import datetime


_TODUS_REPAIR_LOCK = asyncio.Lock()
_TODUS_JOBS_LOCK = threading.Lock()
_TODUS_JOBS = {}
_TODUS_STATUS_CACHE = {}


def _set_todus_job(media_id: str, **fields):
    with _TODUS_JOBS_LOCK:
        job = dict(_TODUS_JOBS.get(media_id) or {})
        job.update(fields)
        job["updated_at"] = datetime.utcnow().isoformat()
        _TODUS_JOBS[media_id] = job


def _get_todus_job(media_id: str):
    with _TODUS_JOBS_LOCK:
        return dict(_TODUS_JOBS.get(media_id) or {})


async def _run_blocking(func, *args, **kwargs):
    """Ejecuta una función bloqueante (SQLite, requests/S3, ffmpeg) fuera del event loop."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: func(*args, **kwargs))