"""Perfiles de compresión, calidades base y Runtime mutable."""
import os
import configparser

from .paths import BASE_DIR

COMPRESSION_PROFILES = {
    "balanced": {
        "preset": "medium", "crf": 23, "audio_bitrate": "96k",
        "audio_codec": "aac", "audio_channels": 2, "audio_sample_rate": 48000,
        "bitrate_multiplier": 1.0,
        "description": "⚖️ Calidad/Tamaño equilibrado",
    },
    "small": {
        "preset": "slow", "crf": 26, "audio_bitrate": "64k",
        "audio_codec": "aac", "audio_channels": 2, "audio_sample_rate": 44100,
        "bitrate_multiplier": 0.7,
        "description": "📦 Archivos ~30% más pequeños",
    },
    "tiny": {
        "preset": "slower", "crf": 28, "audio_bitrate": "48k",
        "audio_codec": "aac", "audio_channels": 2, "audio_sample_rate": 44100,
        "bitrate_multiplier": 0.5,
        "description": "💾 Máxima compresión ~50% más pequeño",
    },
}

BASE_QUALITIES = [
    {"name": "144p",  "height": 144,  "base_bitrate": "150k",  "bandwidth": 150000},
    {"name": "240p",  "height": 240,  "base_bitrate": "250k",  "bandwidth": 250000},
    {"name": "360p",  "height": 360,  "base_bitrate": "400k",  "bandwidth": 400000},
    {"name": "480p",  "height": 480,  "base_bitrate": "600k",  "bandwidth": 600000},
    {"name": "720p",  "height": 720,  "base_bitrate": "800k",  "bandwidth": 800000},
    {"name": "1080p", "height": 1080, "base_bitrate": "1500k", "bandwidth": 1500000},
]


def _load_auto_reparar_todus() -> bool:
    candidates = [
        BASE_DIR / "config" / "config_stream.ini",
        BASE_DIR / "config_stream.ini",
        BASE_DIR / "config.ini",
    ]
    path = next((p for p in candidates if p.exists()), None)
    if not path:
        return False
    cfg = configparser.ConfigParser()
    try:
        cfg.read(path, encoding="utf-8")
        return cfg.getboolean("STREAM", "AUTO_REPARAR_TODUS", fallback=False)
    except (configparser.Error, ValueError):
        return False


class Runtime:
    def __init__(self):
        # NUEVOS VALORES POR DEFECTO
        self.compression_profile = "small"
        self.calidades = ["360p", "480p"]
        self.guardar_en_todus = True
        self.auto_reparar_todus = _load_auto_reparar_todus()
        self.subir_mp4_telegram = False
        self.canal_mp4 = os.environ.get("HLS_CANAL_MP4", "").strip()


RUNTIME = Runtime()