"""Verificación y reparación de HLS en ToDus."""
import tempfile
import time
from datetime import datetime
from pathlib import Path

from .paths import MEDIA_DIR
from .todus_client import get_todus
from .database import read_db_one, update_video, list_videos, _clear_field
from .todus_upload import subir_hls_a_todus
from .master import build_master_text
from .playback import (
    get_playback_position,
    PLAYBACK_REPAIR_BUFFER_SECONDS,
    _playlist_segment_times,
)


def verificar_todus_video(media: dict) -> dict:
    todus = get_todus()
    media_id = media.get("media_id", "?")
    info = media.get("todus_hls") or {}
    carpeta = info.get("carpeta_video")
    host = info.get("host") or todus.default_host

    result = {
        "media_id": media_id,
        "display_name": media.get("display_name") or media.get("original_filename") or media_id,
        "en_db": bool(info),
        "en_bucket": False,
        "master_existe": False,
        "archivos_bucket": 0,
        "calidades_db": list(info.get("qualities") or []),
        "calidades_ok": [],
        "calidades_faltantes": [],
        "base_url": info.get("base_url"),
        "carpeta_video": carpeta,
        "host": host,
        "estado": "desconocido",
    }

    if not carpeta:
        result["estado"] = "sin_info"
        return result

    try:
        prefix = f"{todus.hls_prefix}/{carpeta}/"
        master_key = f"{prefix}master.m3u8"
        result["master_existe"] = todus.exists(master_key, host=host)

        archivos = todus.list_prefix(prefix, host=host, raise_on_error=True)
        result["archivos_bucket"] = len(archivos)
        keys = {f.get("Key", "") for f in archivos}
        result["en_bucket"] = bool(keys) and result["master_existe"]

        # Reparación parcial: si hay heartbeat reciente, ignorar los segmentos
        # anteriores a (posición − buffer) al calcular faltantes.
        position = get_playback_position(media_id)
        from_seconds = (
            max(0.0, position - PLAYBACK_REPAIR_BUFFER_SECONDS)
            if position is not None else None
        )

        archivos_faltantes = []
        for q in result["calidades_db"]:
            prefix_q = f"{prefix}{carpeta}_{q}/"
            playlist = f"{prefix_q}playlist.m3u8"
            quality_dir = MEDIA_DIR / (media.get("internal_id") or "") / q
            playlist_local = quality_dir / "playlist.m3u8"

            if from_seconds is not None and playlist_local.is_file():
                seg_times = _playlist_segment_times(playlist_local)
                if seg_times:
                    requeridos_locales = {
                        f"{prefix_q}{fname}"
                        for fname, start, dur in seg_times
                        if start + dur > from_seconds
                    }
                    requeridos_locales.add(playlist)
                else:
                    segmentos = {
                        f"{prefix_q}{f.name}"
                        for f in sorted(quality_dir.glob("*.ts"))
                    }
                    requeridos_locales = set(segmentos)
                    requeridos_locales.add(playlist)
            else:
                segmentos = {
                    f"{prefix_q}{f.name}"
                    for f in sorted(quality_dir.glob("*.ts"))
                }
                requeridos_locales = set(segmentos)
                requeridos_locales.add(playlist)

            faltantes = requeridos_locales - keys
            tiene_playlist = playlist in keys
            tiene_segmentos = any(
                k.startswith(prefix_q) and k.endswith(".ts") for k in keys
            )
            archivos_faltantes.extend(sorted(faltantes))
            if tiene_playlist and tiene_segmentos and not faltantes:
                result["calidades_ok"].append(q)
            else:
                result["calidades_faltantes"].append(q)

        result["archivos_faltantes"] = archivos_faltantes

        if result["en_bucket"] and not result["calidades_faltantes"]:
            result["estado"] = "ok"
        elif result["en_bucket"] or result["archivos_bucket"] > 0:
            result["estado"] = "parcial"
        else:
            result["estado"] = "ausente"
    except Exception as e:
        result["error"] = str(e)
        result["estado"] = "error"

    return result


def reparar_hls_todus(media_id: str, progress_callback=None,
                      from_seconds: float | None = None,
                      current_position: float | None = None,
                      only_quality: str | None = None) -> dict:
    """Sube a ToDus los archivos HLS locales que falten.

    Si `from_seconds` no es None, solo se reparan los segmentos cuyo final
    sea posterior a ese segundo (reparación parcial). El master y las
    playlists se reparan siempre que falten (son archivos pequeños).
    `current_position` permite priorizar los segmentos futuros sobre el
    buffer detrás de la posición actual.
    `only_quality` limita la reparación a una sola calidad (la que se está
    reproduciendo).
    """
    media = read_db_one(media_id)
    if not media or media.get("status") != "completed":
        return {"estado": "no_disponible"}
    if media.get("hls_local_borrado"):
        return {"estado": "sin_archivos_locales"}

    info = media.get("todus_hls") or {}
    display_name = (media.get("display_name")
                    or media.get("original_filename") or media_id)
    if not info.get("carpeta_video"):
        info = subir_hls_a_todus(media_id, display_name, progress_callback)
        if not info:
            return {"estado": "error", "error": "No se pudo subir el HLS a ToDus"}
        update_video(media_id, todus_hls=info, hls_source="todus")
        return {"estado": "subido", "archivos_subidos": info.get("archivos_subidos", 0)}

    todus = get_todus()
    carpeta = info["carpeta_video"]
    host = info.get("host") or todus.default_host
    prefix = f"{todus.hls_prefix}/{carpeta}/"
    internal_id = media.get("internal_id")
    if not internal_id:
        return {"estado": "sin_archivos_locales"}
    local_root = MEDIA_DIR / internal_id

    qualities = list(media.get("qualities", []))
    if only_quality:
        qualities = [q for q in qualities if q == only_quality]

    try:
        archivos_bucket = todus.list_prefix(prefix, host=host, raise_on_error=True)
        keys = {f.get("Key") for f in archivos_bucket if f.get("Key")}
    except Exception as e:
        return {"estado": "error", "error": str(e)}

    def _files_to_repair(quality_dir: Path) -> list[Path]:
        files: list[Path] = []
        playlist = quality_dir / "playlist.m3u8"
        if playlist.is_file():
            files.append(playlist)

        if from_seconds is None:
            files.extend(sorted(quality_dir.glob("*.ts")))
            return files

        seg_times = _playlist_segment_times(playlist)
        if not seg_times:
            files.extend(sorted(quality_dir.glob("*.ts")))
            return files

        pos = current_position if current_position is not None else from_seconds
        future, behind = [], []
        for fname, start, dur in seg_times:
            if start + dur <= from_seconds:
                continue
            seg = quality_dir / fname
            if not seg.is_file():
                continue
            (future if start >= pos else behind).append((start, seg))

        future.sort(key=lambda x: x[0])
        behind.sort(key=lambda x: x[0])
        files.extend(seg for _, seg in future)
        files.extend(seg for _, seg in behind)
        return files

    subidos = 0
    errores = []
    calidades_ok = []
    master_key = f"{prefix}master.m3u8"

    total_archivos = int(master_key not in keys)
    for quality in qualities:
        quality_dir = local_root / quality
        if not quality_dir.is_dir():
            continue
        for local_file in _files_to_repair(quality_dir):
            if f"{prefix}{carpeta}_{quality}/{local_file.name}" not in keys:
                total_archivos += 1

    procesados = 0

    def subir_archivo(local_path: Path, path: str, filename: str):
        nonlocal procesados, subidos
        try:
            resultado = todus.upload_to_user(
                owner_id=0, uploader_id=0, local_path=str(local_path),
                path=path, original_name=filename, host=host,
            )
            if resultado.success:
                keys.add(resultado.key)
                subidos += 1
            else:
                errores.append(f"{filename}: {resultado.error or 'error de subida'}")
        except Exception as e:
            errores.append(f"{filename}: {e}")
        finally:
            procesados += 1
            if progress_callback:
                try:
                    progress_callback(procesados, total_archivos, filename)
                except Exception:
                    pass
            update_video(media_id, todus_upload_progress={
                "status": "repairing", "action": "repair",
                "done": procesados, "total": total_archivos,
                "filename": filename, "updated_at": datetime.utcnow().isoformat(),
                "parcial": from_seconds is not None,
                "only_quality": only_quality,
            })

    if master_key not in keys:
        media_para_master = dict(media)
        media_para_master["todus_hls"] = {
            **info, "qualities": list(qualities),
        }
        master_text = build_master_text(media_para_master)
        if master_text:
            tmp_master = Path(tempfile.gettempdir()) / f"master_{media_id}.m3u8"
            try:
                tmp_master.write_text(master_text, encoding="utf-8")
                subir_archivo(tmp_master, carpeta, "master.m3u8")
            finally:
                try:
                    tmp_master.unlink()
                except OSError:
                    pass
        else:
            errores.append("No se pudo generar master.m3u8")

    for quality in qualities:
        quality_dir = local_root / quality
        remote_quality_dir = f"{carpeta}_{quality}"
        playlist_key = f"{prefix}{remote_quality_dir}/playlist.m3u8"
        remote_quality_prefix = f"{prefix}{remote_quality_dir}/"

        if not quality_dir.is_dir():
            remote_has_segments = any(
                key.startswith(remote_quality_prefix) and key.endswith(".ts")
                for key in keys
            )
            if playlist_key in keys and remote_has_segments:
                calidades_ok.append(quality)
            else:
                errores.append(f"No existe la calidad local {quality}")
            continue

        playlist = quality_dir / "playlist.m3u8"
        for local_file in _files_to_repair(quality_dir):
            key = f"{prefix}{remote_quality_dir}/{local_file.name}"
            if key not in keys:
                subir_archivo(local_file, f"{carpeta}/{remote_quality_dir}", local_file.name)
                time.sleep(0.05)

        if from_seconds is not None:
            if playlist_key in keys:
                calidades_ok.append(quality)
            else:
                errores.append(f"Falta playlist para {quality}")
        else:
            tiene_segmentos = any(
                key.startswith(remote_quality_prefix) and key.endswith(".ts")
                for key in keys
            )
            if playlist_key in keys and tiene_segmentos:
                calidades_ok.append(quality)
            elif not playlist.is_file() and playlist_key not in keys:
                errores.append(f"Falta playlist local y remota para {quality}")
            elif not list(quality_dir.glob("*.ts")) and not tiene_segmentos:
                errores.append(f"No hay segmentos locales ni remotos para {quality}")

    if subidos:
        update_video(media_id, todus_hls=info, hls_source="todus")
    _clear_field(media_id, "todus_upload_progress")

    master_ok = master_key in keys
    if from_seconds is not None:
        estado = "ok" if not errores else "parcial"
    else:
        if master_ok and len(calidades_ok) == len(qualities):
            estado = "ok"
        elif keys:
            estado = "parcial"
        else:
            estado = "ausente"

    result = {
        "estado": estado,
        "archivos_subidos": subidos,
        "parcial": from_seconds is not None,
        "from_seconds": from_seconds,
        "current_position": current_position,
        "only_quality": only_quality,
    }
    if errores:
        result["errores"] = errores[:10]
    return result


def verificar_todos_todus(solo_marcados: bool = False, sync_db: bool = False) -> dict:
    videos, total = list_videos(limit=0)
    resultados = []

    for media_id, media in videos:
        if solo_marcados and not media.get("todus_hls"):
            continue
        resultados.append(verificar_todus_video(media))

    resumen = {
        "total_db": total,
        "revisados": len(resultados),
        "ok": sum(1 for r in resultados if r["estado"] == "ok"),
        "parcial": sum(1 for r in resultados if r["estado"] == "parcial"),
        "ausente": sum(1 for r in resultados if r["estado"] == "ausente"),
        "sin_info": sum(1 for r in resultados if r["estado"] == "sin_info"),
        "error": sum(1 for r in resultados if r["estado"] == "error"),
    }

    if sync_db:
        corregidos = 0
        for r in resultados:
            mid = r["media_id"]
            if r["estado"] == "ausente":
                update_video(mid, todus_hls=None, hls_source="local")
                corregidos += 1
            elif r["estado"] == "parcial" and r["calidades_ok"]:
                media = read_db_one(mid) or {}
                info = dict(media.get("todus_hls") or {})
                info["qualities"] = r["calidades_ok"]
                update_video(mid, todus_hls=info)
                corregidos += 1
        resumen["db_corregidos"] = corregidos

    return {"resumen": resumen, "resultados": resultados}
