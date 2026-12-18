"""/api/host — cambio de host ToDus en caliente."""
import os

from fastapi import APIRouter, HTTPException, Request

from hls_core import BASE_DIR, get_todus

router = APIRouter()


@router.get("/api/host")
async def get_host():
    todus = get_todus()
    return {
        "active": todus.default_host,
        "public_base": todus.public_base,
        "hls_prefix": todus.hls_prefix,
        "endpoints": {
            "stickers": todus.stickers_base,
            "stream": todus.stream_base,
        },
    }


@router.post("/api/host")
async def set_host(request: Request):
    payload = await request.json()
    nuevo = (payload.get("host") or "").strip().lower()
    if nuevo not in ("stream", "stickers"):
        raise HTTPException(400, "host debe ser 'stream' o 'stickers'")

    todus = get_todus()
    todus.default_host = nuevo

    # Persistir en config.ini (escritura atómica) para que sobreviva a reinicios
    try:
        import configparser
        candidates = [
            BASE_DIR / "config" / "config_stream.ini",
            BASE_DIR / "config_stream.ini",
            BASE_DIR / "config.ini",
        ]
        path = next((p for p in candidates if p.exists()), None)
        if path:
            cfg = configparser.ConfigParser()
            cfg.read(path, encoding="utf-8")
            if "TODUS" not in cfg:
                cfg["TODUS"] = {}
            cfg["TODUS"]["default_host"] = nuevo
            tmp = path.with_name(path.name + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                cfg.write(f)
            os.replace(tmp, path)
            print(f"[HOST] 💾 default_host={nuevo} guardado en {path}")
    except Exception as e:
        print(f"[HOST] ❌ No se pudo guardar en config.ini: {e}")

    return {
        "status": "ok",
        "active": todus.default_host,
        "public_base": todus.public_base,
        "hls_prefix": todus.hls_prefix,
    }