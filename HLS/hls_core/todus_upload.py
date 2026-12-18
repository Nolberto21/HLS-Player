"""Subida de HLS a ToDus (completa y por calidad)."""
import tempfile
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from .paths import MEDIA_DIR
from .todus_client import get_todus, _hls_base_url
from .profiles import BASE_QUALITIES
from .database import read_db_one, update_video, _clear_field
from .text_utils import _safe_folder


def subir_hls_a_todus(media_id: str, display_name: str, progress_callback=None) -> dict:
    todus = get_todus()
    media = read_db_one(media_id)
    if not media:
        return {}
    internal_id = media.get("internal_id")
    if not internal_id:
        return {}

    local_root = MEDIA_DIR / internal_id
    if not local_root.exists():
        return {}

    carpeta_video = _safe_folder(
        display_name or media.get("original_filename") or media_id)
    carpeta_video = f"{carpeta_video}__{media_id[-6:]}"

    active_host = todus.default_host

    subidos = 0
    errores = []
    total_archivos = sum(
        int((local_root / q / "playlist.m3u8").is_file())
        + len(list((local_root / q).glob("*.ts")))
        for q in media.get("qualities", []) if (local_root / q).is_dir()
    ) + 1  # master.m3u8
    procesados = 0
    update_video(media_id, todus_upload_progress={
        "status": "uploading", "action": "upload", "done": 0,
        "total": total_archivos, "updated_at": datetime.utcnow().isoformat(),
    })

    def _subir(local: Path, path_rel: str, name: str):
        nonlocal procesados
        nonlocal subidos
        try:
            res = todus.upload_to_user(
                owner_id=0, uploader_id=0,
                local_path=str(local),
                path=path_rel,
                original_name=name,
                host=active_host,
            )
            if res.success:
                subidos += 1
            else:
                errores.append(f"{name}: {res.error}")
        except Exception as e:
            errores.append(f"{name}: {e}")
        finally:
            procesados += 1
            update_video(media_id, todus_upload_progress={
                "status": "uploading", "action": "upload", "done": procesados,
                "total": total_archivos, "filename": name,
                "updated_at": datetime.utcnow().isoformat(),
            })
            if progress_callback:
                try:
                    progress_callback(procesados, total_archivos, name)
                except Exception:
                    pass

    qualities_ok = []
    for q in media.get("qualities", []):
        q_dir = local_root / q
        if not q_dir.exists():
            print(f"no existe: {q_dir}")
            continue
        carpeta_calidad = f"{carpeta_video}_{q}"
        path_calidad = f"{carpeta_video}/{carpeta_calidad}"

        playlist = q_dir / "playlist.m3u8"
        if playlist.exists():
            _subir(playlist, path_calidad, "playlist.m3u8")
        for ts in sorted(q_dir.glob("*.ts")):
            _subir(ts, path_calidad, ts.name)
            time.sleep(0.05)
        if playlist.exists():
            qualities_ok.append(q)

    if not qualities_ok:
        _clear_field(media_id, "todus_upload_progress")
        print(f"[TODUS-HLS] ❌ {media_id}: no se subió ninguna calidad")
        return {}

    base_url = f"{_hls_base_url(active_host)}/{urllib.parse.quote(carpeta_video)}"
    lines = ["#EXTM3U", "#EXT-X-VERSION:4"]
    for q in qualities_ok:
        bw = next((x["bandwidth"] for x in BASE_QUALITIES if x["name"] == q), 800000)
        height = int(str(q).rstrip("p"))
        cc = urllib.parse.quote(f"{carpeta_video}_{q}")
        lines.append(
            f'#EXT-X-STREAM-INF:BANDWIDTH={bw},RESOLUTION=0x{height},'
            f'CODECS="avc1.42E01E,mp4a.40.2"'
        )
        lines.append(f"{base_url}/{cc}/playlist.m3u8")
    master_text = "\n".join(lines) + "\n"

    tmp_master = Path(tempfile.gettempdir()) / f"master_{media_id}.m3u8"
    try:
        tmp_master.write_text(master_text, encoding="utf-8")
        _subir(tmp_master, carpeta_video, "master.m3u8")
    finally:
        try:
            tmp_master.unlink()
        except Exception:
            pass

    _clear_field(media_id, "todus_upload_progress")
    if errores:
        print(f"[TODUS-HLS] ⚠️ {media_id}: {len(errores)} errores (primeros 3): {errores[:3]}")
    print(f"[TODUS-HLS] ✅ {media_id} [{active_host}]: "
          f"{subidos} archivos → {base_url}")

    return {
        "base_url": base_url,
        "prefix": carpeta_video,
        "carpeta_video": carpeta_video,
        "qualities": qualities_ok,
        "archivos_subidos": subidos,
        "errores": errores[:10],
        "host": active_host,
    }


def resubir_calidad_hls_a_todus(
    media_id: str,
    quality: str,
    progress_callback=None,
    from_seconds: float | None = None,
    current_position: float | None = None,
) -> dict:
    """Reemplaza en ToDus la playlist y los segmentos de una calidad HLS.

    Si `from_seconds` no es None, solo se resuben los segmentos cuyo final
    sea posterior a ese segundo (resubida parcial). La playlist siempre se
    resube al final (es pequeña) para que el player vea los nuevos segmentos.
    """
    todus = get_todus()
    media = read_db_one(media_id)
    if not media or media.get("status") != "completed":
        raise ValueError("Video no disponible o no completado")
    if quality not in media.get("qualities", []):
        raise ValueError(f"Calidad no disponible: {quality}")
    if media.get("hls_local_borrado"):
        raise ValueError("HLS local borrado: no se puede resubir esta calidad")

    info = media.get("todus_hls") or {}
    carpeta = info.get("carpeta_video")
    if not carpeta:
        raise ValueError("El video todavía no tiene una carpeta HLS en ToDus")

    host = info.get("host") or todus.default_host
    internal_id = media.get("internal_id")
    quality_dir = MEDIA_DIR / (internal_id or "") / quality
    playlist = quality_dir / "playlist.m3u8"
    all_segments = sorted(quality_dir.glob("*.ts")) if quality_dir.is_dir() else []
    if not playlist.is_file() or not all_segments:
        raise ValueError(f"No se encontraron playlist y segmentos locales para {quality}")

    # ─── selección de segmentos a subir ───
    from .playback import _playlist_segment_times

    if from_seconds is not None:
        seg_times = _playlist_segment_times(playlist)
        if seg_times:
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
            segments = [seg for _, seg in future] + [seg for _, seg in behind]
        else:
            segments = all_segments
    else:
        segments = all_segments

    remote_path = f"{carpeta}/{carpeta}_{quality}"
    total = len(segments) + 1
    _clear_field(media_id, "todus_upload_progress")

    refresh_token = str(int(time.time() * 1000))

    def upload(local_path: Path, filename: str, done: int):
        result = todus.upload_to_user(
            owner_id=0, uploader_id=0, local_path=str(local_path),
            path=remote_path, original_name=filename, host=host,
        )
        if not result.success:
            raise RuntimeError(f"{filename}: {result.error or 'falló la subida'}")
        progress = {
            "status": "uploading", "action": "resubir_calidad",
            "quality": quality, "done": done, "total": total,
            "filename": filename, "parcial": from_seconds is not None,
            "from_seconds": from_seconds, "current_position": current_position,
            "updated_at": datetime.utcnow().isoformat(),
        }
        update_video(media_id, todus_upload_progress=progress)
        if progress_callback:
            progress_callback(done, total, filename)

    update_video(media_id, todus_upload_progress={
        "status": "uploading", "action": "resubir_calidad",
        "quality": quality, "done": 0, "total": total,
        "parcial": from_seconds is not None,
        "updated_at": datetime.utcnow().isoformat(),
    })
    try:
        for index, segment in enumerate(segments, start=1):
            upload(segment, segment.name, index)

        playlist_lines = []
        for line in playlist.read_text(encoding="utf-8").splitlines():
            uri = line.strip()
            if uri and not uri.startswith("#"):
                parts = urllib.parse.urlsplit(uri)
                query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
                query = [(key, value) for key, value in query if key != "refresh"]
                query.append(("refresh", refresh_token))
                uri = urllib.parse.urlunsplit((
                    parts.scheme, parts.netloc, parts.path,
                    urllib.parse.urlencode(query), parts.fragment,
                ))
            playlist_lines.append(uri)

        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".m3u8", delete=False,
        ) as temp_playlist:
            temp_playlist.write("\n".join(playlist_lines) + "\n")
            temp_playlist_path = Path(temp_playlist.name)
        try:
            upload(temp_playlist_path, playlist.name, total)
        finally:
            temp_playlist_path.unlink(missing_ok=True)
    except Exception:
        _clear_field(media_id, "todus_upload_progress")
        raise

    _clear_field(media_id, "todus_upload_progress")
    return {
        "quality": quality,
        "host": host,
        "files_uploaded": total,
        "parcial": from_seconds is not None,
        "from_seconds": from_seconds,
        "current_position": current_position,
    }
    """Reemplaza en ToDus solo la playlist y los segmentos de una calidad HLS."""
    todus = get_todus()
    media = read_db_one(media_id)
    if not media or media.get("status") != "completed":
        raise ValueError("Video no disponible o no completado")
    if quality not in media.get("qualities", []):
        raise ValueError(f"Calidad no disponible: {quality}")
    if media.get("hls_local_borrado"):
        raise ValueError("HLS local borrado: no se puede resubir esta calidad")

    info = media.get("todus_hls") or {}
    carpeta = info.get("carpeta_video")
    if not carpeta:
        raise ValueError("El video todavía no tiene una carpeta HLS en ToDus")

    host = info.get("host") or todus.default_host
    internal_id = media.get("internal_id")
    quality_dir = MEDIA_DIR / (internal_id or "") / quality
    playlist = quality_dir / "playlist.m3u8"
    segments = sorted(quality_dir.glob("*.ts")) if quality_dir.is_dir() else []
    if not playlist.is_file() or not segments:
        raise ValueError(f"No se encontraron playlist y segmentos locales para {quality}")

    remote_path = f"{carpeta}/{carpeta}_{quality}"
    total = len(segments) + 1
    _clear_field(media_id, "todus_upload_progress")

    refresh_token = str(int(time.time() * 1000))

    def upload(local_path: Path, filename: str, done: int):
        result = todus.upload_to_user(
            owner_id=0, uploader_id=0, local_path=str(local_path),
            path=remote_path, original_name=filename, host=host,
        )
        if not result.success:
            raise RuntimeError(f"{filename}: {result.error or 'falló la subida'}")
        progress = {
            "status": "uploading", "action": "resubir_calidad",
            "quality": quality, "done": done, "total": total,
            "filename": filename, "updated_at": datetime.utcnow().isoformat(),
        }
        update_video(media_id, todus_upload_progress=progress)
        if progress_callback:
            progress_callback(done, total, filename)

    update_video(media_id, todus_upload_progress={
        "status": "uploading", "action": "resubir_calidad",
        "quality": quality, "done": 0, "total": total,
        "updated_at": datetime.utcnow().isoformat(),
    })
    try:
        # Primero segmentos y al final playlist, para no publicar una playlist
        # nueva antes de que sus segmentos hayan terminado de subirse.
        for index, segment in enumerate(segments, start=1):
            upload(segment, segment.name, index)

        # Cache-busting en las URI de segmentos de la playlist remota para
        # que el player reciba los segmentos recién resubidos y no una copia
        # anterior servida desde caché.
        playlist_lines = []
        for line in playlist.read_text(encoding="utf-8").splitlines():
            uri = line.strip()
            if uri and not uri.startswith("#"):
                parts = urllib.parse.urlsplit(uri)
                query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
                query = [(key, value) for key, value in query if key != "refresh"]
                query.append(("refresh", refresh_token))
                uri = urllib.parse.urlunsplit((
                    parts.scheme, parts.netloc, parts.path,
                    urllib.parse.urlencode(query), parts.fragment,
                ))
            playlist_lines.append(uri)

        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".m3u8", delete=False,
        ) as temp_playlist:
            temp_playlist.write("\n".join(playlist_lines) + "\n")
            temp_playlist_path = Path(temp_playlist.name)
        try:
            upload(temp_playlist_path, playlist.name, total)
        finally:
            temp_playlist_path.unlink(missing_ok=True)
    except Exception:
        _clear_field(media_id, "todus_upload_progress")
        raise

    _clear_field(media_id, "todus_upload_progress")
    return {"quality": quality, "host": host, "files_uploaded": total}