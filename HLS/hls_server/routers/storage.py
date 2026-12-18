"""/storage."""
from fastapi import APIRouter

from hls_core import MEDIA_DIR, list_videos
from ..deps import _run_blocking

router = APIRouter()


@router.get("/storage")
async def get_storage():
    try:
        total_bytes = 0
        if MEDIA_DIR.exists():
            for f in MEDIA_DIR.rglob("*"):
                if f.is_file():
                    total_bytes += f.stat().st_size
        total_gb = total_bytes / (1024 ** 3)
        disk_total = 15
        disk_used = round(total_gb, 2)
        disk_free = round(disk_total - disk_used, 2)
        percent = round((disk_used / disk_total) * 100, 1) if disk_total else 0

        _, count = await _run_blocking(list_videos, 0)

        return {
            "total": disk_total,
            "used": disk_used,
            "free": disk_free,
            "percent": percent,
            "bytes": total_bytes,
            "video_count": count,
        }
    except Exception:
        return {"total": 15, "used": 0, "free": 15, "percent": 0,
                "bytes": 0, "video_count": 0}