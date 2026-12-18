"""App FastAPI, CORS y lifespan con el watcher."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from hls_web import STATIC_DIR
from .watcher import _vigilar_hls_todus


@asynccontextmanager
async def lifespan(_app: FastAPI):
    watcher_task = asyncio.create_task(_vigilar_hls_todus())
    try:
        yield
    finally:
        watcher_task.cancel()
        try:
            await watcher_task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="HLS ToDus Server", version="1.1", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Servir estáticos (CSS, JS, imágenes) desde hls_web/static
# Se registra ANTES de los routers para que /static/... tenga prioridad.
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Importar routers al final para que los decoradores se registren.
from .routers import (  # noqa: E402,F401
    pages, media, stream, downloads, storage,
    settings, host, todus, delete, debug,
)

# Registrar todos los routers en la app
app.include_router(pages.router)
app.include_router(media.router)
app.include_router(stream.router)
app.include_router(downloads.router)
app.include_router(storage.router)
app.include_router(settings.router)
app.include_router(host.router)
app.include_router(todus.router)
app.include_router(delete.router)
app.include_router(debug.router)