"""/api/todus/* — subida y borrado manual en ToDus."""
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from hls_core import (
    read_db_one, update_video,
    subir_hls_a_todus, borrar_hls_de_todus,
    resubir_calidad_hls_a_todus,
)
from ..deps import (
    _TODUS_JOBS_LOCK,
    _TODUS_JOBS,
    _TODUS_STATUS_CACHE,
    _get_todus_job,
    _run_blocking,
    _set_todus_job,
)

router = APIRouter()


@router.post("/api/todus/upload/{media_id}")
async def subir_a_todus_endpoint(media_id: str, request: Request):
    media = await _run_blocking(read_db_one, media_id)
    if not media or media.get("status") != "completed":
        raise HTTPException(404, "Media not found or not completed")

    force = request.query_params.get("force", "").lower() in ("1", "true", "yes")

    if media.get("todus_hls") and not force:
        return {"status": "already", "todus_hls": media["todus_hls"]}

    if media.get("hls_local_borrado"):
        raise HTTPException(409, "HLS local borrado: no se puede subir a ToDus")

    display = (media.get("display_name")
               or Path(media.get("original_filename", media_id)).stem)

    _set_todus_job(
        media_id, status="uploading", action="upload" if not force else "resubir",
        message="Subiendo archivos a ToDus", archivos_subidos=0,
    )

    def _upload_progress(done, total, filename):
        _set_todus_job(
            media_id, status="uploading", action="upload" if not force else "resubir",
            message=f"Subiendo archivo {done}/{total}: {filename}",
            archivos_subidos=done, archivos_total=total,
        )

    try:
        info = await _run_blocking(subir_hls_a_todus, media_id, display, _upload_progress)
        if not info:
            _set_todus_job(media_id, status="error", message="No se pudo subir a ToDus")
            raise HTTPException(500, "No se pudo subir a ToDus (revisa la consola)")
        await _run_blocking(update_video, media_id, todus_hls=info, hls_source="todus", hls_local_borrado=False)
        _TODUS_STATUS_CACHE.pop(media_id, None)
        _set_todus_job(
            media_id, status="completed",
            message="Resubida completada" if force else "Subida completada",
            archivos_subidos=info.get("archivos_subidos", 0), action="resubir" if force else "upload",
        )
        return {"status": "ok", "todus_hls": info}
    except HTTPException:
        raise
    except Exception as e:
        _set_todus_job(media_id, status="error", message="Error durante la subida", error=str(e))
        raise HTTPException(500, str(e))


@router.post("/api/todus/upload/{media_id}/{quality}")
async def resubir_calidad_a_todus(media_id: str, quality: str, request: Request):
    media = await _run_blocking(read_db_one, media_id)
    if not media or media.get("status") != "completed":
        raise HTTPException(404, "Media not found or not completed")
    if quality not in media.get("qualities", []):
        raise HTTPException(404, "Quality not found")
    if not media.get("todus_hls"):
        raise HTTPException(409, "Este video todavía no está subido a ToDus")
    if media.get("hls_local_borrado"):
        raise HTTPException(409, "HLS local borrado: no se puede resubir")

    current_job = _get_todus_job(media_id)
    if current_job.get("status") in ("uploading", "checking", "repairing"):
        raise HTTPException(409, "Ya hay una subida o reparación en curso para este video")

    # Nuevo: permitir resubida parcial desde la posición actual
    since_playback = (
        request.query_params.get("since_playback", "").lower() in ("1", "true", "yes")
    )
    from_seconds = None
    current_position = None
    if since_playback:
        from hls_core import get_playback_position, PLAYBACK_REPAIR_BUFFER_SECONDS
        pos = get_playback_position(media_id)
        if pos is not None:
            from_seconds = max(0.0, pos - PLAYBACK_REPAIR_BUFFER_SECONDS)
            current_position = pos

    _TODUS_STATUS_CACHE.pop(media_id, None)
    _set_todus_job(
        media_id, status="uploading", action="resubir_calidad", quality=quality,
        message=(f"Resubida {'parcial' if from_seconds is not None else 'completa'} "
                 f"de {quality}"),
        archivos_subidos=0,
    )

    def _progress(done, total, filename):
        _set_todus_job(
            media_id, status="uploading", action="resubir_calidad", quality=quality,
            message=f"Resubiendo {quality}: archivo {done}/{total} ({filename})",
            archivos_subidos=done, archivos_total=total,
        )

    try:
        result = await _run_blocking(
            resubir_calidad_hls_a_todus,
            media_id, quality, _progress, from_seconds, current_position,
        )
        await _run_blocking(update_video, media_id, hls_source="todus")
        _TODUS_STATUS_CACHE.pop(media_id, None)
        _set_todus_job(
            media_id, status="completed", action="resubir_calidad", quality=quality,
            message=f"Calidad {quality} resubida ({result['files_uploaded']} archivos)",
            archivos_subidos=result["files_uploaded"], archivos_total=result["files_uploaded"],
        )
        return {"status": "ok", **result}
    except Exception as e:
        _set_todus_job(
            media_id, status="error", action="resubir_calidad", quality=quality,
            message=f"Error resubiendo {quality}", error=str(e),
        )
        raise HTTPException(409 if isinstance(e, ValueError) else 500, str(e))

@router.delete("/api/todus/{media_id}")
async def borrar_de_todus(media_id: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media:
        raise HTTPException(404, "Media not found")
    if not media.get("todus_hls"):
        return {"status": "not_in_todus", "borrados": 0}

    borrados = await _run_blocking(borrar_hls_de_todus, media)
    await _run_blocking(update_video, media_id, todus_hls=None, hls_source="local")
    _TODUS_STATUS_CACHE.pop(media_id, None)
    with _TODUS_JOBS_LOCK:
        _TODUS_JOBS.pop(media_id, None)
    return {"status": "ok", "borrados": borrados}