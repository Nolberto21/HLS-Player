"""/debug/db."""
import os

from fastapi import APIRouter

from hls_core import (
    DB_PATH, MEDIA_DIR, CACHE_DIR,
    count_by_status, list_videos, get_todus,
)
from ..deps import _run_blocking

router = APIRouter()


@router.get("/debug/db")
async def debug_db():
    info = {
        "db_path": str(DB_PATH),
        "db_exists": DB_PATH.exists(),
        "db_size_mb": round(DB_PATH.stat().st_size / (1024 * 1024), 2) if DB_PATH.exists() else 0,
        "media_dir_entries": len(list(MEDIA_DIR.iterdir())) if MEDIA_DIR.exists() else 0,
        "cache_mp4_entries": len(list(CACHE_DIR.iterdir())) if CACHE_DIR.exists() else 0,
        "cwd": os.getcwd(),
        "py_file": __file__,
    }
    try:
        info["count_by_status"] = await _run_blocking(count_by_status)
        _, total = await _run_blocking(list_videos, 0)
        info["total_videos"] = total
        todus = get_todus()
        info["todus"] = {
            "default_host": todus.default_host,
            "public_base": todus.public_base,
            "hls_prefix": todus.hls_prefix,
            "stickers_base": todus.stickers_base,
            "stream_base": todus.stream_base,
        }
    except Exception as e:
        info["error"] = f"{type(e).__name__}: {e}"
    return info