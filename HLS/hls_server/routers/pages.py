"""/, /player, /settings, /ping."""
from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse

from hls_web import TEMPLATES_DIR

router = APIRouter()


def _serve_html(filename: str):
    p = TEMPLATES_DIR / filename
    if p.exists():
        return FileResponse(p, media_type="text/html")
    return HTMLResponse(
        f"<h1>{filename} no encontrado</h1>"
        f"<p>Colócalo en {TEMPLATES_DIR}</p>",
        status_code=404,
    )


@router.get("/ping")
async def ping():
    return {"status": "ok"}


@router.get("/", include_in_schema=False)
async def root_page():
    return _serve_html("player.html")


@router.get("/player", include_in_schema=False)
async def player_page():
    return _serve_html("player.html")


@router.get("/settings", include_in_schema=False)
async def settings_page():
    return _serve_html("settings.html")