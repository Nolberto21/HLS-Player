"""/download/* y pre-generación de MP4."""
import threading
import urllib.parse
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

import hls_core
from hls_core import (
    MEDIA_DIR, CACHE_DIR,
    read_db_one, generar_mp4_desde_hls,
)
from ..deps import _run_blocking

router = APIRouter()


def _content_disposition(filename: str) -> str:
    ascii_fb = "".join(c if ord(c) < 128 else "_" for c in filename)
    ascii_fb = ascii_fb.replace('"', "_").replace("\\", "_")
    utf8 = urllib.parse.quote(filename, safe="")
    return f'attachment; filename="{ascii_fb}"; filename*=UTF-8\'\'{utf8}'


@router.get("/download/{media_id}")
async def get_download_info(media_id: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media or media.get("status") != "completed":
        raise HTTPException(404, "Not found")
    qualities = media.get("qualities", [])
    iid = media["internal_id"]
    hls_local_borrado = bool(media.get("hls_local_borrado"))
    qs, ma = {}, {}
    for q in qualities:
        cp = CACHE_DIR / f"{media_id}_{q}.mp4"
        if cp.exists() and cp.stat().st_size > 1000:
            qs[q] = round(cp.stat().st_size / (1024 * 1024), 2)
            ma[q] = True
        else:
            qd = MEDIA_DIR / iid / q
            if not hls_local_borrado and qd.exists() and list(qd.glob("*.ts")):
                qs[q] = round(sum(f.stat().st_size for f in qd.glob("*.ts")) / (1024 * 1024), 2)
                ma[q] = False
            else:
                qs[q] = 0
                ma[q] = False
    return {
        "media_id": media_id,
        "original_filename": media.get("original_filename"),
        "display_name": media.get("display_name") or Path(
            media.get("original_filename", media_id)).stem,
        "qualities": qualities,
        "quality_sizes": qs,
        "mp4_available": ma,
        "mp4_ready": media.get("mp4_ready", False),
        "description": media.get("description", ""),
        "hls_local_borrado": hls_local_borrado,
    }


@router.get("/download/{media_id}/{quality}")
async def download_video_as_mp4(media_id: str, quality: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media or media.get("status") != "completed":
        raise HTTPException(404, "Not found")
    if quality not in media.get("qualities", []):
        raise HTTPException(404, "Quality not found")
    iid = media["internal_id"]
    base = (hls_core._sanitize(media.get("display_name"))
            or hls_core._sanitize(Path(media.get("original_filename", media_id)).stem)
            or media_id)
    dfn = f"{base}_{quality}.mp4"
    cp = CACHE_DIR / f"{media_id}_{quality}.mp4"
    if cp.exists() and cp.stat().st_size > 1000:
        return FileResponse(
            cp, media_type="video/mp4", filename=dfn,
            headers={"Content-Disposition": _content_disposition(dfn),
                     "Cache-Control": "public, max-age=86400"},
        )
    if media.get("hls_local_borrado"):
        raise HTTPException(
            404,
            "MP4 no disponible en caché y HLS local borrado (ToDus no permite generar MP4 desde aquí)"
        )
    mp4_path = await _run_blocking(generar_mp4_desde_hls, media_id, iid, quality)
    if not mp4_path or not Path(mp4_path).exists():
        raise HTTPException(503, "Generando MP4, intenta de nuevo")
    return FileResponse(
        mp4_path, media_type="video/mp4", filename=dfn,
        headers={"Content-Disposition": _content_disposition(dfn),
                 "Cache-Control": "public, max-age=86400"},
    )


@router.post("/download/pre-generate/{media_id}")
async def pre_generate_mp4(media_id: str):
    media = await _run_blocking(read_db_one, media_id)
    if not media or media.get("status") != "completed":
        raise HTTPException(404, "Not found")
    if media.get("hls_local_borrado"):
        raise HTTPException(409, "HLS local borrado: no se pueden pre-generar MP4")
    iid = media["internal_id"]
    qualities = media.get("qualities", [])

    def _gen():
        for q in qualities:
            try:
                generar_mp4_desde_hls(media_id, iid, q)
            except Exception:
                pass

    threading.Thread(target=_gen, daemon=True).start()
    return {"message": f"Pre-generando {len(qualities)} calidades",
            "qualities": qualities}