"""/list, /status/{id}, /progress/{id}, /api/media/{id}/hls-status."""
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException


import hls_core
from hls_core import (
    MEDIA_DIR, CACHE_DIR, RUNTIME,
    read_db_one, update_video, list_videos,
    verificar_todus_video, get_playback_position,
)
from ..deps import _TODUS_STATUS_CACHE, _get_todus_job, _run_blocking

router = APIRouter()


@router.get("/list")
async def list_media(limit: int = 0, offset: int = 0):
    videos, total = await _run_blocking(list_videos, limit, offset)
    media_list = []

    for mid, data in videos:
        qs = data.get("quality_sizes", {})
        th = data.get("total_hls_size_mb", 0)
        ms, ma = {}, {}
        hls_local_borrado = bool(data.get("hls_local_borrado"))

        if (data.get("status") == "completed"
                and not qs
                and not hls_local_borrado):
            iid = data.get("internal_id")
            calc = {}
            total_hls = 0
            for q in data.get("qualities", []):
                qd = MEDIA_DIR / iid / q
                if qd.exists():
                    ts_list = list(qd.glob("*.ts"))
                    if ts_list:
                        sz = round(sum(f.stat().st_size for f in ts_list) / (1024 * 1024), 2)
                        calc[q] = sz
                        total_hls += sz
                    else:
                        calc[q] = 0
                else:
                    calc[q] = 0
            if calc:
                qs = calc
                th = round(total_hls, 2)
                await _run_blocking(update_video, mid, quality_sizes=qs, total_hls_size_mb=th)

        if data.get("status") == "completed":
            for q in data.get("qualities", []):
                cp = CACHE_DIR / f"{mid}_{q}.mp4"
                if cp.exists() and cp.stat().st_size > 1000:
                    ms[q] = round(cp.stat().st_size / (1024 * 1024), 2)
                    ma[q] = True
                else:
                    ms[q] = 0
                    ma[q] = False

        media_list.append({
            "media_id": mid,
            "filename": data.get("original_filename"),
            "display_name": data.get("display_name") or Path(
                data.get("original_filename", mid)).stem,
            "status": data.get("status"),
            "codec": data.get("codec", "Unknown"),
            "compression": data.get("compression_profile", RUNTIME.compression_profile),
            "upload_time": data.get("upload_time"),
            "file_size_mb": data.get("file_size_mb"),
            "qualities": data.get("qualities", []),
            "description": data.get("description", ""),
            "quality_sizes": qs,
            "mp4_sizes": ms,
            "mp4_available": ma,
            "mp4_ready": data.get("mp4_ready", False),
            "total_hls_size_mb": th,
            "telegram_uploads": data.get("telegram_uploads", {}),
            "hls_source": data.get("hls_source", "local"),
            "hls_local_borrado": hls_local_borrado,
            "en_todus": bool(data.get("todus_hls")),
            "todus_carpeta": (data.get("todus_hls") or {}).get("carpeta_video"),
            "todus_host": (data.get("todus_hls") or {}).get("host"),
        })

    return {"total": total, "returned": len(media_list), "media": media_list}


@router.get("/status/{media_id}")
async def get_status(media_id: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media:
        raise HTTPException(404, "Media not found")

    response = {
        "media_id": media_id,
        "status": media.get("status", "unknown"),
        "codec": media.get("codec", "Unknown"),
        "compression_profile": media.get("compression_profile", RUNTIME.compression_profile),
        "original_filename": media.get("original_filename"),
        "display_name": media.get("display_name") or Path(
            media.get("original_filename", media_id)).stem,
        "upload_time": media.get("upload_time"),
        "file_size_mb": media.get("file_size_mb"),
        "description": media.get("description", ""),
        "mp4_ready": media.get("mp4_ready", False),
        "mp4_sizes": media.get("mp4_sizes", {}),
        "telegram_uploads": media.get("telegram_uploads", {}),
        "hls_source": media.get("hls_source", "local"),
        "hls_local_borrado": bool(media.get("hls_local_borrado")),
        "todus_hls": media.get("todus_hls"),
        "en_todus": bool(media.get("todus_hls")),
    }

    if media.get("status") == "completed":
        response["qualities"] = media.get("qualities", [])
        response["stream_url"] = f"/player?video={media_id}"
        response["master_playlist"] = f"/stream/{media_id}/master.m3u8"

        quality_sizes = media.get("quality_sizes")
        if quality_sizes is None and not media.get("hls_local_borrado"):
            iid = media.get("internal_id")
            quality_sizes = {}
            total_hls = 0
            for q in media.get("qualities", []):
                qd = MEDIA_DIR / iid / q
                sz = (sum(f.stat().st_size for f in qd.glob("*.ts")) / (1024 * 1024)
                      if qd.exists() and list(qd.glob("*.ts")) else 0)
                total_hls += sz
                quality_sizes[q] = round(sz, 2)
            response["total_hls_size_mb"] = round(total_hls, 2)
            await _run_blocking(update_video, media_id, quality_sizes=quality_sizes, total_hls_size_mb=round(total_hls, 2))
        else:
            response["total_hls_size_mb"] = media.get("total_hls_size_mb", 0)
            if quality_sizes is None:
                quality_sizes = {}

        mp4_available = {}
        for q in media.get("qualities", []):
            cp = CACHE_DIR / f"{media_id}_{q}.mp4"
            mp4_available[q] = cp.exists() and cp.stat().st_size > 1000
        response["quality_sizes"] = quality_sizes
        response["mp4_available"] = mp4_available
    elif media.get("status") == "error":
        response["error"] = media.get("error", "Unknown error")

    return response


@router.get("/api/media/{media_id}/hls-status")
async def get_hls_status(media_id: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media:
        raise HTTPException(404, "Media not found")

    position = get_playback_position(media_id)
    playback = {
        "position": position,
        "active": position is not None,
        "repair_scope": (max(0.0, position - hls_core.PLAYBACK_REPAIR_BUFFER_SECONDS)
                         if position is not None else None),
    }

    qualities = media.get("qualities", [])
    local_root = MEDIA_DIR / (media.get("internal_id") or "")
    local = {"available": False, "files": 0, "bytes": 0, "qualities": {}}
    if not media.get("hls_local_borrado") and local_root.is_dir():
        for quality in qualities:
            quality_dir = local_root / quality
            files = list(quality_dir.glob("*.ts")) if quality_dir.is_dir() else []
            playlist = quality_dir / "playlist.m3u8"
            count = len(files) + int(playlist.is_file())
            size = sum(f.stat().st_size for f in files if f.is_file())
            if playlist.is_file():
                size += playlist.stat().st_size
            local["qualities"][quality] = {"available": count > 0, "files": count, "bytes": size}
            local["files"] += count
            local["bytes"] += size
        local["available"] = local["files"] > 0 or (local_root / "master.m3u8").is_file()
        if (local_root / "master.m3u8").is_file():
            local["files"] += 1
            local["bytes"] += (local_root / "master.m3u8").stat().st_size

    job = _get_todus_job(media_id) or media.get("todus_upload_progress") or {}
    remote = {"status": "not_uploaded", "available": False, "verified": False,
              "files": 0, "qualities_ok": [], "qualities_missing": []}
    if job.get("status") in ("uploading", "checking", "repairing"):
        remote.update(status=job["status"], message=job.get("message"))
    elif media.get("todus_hls"):
        cached = _TODUS_STATUS_CACHE.get(media_id)
        if cached and (datetime.utcnow() - cached["at"]).total_seconds() < 15:
            verification = cached["data"]
        else:
            verification = await _run_blocking(verificar_todus_video, media)
            _TODUS_STATUS_CACHE[media_id] = {"at": datetime.utcnow(), "data": verification}
        state = verification.get("estado", "error")
        remote.update(
            status={"ok": "available", "parcial": "partial", "ausente": "missing",
                    "error": "unreachable", "sin_info": "missing"}.get(state, state),
            available=state == "ok",
            verified=state != "error",
            files=verification.get("archivos_bucket", 0),
            master_exists=verification.get("master_existe", False),
            qualities_ok=verification.get("calidades_ok", []),
            qualities_missing=verification.get("calidades_faltantes", []),
            error=verification.get("error"),
        )
    if job:
        remote["job"] = job
        if job.get("status") in ("uploading", "checking", "repairing"):
            remote["status"] = job["status"]
            remote["message"] = job.get("message") or (
                f"{job.get('done', 0)}/{job.get('total', 0)} archivos procesados"
            )
    return {
        "media_id": media_id,
        "status": media.get("status"),
        "local": local,
        "remote": remote,
        "hls_local_borrado": bool(media.get("hls_local_borrado")),
        "checked_at": datetime.utcnow().isoformat(),
        "playback": playback,
    }


@router.get("/progress/{media_id}")
async def get_progress(media_id: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media:
        raise HTTPException(404, "Media not found")
    status = media.get("status", "unknown")

    if status == "completed":
        mp4_sizes = media.get("mp4_sizes", {})
        return {
            "media_id": media_id, "status": "completed", "progress": 100,
            "message": "Completado",
            "mp4_ready": media.get("mp4_ready", False),
            "mp4_generados": sum(1 for s in mp4_sizes.values() if s > 0),
            "mp4_total": len(media.get("qualities", [])),
        }
    elif status == "error":
        return {"media_id": media_id, "status": "error",
                "error": media.get("error", "Error")}
    elif status == "processing":
        ff = media.get("ffmpeg_progress") or {}
        return {
            "media_id": media_id, "status": "processing",
            "progress": ff.get("porcentaje_global", 0),
            "calidad_actual": ff.get("calidad_nombre", "Iniciando..."),
            "calidad_index": ff.get("calidad_actual", 0),
            "total_calidades": ff.get("total_calidades", len(RUNTIME.calidades)),
            "etapa": ff.get("etapa", "Preparando..."),
            "tiempo_actual": ff.get("tiempo_actual", 0),
            "total_duracion": ff.get("total_duracion", 0),
            "fps": ff.get("fps", 0),
            "actualizado": ff.get("actualizado", datetime.utcnow().isoformat()),
        }
    return {"media_id": media_id, "status": status, "progress": 0}