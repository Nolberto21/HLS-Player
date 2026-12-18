"""Generación de HLS con ffmpeg (multi-calidad)."""
import os
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from .paths import MEDIA_DIR, CACHE_DIR
from .profiles import COMPRESSION_PROFILES, BASE_QUALITIES, RUNTIME
from .database import update_video, _clear_field
from .ffmpeg_utils import _ffmpeg, _probe_duration
from .todus_upload import subir_hls_a_todus
from .mp4 import generar_mp4_desde_hls


def _mp4_sizes(media_id: str, qualities: list) -> dict:
    out = {}
    for q in qualities:
        name = q["name"] if isinstance(q, dict) else q
        cp = CACHE_DIR / f"{media_id}_{name}.mp4"
        out[name] = (
            round(cp.stat().st_size / (1024 * 1024), 2)
            if cp.exists() and cp.stat().st_size > 1000 else 0
        )
    return out


def generate_hls(media_id: str, internal_id: str, temp_path: Path,
                 original_filename: str, description: str = ""):
    try:
        profile = COMPRESSION_PROFILES.get(
            RUNTIME.compression_profile, COMPRESSION_PROFILES["small"]
        )
        multiplier = profile["bitrate_multiplier"]
        output_dir = MEDIA_DIR / internal_id
        output_dir.mkdir(parents=True, exist_ok=True)

        if not temp_path.exists():
            raise Exception(f"Archivo no encontrado: {temp_path}")

        total_duration = _probe_duration(temp_path)

        qualities = []
        for q in BASE_QUALITIES:
            if q["name"] not in RUNTIME.calidades:
                continue
            base_k = int(q["base_bitrate"].replace("k", ""))
            adj_k = max(80, int(base_k * multiplier))
            qualities.append({
                "name": q["name"],
                "height": q["height"],
                "bitrate": f"{adj_k}k",
                "bandwidth": adj_k * 1000,
            })
        if not qualities:
            qualities = [
                {"name": q["name"], "height": q["height"],
                 "bitrate": q["base_bitrate"], "bandwidth": q["bandwidth"]}
                for q in BASE_QUALITIES
            ]

        for q in qualities:
            (output_dir / q["name"]).mkdir(exist_ok=True)

        def _progress(idx, total_q, t, dur, stage, fps=0):
            if total_q > 0 and dur > 0:
                pct = min(100, int(((idx / total_q) + (t / dur) / total_q) * 100))
            else:
                pct = 0
            if idx >= total_q:
                pct = 100
            update_video(media_id, ffmpeg_progress={
                "calidad_actual": idx,
                "total_calidades": total_q,
                "calidad_nombre": qualities[idx]["name"] if idx < len(qualities) else "Finalizado",
                "tiempo_actual": t,
                "total_duracion": dur,
                "porcentaje_global": pct,
                "etapa": stage,
                "fps": round(fps, 1) if fps else 0,
                "actualizado": datetime.utcnow().isoformat(),
            })

        for idx, quality in enumerate(qualities):
            q_name = quality["name"]
            q_dir = output_dir / q_name
            _progress(idx, len(qualities), 0, total_duration, f"Iniciando {q_name}")

            playlist = q_dir / "playlist.m3u8"
            seg_pattern = str((q_dir / "segment%03d.ts").absolute())

            cmd = [
                _ffmpeg(), "-i", str(temp_path.absolute()),
                "-c:v", "libx264",
                "-threads", "0",
                "-preset", profile["preset"],
                "-crf", str(profile["crf"]),
                "-b:v", quality["bitrate"],
                "-maxrate", f"{int(quality['bitrate'].replace('k','')) * 12}00",
                "-bufsize", f"{int(quality['bitrate'].replace('k','')) * 24}00",
                "-profile:v", "main", "-level", "3.1",
                "-vf", f"scale=-2:{quality['height']}",
                "-c:a", profile["audio_codec"],
                "-b:a", profile["audio_bitrate"],
                "-ar", str(profile["audio_sample_rate"]),
                "-ac", str(profile["audio_channels"]),
                "-hls_time", "10",
                "-hls_list_size", "0",
                "-hls_segment_filename", seg_pattern,
                "-start_number", "0",
                "-hls_playlist_type", "vod",
                "-progress", "pipe:1", "-y",
                str(playlist.absolute()),
            ]
            proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, env=os.environ.copy(),
            )
            last_t, last_fps = 0.0, 0.0
            for line in proc.stdout:
                line = line.strip()
                if "out_time_ms" in line:
                    try:
                        t = int(line.split("=")[1]) / 1_000_000
                        if t > last_t:
                            last_t = t
                            pct = min(100, int((t / total_duration) * 100))
                            _progress(idx, len(qualities), t, total_duration,
                                      f"Procesando {q_name} ({pct}%)", last_fps)
                    except Exception:
                        pass

            rc = proc.wait()
            if rc != 0:
                simple = [
                    _ffmpeg(), "-i", str(temp_path.absolute()),
                    "-c:v", "libx264", "-preset", "veryfast",
                    "-b:v", quality["bitrate"],
                    "-vf", f"scale=-2:{quality['height']}",
                    "-c:a", "aac", "-b:a", profile["audio_bitrate"],
                    "-ar", str(profile["audio_sample_rate"]),
                    "-ac", str(profile["audio_channels"]),
                    "-hls_time", "10", "-hls_list_size", "0",
                    "-hls_segment_filename", seg_pattern,
                    "-start_number", "0", "-hls_playlist_type", "vod",
                    "-progress", "pipe:1", "-y",
                    str(playlist.absolute()),
                ]
                p2 = subprocess.Popen(
                    simple, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, env=os.environ.copy(),
                )
                for _ in p2.stdout:
                    pass
                if p2.wait() != 0:
                    raise Exception(f"ffmpeg falló en {q_name}")

            _progress(idx + 1, len(qualities), total_duration, total_duration,
                      f"{q_name} completado")

        master = output_dir / "master.m3u8"
        with open(master, "w", encoding="utf-8") as f:
            f.write("#EXTM3U\n#EXT-X-VERSION:4\n")
            f.write(f"# H.264 - Perfil: {RUNTIME.compression_profile.upper()}\n")
            for q in qualities:
                f.write(f'#EXT-X-STREAM-INF:BANDWIDTH={q["bandwidth"]},'
                        f'RESOLUTION=0x{q["height"]},CODECS="avc1.42E01E,mp4a.40.2"\n')
                f.write(f'{q["name"]}/playlist.m3u8\n')

        quality_sizes = {}
        for q in qualities:
            qd = output_dir / q["name"]
            ts = list(qd.glob("*.ts"))
            quality_sizes[q["name"]] = (
                round(sum(f.stat().st_size for f in ts) / (1024 * 1024), 2)
                if ts else 0
            )

        try:
            temp_path.unlink()
        except Exception:
            pass

        update_video(
            media_id,
            status="completed",
            qualities=[q["name"] for q in qualities],
            bitrates=[q["bitrate"] for q in qualities],
            compression_profile=RUNTIME.compression_profile,
            codec="H.264 (Compatible)",
            master_playlist=str(master),
            completed_at=datetime.utcnow().isoformat(),
            description=description,
            audio={
                "bitrate": profile["audio_bitrate"],
                "sample_rate": profile["audio_sample_rate"],
                "codec": profile["audio_codec"],
                "channels": profile["audio_channels"],
            },
            quality_sizes=quality_sizes,
            total_hls_size_mb=round(sum(quality_sizes.values()), 2),
            mp4_ready=False,
            mp4_sizes={},
        )
        _clear_field(media_id, "ffmpeg_progress")

        subido_a_todus = False
        if RUNTIME.guardar_en_todus:
            info = subir_hls_a_todus(media_id, original_filename)
            if info:
                update_video(media_id, todus_hls=info, hls_source="todus")
                subido_a_todus = True
            else:
                update_video(media_id, hls_source="local")
        else:
            update_video(media_id, hls_source="local")

        for q in qualities:
            try:
                generar_mp4_desde_hls(media_id, internal_id, q["name"])
            except Exception:
                pass
        update_video(media_id, mp4_ready=True, mp4_sizes=_mp4_sizes(media_id, qualities))
        update_video(media_id, hls_local_borrado=False)

    except Exception as e:
        update_video(media_id, status="error", error=str(e))
        _clear_field(media_id, "ffmpeg_progress")
        try:
            if temp_path and temp_path.exists():
                temp_path.unlink()
        except Exception:
            pass
        print(f"[HLS] ❌ {media_id}: {e}")