"""Configuración y recarga dinámica desde config.ini."""

import configparser
import os
from pathlib import Path

import hls_core
from hls_core import BASE_DIR, RUNTIME


def _load_config():
    cfg = configparser.ConfigParser()
    candidates = [
        BASE_DIR / "config" / "config_stream.ini",
        BASE_DIR / "config_stream.ini",
        BASE_DIR / "config.ini",
    ]
    path = next((p for p in candidates if p.exists()), None)
    if path:
        cfg.read(path, encoding="utf-8")

    if "TELEGRAM" not in cfg:
        cfg["TELEGRAM"] = {}
    if "STREAM" not in cfg:
        cfg["STREAM"] = {}

    cfg["TELEGRAM"]["API_ID"] = os.environ.get("HLS_API_ID", cfg["TELEGRAM"].get("API_ID", "0"))
    cfg["TELEGRAM"]["API_HASH"] = os.environ.get("HLS_API_HASH", cfg["TELEGRAM"].get("API_HASH", ""))
    cfg["TELEGRAM"]["BOT_TOKEN"] = os.environ.get("HLS_BOT_TOKEN", cfg["TELEGRAM"].get("BOT_TOKEN", ""))
    cfg["TELEGRAM"]["OWNER_ID"] = os.environ.get("HLS_OWNER_ID", cfg["TELEGRAM"].get("OWNER_ID", "0"))

    return cfg, path


CFG, CFG_PATH = _load_config()

API_ID = CFG.getint("TELEGRAM", "API_ID", fallback=0)
API_HASH = CFG.get("TELEGRAM", "API_HASH", fallback="")
BOT_TOKEN = CFG.get("TELEGRAM", "BOT_TOKEN", fallback="")
OWNER_ID = CFG.getint("TELEGRAM", "OWNER_ID", fallback=0)
PROCESAR_AUTOMATICO = CFG.getboolean("TELEGRAM", "PROCESAR_AUTOMATICO", fallback=True)

# Valores por defecto
RUNTIME.compression_profile = CFG.get("STREAM", "COMPRESSION_PROFILE", fallback="small")
_cal_str = CFG.get("STREAM", "CALIDADES", fallback="360p,480p")
RUNTIME.calidades = [c.strip() for c in _cal_str.split(",") if c.strip()]
RUNTIME.guardar_en_todus = CFG.getboolean("STREAM", "GUARDAR_EN_TODUS", fallback=True)
RUNTIME.subir_mp4_telegram = CFG.getboolean("TELEGRAM", "SUBIR_MP4_TELEGRAM", fallback=False)
RUNTIME.canal_mp4 = os.environ.get(
    "HLS_CANAL_MP4", CFG.get("TELEGRAM", "CANAL_MP4", fallback="")
).strip()

_CFG_LAST_MTIME = 0.0


def _reload_settings_if_changed(force: bool = False) -> bool:
    """Relee config.ini si cambió su mtime. Actualiza RUNTIME + default_host."""
    global _CFG_LAST_MTIME
    try:
        if not CFG_PATH or not Path(CFG_PATH).exists():
            return False
        mtime = Path(CFG_PATH).stat().st_mtime
        if not force and mtime <= _CFG_LAST_MTIME:
            return False

        cfg = configparser.ConfigParser()
        try:
            cfg.read(CFG_PATH, encoding="utf-8")
        except configparser.Error as e:
            print(f"[SETTINGS] config.ini ilegible (¿escritura en curso?): {e}")
            return False

        changed = False

        if "STREAM" in cfg:
            new_profile = cfg.get("STREAM", "COMPRESSION_PROFILE", fallback=RUNTIME.compression_profile)
            if new_profile != RUNTIME.compression_profile:
                RUNTIME.compression_profile = new_profile
                changed = True

            cal_str = cfg.get("STREAM", "CALIDADES", fallback=",".join(RUNTIME.calidades))
            new_cal = [c.strip() for c in cal_str.split(",") if c.strip()]
            if new_cal and new_cal != RUNTIME.calidades:
                RUNTIME.calidades = new_cal
                changed = True

            new_todus = cfg.getboolean("STREAM", "GUARDAR_EN_TODUS", fallback=RUNTIME.guardar_en_todus)
            if new_todus != RUNTIME.guardar_en_todus:
                RUNTIME.guardar_en_todus = new_todus
                changed = True

        if "TELEGRAM" in cfg:
            new_mp4tg = cfg.getboolean("TELEGRAM", "SUBIR_MP4_TELEGRAM", fallback=RUNTIME.subir_mp4_telegram)
            if new_mp4tg != RUNTIME.subir_mp4_telegram:
                RUNTIME.subir_mp4_telegram = new_mp4tg
                changed = True

            new_canal = os.environ.get(
                "HLS_CANAL_MP4",
                cfg.get("TELEGRAM", "CANAL_MP4", fallback=RUNTIME.canal_mp4),
            ).strip()
            if new_canal != RUNTIME.canal_mp4:
                RUNTIME.canal_mp4 = new_canal
                changed = True

        if "TODUS" in cfg:
            host = cfg.get("TODUS", "default_host", fallback="").strip().lower()
            if host in ("stream", "stickers"):
                todus = hls_core.get_todus()
                if todus.default_host != host:
                    todus.default_host = host
                    changed = True
                    print(f"[SETTINGS] default_host → {host}")

        _CFG_LAST_MTIME = mtime

        if changed or force:
            print(
                f"[SETTINGS] Recargado: profile={RUNTIME.compression_profile} "
                f"calidades={RUNTIME.calidades} "
                f"todus={RUNTIME.guardar_en_todus} "
                f"mp4_tg={RUNTIME.subir_mp4_telegram} "
                f"canal={RUNTIME.canal_mp4 or '-'}"
            )
        return True
    except Exception as e:
        print(f"[SETTINGS] Error recargando config.ini: {e}")
        return False


try:
    _CFG_LAST_MTIME = Path(CFG_PATH).stat().st_mtime if CFG_PATH else 0.0
except Exception:
    _CFG_LAST_MTIME = 0.0


def _persist_host(nuevo_host: str):
    """Persistencia de default_host en config.ini (escritura atómica)."""
    try:
        if not CFG_PATH:
            return
        cfg = configparser.ConfigParser()
        cfg.read(CFG_PATH, encoding="utf-8")
        if "TODUS" not in cfg:
            cfg["TODUS"] = {}
        cfg["TODUS"]["default_host"] = nuevo_host
        tmp = Path(str(CFG_PATH) + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            cfg.write(f)
        os.replace(tmp, CFG_PATH)

        global _CFG_LAST_MTIME
        try:
            _CFG_LAST_MTIME = Path(CFG_PATH).stat().st_mtime
        except Exception:
            pass
    except Exception as e:
        print(f"[HOST] No se pudo guardar en config.ini: {e}")