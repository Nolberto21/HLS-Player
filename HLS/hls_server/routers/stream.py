"""/stream/* y /api/playback."""
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse

import hls_core
from hls_core import MEDIA_DIR, build_master_text, read_db_one, set_playback_position
from ..deps import _run_blocking

router = APIRouter()


@router.get("/stream/{media_id}/master.m3u8")
async def get_master(media_id: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media:
        raise HTTPException(404, "Media not found")
    if media.get("status") != "completed":
        raise HTTPException(425, "Media still processing")

    text = build_master_text(media)
    if text:
        return Response(
            text,
            media_type="application/vnd.apple.mpegurl",
            headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"},
        )

    if media.get("hls_local_borrado"):
        raise HTTPException(404, "HLS local borrado y no hay todus_hls disponible")
    master_path = MEDIA_DIR / media["internal_id"] / "master.m3u8"
    if not master_path.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(
        master_path,
        media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"},
    )


@router.get("/stream/{media_id}/{quality}/playlist.m3u8")
async def get_quality_playlist(media_id: str, quality: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media or media.get("status") != "completed":
        raise HTTPException(404, "Not found")
    if quality not in media.get("qualities", []):
        raise HTTPException(404, "Quality not found")
    if media.get("hls_local_borrado"):
        raise HTTPException(404, "HLS local borrado (usar ToDus)")
    qp = MEDIA_DIR / media["internal_id"] / quality / "playlist.m3u8"
    if not qp.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(
        qp,
        media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"},
    )


@router.get("/stream/{media_id}/{quality}/{segment}")
async def get_segment(media_id: str, quality: str, segment: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media or media.get("status") != "completed":
        raise HTTPException(404, "Not found")
    if media.get("hls_local_borrado"):
        raise HTTPException(404, "HLS local borrado (usar ToDus)")
    sp = MEDIA_DIR / media["internal_id"] / quality / segment
    if not sp.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(
        sp,
        media_type="video/MP2T",
        headers={"Cache-Control": "public, max-age=3600",
                 "Access-Control-Allow-Origin": "*"},
    )


@router.post("/api/playback/{media_id}")
async def report_playback(media_id: str, request: Request):
    """Heartbeat del reproductor: posición actual del video.

    Permite al watcher de ToDus reparar SOLO desde `posición − 60 s`
    hasta el final en vez de resubir todo el HLS, evitando tráfico
    extra y manteniendo la reproducción continua.
    """
    media = await _run_blocking(read_db_one, media_id)
    if not media:
        raise HTTPException(404, "Media not found")
    payload = await request.json()
    position = payload.get("position")
    if position is None:
        raise HTTPException(400, "position requerido")
    quality = payload.get("quality")
    playing = bool(payload.get("playing", True))
    set_playback_position(media_id, position, quality, playing)
    return {
        "status": "ok",
        "position": float(position),
        "playing": playing,
        "buffer_seconds": hls_core.PLAYBACK_REPAIR_BUFFER_SECONDS,
    }