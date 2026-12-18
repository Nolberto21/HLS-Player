"""Cliente ToDus + helpers de URL pública/S3."""
from todus_hls_helper import ToDusHelper

from .paths import _CFG_TODUS

_todus = ToDusHelper(
    namespace_prefix=_CFG_TODUS.get("namespace_prefix", "telegram"),
    max_file_size_mb=_CFG_TODUS.get("max_file_size_mb", 2048),
    default_host=_CFG_TODUS.get("default_host", "stickers"),
    stickers_base_url=_CFG_TODUS.get(
        "stickers_base_url", "https://stickers.todus.cu"),
    stream_base_url=_CFG_TODUS.get(
        "stream_base_url", "https://s3.todus.cu/stream"),
    hls_prefix=_CFG_TODUS.get("hls_prefix", "public/hls"),
)


def get_todus() -> ToDusHelper:
    return _todus


def _hls_base_url(host: str = None) -> str:
    """URL pública del HLS activo (según host)."""
    base = _todus._public_base_for(host)
    return f"{base}/{_todus.hls_prefix}"


def _hls_full_prefix(host: str = None) -> str:
    """Prefijo S3 del HLS activo (siempre termina en '/')."""
    return f"{_todus.hls_prefix}/"