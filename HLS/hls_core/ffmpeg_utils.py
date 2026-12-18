"""Wrappers de ffmpeg/ffprobe + borrado de HLS local."""
import os
import shutil
import subprocess
from pathlib import Path

from .paths import MEDIA_DIR


def _ffmpeg() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def _ffprobe() -> str:
    return shutil.which("ffprobe") or "ffprobe"


def _probe_duration(path: Path) -> float:
    cmd = [
        _ffprobe(), "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path.absolute()),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, env=os.environ.copy())
        return float(r.stdout.strip()) if r.stdout else 60.0
    except Exception:
        return 60.0


def _borrar_hls_local(internal_id: str) -> int:
    root = MEDIA_DIR / internal_id
    if not root.exists():
        return 0
    borrados = 0
    try:
        for f in root.rglob("*"):
            if f.is_file() and f.suffix.lower() in (".ts", ".m3u8"):
                try:
                    f.unlink()
                    borrados += 1
                except Exception:
                    pass
        for d in sorted(root.rglob("*"), key=lambda p: len(p.parts), reverse=True):
            if d.is_dir():
                try:
                    d.rmdir()
                except OSError:
                    pass
        print(f"[HLS] 🗑️ {internal_id}: {borrados} archivos HLS locales borrados")
    except Exception as e:
        print(f"[HLS] ⚠️ _borrar_hls_local({internal_id}): {e}")
    return borrados