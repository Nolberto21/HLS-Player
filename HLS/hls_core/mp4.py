"""Generación de MP4 desde segmentos HLS locales."""
import os
import shutil
import subprocess

from .paths import MEDIA_DIR, CACHE_DIR
from .ffmpeg_utils import _ffmpeg


def generar_mp4_desde_hls(media_id: str, internal_id: str, quality: str,
                          force: bool = False):
    cache_path = CACHE_DIR / f"{media_id}_{quality}.mp4"
    if cache_path.exists() and not force and cache_path.stat().st_size > 1000:
        return str(cache_path)

    q_dir = MEDIA_DIR / internal_id / quality
    if not q_dir.exists():
        return None
    ts_files = sorted(q_dir.glob("*.ts"))
    if not ts_files:
        return None

    tmp_mp4 = q_dir / f"_temp_{quality}.mp4"
    if tmp_mp4.exists():
        try:
            tmp_mp4.unlink()
        except Exception:
            pass

    success = False

    playlist = q_dir / "playlist.m3u8"
    if playlist.exists():
        cmd = [
            _ffmpeg(), "-protocol_whitelist", "file,http,https,tcp,tls",
            "-i", str(playlist.absolute()),
            "-c", "copy", "-bsf:a", "aac_adtstoasc",
            "-movflags", "+faststart", "-y",
            str(tmp_mp4.absolute()),
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               env=os.environ.copy(), timeout=600)
            if r.returncode == 0 and tmp_mp4.exists() and tmp_mp4.stat().st_size > 1000:
                success = True
        except subprocess.TimeoutExpired:
            pass

    if not success:
        concat = q_dir / "_concat.txt"
        with open(concat, "w") as f:
            for ts in ts_files:
                f.write(f"file '{ts.name}'\n")
        cmd = [
            _ffmpeg(), "-f", "concat", "-safe", "0",
            "-i", str(concat.absolute()),
            "-c", "copy", "-movflags", "+faststart", "-y",
            str(tmp_mp4.absolute()),
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               env=os.environ.copy(), timeout=600,
                               cwd=str(q_dir.absolute()))
            if r.returncode == 0 and tmp_mp4.exists() and tmp_mp4.stat().st_size > 1000:
                success = True
        except subprocess.TimeoutExpired:
            pass
        finally:
            try:
                concat.unlink()
            except Exception:
                pass

    if not success:
        try:
            with open(tmp_mp4, "wb") as out:
                for ts in ts_files:
                    with open(ts, "rb") as inp:
                        out.write(inp.read())
            success = tmp_mp4.exists() and tmp_mp4.stat().st_size > 1000
        except Exception:
            success = False

    if not success:
        try:
            tmp_mp4.unlink()
        except Exception:
            pass
        return None

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if cache_path.exists():
        try:
            cache_path.unlink()
        except Exception:
            pass
    shutil.move(str(tmp_mp4), str(cache_path))
    return str(cache_path)