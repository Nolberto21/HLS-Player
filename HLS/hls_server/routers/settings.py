"""/api/settings/stream y persistencia en config.ini."""
import os

from fastapi import APIRouter, HTTPException, Request

from hls_core import (
    BASE_DIR, RUNTIME, COMPRESSION_PROFILES, BASE_QUALITIES,
)
from ..deps import _run_blocking

router = APIRouter()


def _save_config_ini():
    """Guarda RUNTIME en config.ini con escritura atómica (.tmp + os.replace)."""
    import configparser
    candidates = [
        BASE_DIR / "config" / "config_stream.ini",
        BASE_DIR / "config_stream.ini",
        BASE_DIR / "config.ini",
    ]
    path = next((p for p in candidates if p.exists()), None)
    if path is None:
        print("[SETTINGS] ⚠️ No se encontró config.ini")
        return
    try:
        cfg = configparser.ConfigParser()
        cfg.read(path, encoding="utf-8")
        if "STREAM" not in cfg:
            cfg["STREAM"] = {}
        if "TELEGRAM" not in cfg:
            cfg["TELEGRAM"] = {}
        cfg["STREAM"]["COMPRESSION_PROFILE"] = RUNTIME.compression_profile
        cfg["STREAM"]["CALIDADES"] = ", ".join(RUNTIME.calidades)
        cfg["STREAM"]["GUARDAR_EN_TODUS"] = "true" if RUNTIME.guardar_en_todus else "false"
        cfg["STREAM"]["AUTO_REPARAR_TODUS"] = "true" if RUNTIME.auto_reparar_todus else "false"
        cfg["TELEGRAM"]["SUBIR_MP4_TELEGRAM"] = "true" if RUNTIME.subir_mp4_telegram else "false"
        cfg["TELEGRAM"]["CANAL_MP4"] = RUNTIME.canal_mp4

        # Escritura atómica: escribe a .tmp y renombra (evita que el bot
        # lea el archivo a medio escribir)
        tmp = path.with_name(path.name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            cfg.write(f)
        os.replace(tmp, path)
        print(f"[SETTINGS] 💾 Guardado en {path}")
    except Exception as e:
        print(f"[SETTINGS] ❌ No se pudo guardar {path}: {e}")


@router.get("/api/settings/stream")
async def get_settings_stream():
    return {
        "compression_profile": RUNTIME.compression_profile,
        "calidades": list(RUNTIME.calidades),
        "guardar_en_todus": bool(RUNTIME.guardar_en_todus),
        "auto_reparar_todus": bool(RUNTIME.auto_reparar_todus),
        "subir_mp4_telegram": bool(RUNTIME.subir_mp4_telegram),
        "canal_mp4": RUNTIME.canal_mp4,
        "perfiles_disponibles": [
            {
                "id": k,
                "nombre": k,
                "descripcion": v["description"],
                "crf": v["crf"],
                "preset": v["preset"],
                "audio_bitrate": v["audio_bitrate"],
            }
            for k, v in COMPRESSION_PROFILES.items()
        ],
        "calidades_disponibles": [q["name"] for q in BASE_QUALITIES],
    }


@router.post("/api/settings/stream")
async def update_settings_stream(request: Request):
    payload = await request.json()
    try:
        compression_profile = payload.get("compression_profile")
        calidades = payload.get("calidades")
        guardar_en_todus = payload.get("guardar_en_todus")
        auto_reparar_todus = payload.get("auto_reparar_todus")
        subir_mp4_telegram = payload.get("subir_mp4_telegram")
        canal_mp4 = payload.get("canal_mp4")

        if (compression_profile is None and calidades is None
                and guardar_en_todus is None
                and auto_reparar_todus is None
                and subir_mp4_telegram is None and canal_mp4 is None):
            raise HTTPException(400, "Nada que actualizar")

        if compression_profile is not None:
            if compression_profile not in COMPRESSION_PROFILES:
                raise HTTPException(400, f"Perfil inválido: {compression_profile}")
            RUNTIME.compression_profile = compression_profile

        if calidades is not None:
            if not isinstance(calidades, list) or not calidades:
                raise HTTPException(400, "Selecciona al menos una calidad")
            validas = [q["name"] for q in BASE_QUALITIES]
            for c in calidades:
                if c not in validas:
                    raise HTTPException(400, f"Calidad inválida: {c}")
            RUNTIME.calidades = list(calidades)

        if guardar_en_todus is not None:
            RUNTIME.guardar_en_todus = bool(guardar_en_todus)

        if auto_reparar_todus is not None:
            RUNTIME.auto_reparar_todus = bool(auto_reparar_todus)

        if subir_mp4_telegram is not None:
            RUNTIME.subir_mp4_telegram = bool(subir_mp4_telegram)

        if canal_mp4 is not None:
            RUNTIME.canal_mp4 = os.environ.get(
                "HLS_CANAL_MP4", str(canal_mp4)
            ).strip()

        await _run_blocking(_save_config_ini)

        return {
            "status": "ok",
            "compression_profile": RUNTIME.compression_profile,
            "calidades": list(RUNTIME.calidades),
            "guardar_en_todus": bool(RUNTIME.guardar_en_todus),
            "auto_reparar_todus": bool(RUNTIME.auto_reparar_todus),
            "subir_mp4_telegram": bool(RUNTIME.subir_mp4_telegram),
            "canal_mp4": RUNTIME.canal_mp4,
            "message": "Configuración guardada",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))