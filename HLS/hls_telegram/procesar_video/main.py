"""Función principal de arranque del bot Pyrogram."""

import asyncio

from pyrogram import Client

import hls_core
from ..config import API_ID, API_HASH, BOT_TOKEN
from ..state import STATE
from ..workers import _worker_descarga
from .handlers import register_handlers


async def main():
    if not API_ID or not API_HASH or not BOT_TOKEN:
        print("❌ Faltan API_ID, API_HASH o BOT_TOKEN en config.ini [TELEGRAM]")
        return

    app = Client(
        "hls_telegram_session",
        api_id=API_ID,
        api_hash=API_HASH,
        bot_token=BOT_TOKEN,
        workers=16,
        sleep_threshold=60,
    )
    STATE.client = app
    register_handlers(app)

    await app.start()
    print("[OK] Bot Pyrogram conectado (Modo Privado).")

    todus = hls_core.get_todus()
    print(f"[OK] Host activo: {todus.default_host} → {todus.public_base}")
    print(f"[OK] Ruta HLS: {todus.hls_prefix}")

    STATE.activo = True
    STATE.worker_task = asyncio.create_task(_worker_descarga())

    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        STATE.activo = False
        if STATE.worker_task:
            STATE.worker_task.cancel()
            try:
                await STATE.worker_task
            except Exception:
                pass
        try:
            await app.stop()
        except Exception:
            pass