"""Arranque uvicorn (equivale al bloque __main__ del hls_server.py original)."""
import configparser
from pathlib import Path

import uvicorn

from hls_core import get_todus


def main():
    BASE_DIR = Path(__file__).parent.parent  # raíz donde está config.ini
    port = 24716

    try:
        cfg_path = next(
            (p for p in [
                BASE_DIR / "config" / "config_stream.ini",
                BASE_DIR / "config_stream.ini",
                BASE_DIR / "config.ini",
            ] if p.exists()),
            None,
        )
        if cfg_path:
            cfg = configparser.ConfigParser()
            cfg.read(cfg_path, encoding="utf-8")
            port = cfg.getint("STREAM", "SERVER_PORT", fallback=port)
    except Exception:
        pass

    todus = get_todus()
    print(f"[OK] Host activo: {todus.default_host} → {todus.public_base}")
    print(f"[OK] Ruta HLS: {todus.hls_prefix}")

    uvicorn.run("hls_server.app:app", host="0.0.0.0", port=port, reload=False)


if __name__ == "__main__":
    main()