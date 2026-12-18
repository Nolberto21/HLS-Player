"""DELETE /media/{id} — borrado local y/o ToDus."""
import shutil

from fastapi import APIRouter, HTTPException

from hls_core import (
    MEDIA_DIR, CACHE_DIR,
    read_db_one, update_video, delete_video_db,
    borrar_hls_de_todus,
)
from ..deps import _run_blocking

router = APIRouter()


@router.delete("/media/{media_id}")
async def delete_media(media_id: str, source: str = "all"):
    media = await _run_blocking(read_db_one, media_id)
    if not media:
        raise HTTPException(404, "Media not found")

    deleted_todus = 0
    deleted_local = False

    if source in ("all", "todus"):
        if media.get("todus_hls"):
            try:
                deleted_todus = await _run_blocking(borrar_hls_de_todus, media)
            except Exception as e:
                print(f"[DELETE] ToDus: {e}")
            await _run_blocking(update_video, media_id, todus_hls=None, hls_source="local")

    if source in ("all", "local"):
        md = MEDIA_DIR / media["internal_id"]
        if md.exists():
            shutil.rmtree(md)
            deleted_local = True

        for cf in CACHE_DIR.glob(f"{media_id}_*.mp4"):
            try:
                cf.unlink()
            except Exception:
                pass

        await _run_blocking(update_video, media_id, hls_local_borrado=True)

    media_actualizado = await _run_blocking(read_db_one, media_id) or {}
    if not media_actualizado.get("todus_hls") and media_actualizado.get("hls_local_borrado"):
        await _run_blocking(delete_video_db, media_id)

    return {
        "message": "Eliminado",
        "todus_deleted": deleted_todus,
        "local_deleted": deleted_local,
    }