"""Estado de reproducción (reparación parcial de ToDus)."""
import threading
import time
from pathlib import Path

PLAYBACK_HEARTBEAT_TIMEOUT = 25.0      # s sin heartbeat → "no está viendo"
PLAYBACK_REPAIR_BUFFER_SECONDS = 30.0  # margen detrás de la posición actual

_PLAYBACK_STATE: dict[str, dict] = {}
_PLAYBACK_LOCK = threading.Lock()


def set_playback_position(media_id: str, position: float,
                          quality: str = None, playing: bool = True) -> None:
    try:
        pos = max(0.0, float(position))
    except (TypeError, ValueError):
        return
    with _PLAYBACK_LOCK:
        _PLAYBACK_STATE[media_id] = {
            "position": pos,
            "quality": quality,
            "playing": bool(playing),
            "updated_at": time.time(),
        }


def get_playback_position(media_id: str):
    """Posición (s) si hay heartbeat reciente; None si no se está viendo."""
    with _PLAYBACK_LOCK:
        state = _PLAYBACK_STATE.get(media_id)
        if not state:
            return None
        if time.time() - state["updated_at"] > PLAYBACK_HEARTBEAT_TIMEOUT:
            return None
        return state["position"]


def get_playback_quality(media_id: str):
    """Calidad activa (p. ej. '480p') si hay heartbeat reciente; None si no."""
    with _PLAYBACK_LOCK:
        state = _PLAYBACK_STATE.get(media_id)
        if not state:
            return None
        if time.time() - state["updated_at"] > PLAYBACK_HEARTBEAT_TIMEOUT:
            return None
        return state.get("quality")


def _playlist_segment_times(playlist_path: Path):
    """[(filename, start_s, duration_s), ...] desde el .m3u8 local."""
    out = []
    if not playlist_path or not playlist_path.is_file():
        return out
    current_duration = None
    cumulative = 0.0
    try:
        for raw in playlist_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("#EXTINF:"):
                try:
                    current_duration = float(line.split(":", 1)[1].split(",")[0])
                except (ValueError, IndexError):
                    current_duration = None
            elif line.startswith("#"):
                continue
            elif current_duration is not None:
                out.append((line, cumulative, current_duration))
                cumulative += current_duration
                current_duration = None
    except Exception:
        pass
    return out


def get_repair_scope(media_id: str):
    """Devuelve (from_seconds, current_position) o (None, None)."""
    position = get_playback_position(media_id)
    if position is None:
        return None, None
    return max(0.0, position - PLAYBACK_REPAIR_BUFFER_SECONDS), position
