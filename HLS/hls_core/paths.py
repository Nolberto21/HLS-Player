"""Rutas, directorios y carga de config.ini de ToDus."""
import os
import sys
import configparser
from pathlib import Path

from dotenv import load_dotenv

# hls_core/paths.py → BASE_DIR = HLS\  (raíz del proyecto)
BASE_DIR = Path(__file__).resolve().parent.parent


def _ensure_helper_on_path() -> None:
    r"""Garantiza que la carpeta con todus_hls_helper.py esté en sys.path.

    Con el proyecto en HLS\ y ejecutando desde HLS\, BASE_DIR ya está en
    sys.path. Este bloque es una red de seguridad por si se ejecuta desde
    otro cwd (por ejemplo, un IDE o un cron).
    """
    candidates = [BASE_DIR, *BASE_DIR.parents]
    for folder in candidates:
        if (folder / "todus_hls_helper.py").is_file():
            if str(folder) not in sys.path:
                sys.path.insert(0, str(folder))
            return
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))


_ensure_helper_on_path()

load_dotenv(BASE_DIR / ".env")

MEDIA_DIR = BASE_DIR / "media"
CACHE_DIR = MEDIA_DIR / "cache_mp4"
DB_PATH = MEDIA_DIR / "video_database.sqlite3"

MEDIA_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)


def _load_todus_config() -> dict:
    candidates = [
        BASE_DIR / "config" / "config_stream.ini",
        BASE_DIR / "config_stream.ini",
        BASE_DIR / "config.ini",
    ]
    path = next((p for p in candidates if p.exists()), None)
    if not path:
        return {}
    cfg = configparser.ConfigParser()
    cfg.read(path, encoding="utf-8")
    if "TODUS" not in cfg:
        return {}
    section = cfg["TODUS"]
    return {
        "namespace_prefix": section.get("namespace_prefix", "telegram"),
        "max_file_size_mb": section.getint("max_file_size_mb", fallback=2048),
        "default_host": section.get("default_host", "stickers").lower(),
        "stickers_base_url": section.get(
            "stickers_base_url", "https://stickers.todus.cu").rstrip("/"),
        "stream_base_url": section.get(
            "stream_base_url", "https://s3.todus.cu/stream").rstrip("/"),
        "hls_prefix": section.get("hls_prefix", "public/hls").strip("/"),
        "owner_id": cfg.getint("TELEGRAM", "owner_id", fallback=0)
                   if "TELEGRAM" in cfg else 0,
    }

_CFG_TODUS = _load_todus_config()