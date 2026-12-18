"""hls_core — paquete dividido. Re-exporta la API pública idéntica."""

from .paths import (
    BASE_DIR, MEDIA_DIR, CACHE_DIR, DB_PATH,
    _CFG_TODUS, _load_todus_config,
)
from .todus_client import (
    _todus, get_todus, _hls_base_url, _hls_full_prefix,
)
from .profiles import (
    COMPRESSION_PROFILES, BASE_QUALITIES, Runtime, RUNTIME,
    _load_auto_reparar_todus,
)
from .playback import (
    PLAYBACK_HEARTBEAT_TIMEOUT,
    PLAYBACK_REPAIR_BUFFER_SECONDS,
    _PLAYBACK_STATE,
    _PLAYBACK_LOCK,
    set_playback_position,
    get_playback_position,
    get_playback_quality,
    _playlist_segment_times,
    get_repair_scope,
)
from .database import (
    _init_sqlite, _db, read_db_one, insert_video, update_video,
    _clear_field, delete_video_db, list_videos, count_by_status,
)
from .text_utils import (
    _EMOJI_PATTERN, _limpiar_emoji_y_simbolos, _sanitize, _safe_folder,
)
from .ffmpeg_utils import (
    _ffmpeg, _ffprobe, _probe_duration, _borrar_hls_local,
)
from .mp4 import generar_mp4_desde_hls
from .hls_generate import generate_hls, _mp4_sizes
from .todus_upload import subir_hls_a_todus, resubir_calidad_hls_a_todus
from .todus_delete import borrar_hls_de_todus
from .master import build_master_text
from .todus_verify import (
    verificar_todus_video, reparar_hls_todus, verificar_todos_todus,
)

__all__ = [
    # paths
    "BASE_DIR", "MEDIA_DIR", "CACHE_DIR", "DB_PATH",
    # todus client
    "get_todus",
    # profiles
    "COMPRESSION_PROFILES", "BASE_QUALITIES", "Runtime", "RUNTIME",
    # playback
    "PLAYBACK_HEARTBEAT_TIMEOUT",
    "PLAYBACK_REPAIR_BUFFER_SECONDS",
    "set_playback_position",
    "get_playback_position",
    "get_playback_quality",
    "_playlist_segment_times",
    "get_repair_scope",
    # database
    "read_db_one", "insert_video", "update_video",
    "delete_video_db", "list_videos", "count_by_status",
    # text
    "_sanitize", "_safe_folder",
    # hls
    "generate_hls",
    # mp4
    "generar_mp4_desde_hls",
    # todus
    "subir_hls_a_todus", "resubir_calidad_hls_a_todus",
    "borrar_hls_de_todus", "build_master_text",
    "verificar_todus_video", "reparar_hls_todus", "verificar_todos_todus",
]
