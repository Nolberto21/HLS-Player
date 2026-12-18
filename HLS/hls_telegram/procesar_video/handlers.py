"""Handlers de comandos y recepción de videos en Telegram."""

import asyncio
import time

from pyrogram import Client, filters
from pyrogram.errors import FloodWait
from pyrogram.types import Message

import hls_core
from hls_core import RUNTIME, count_by_status, verificar_todos_todus

from ..config import (
    PROCESAR_AUTOMATICO,
    _reload_settings_if_changed,
    _persist_host,
)
from ..state import STATE
from ..utils import (
    _is_owner,
    _is_video,
    _filename_from_msg,
    _msg_size,
    _render_status_text,
)
from .queue import _encolar
from ..workers import _worker_descarga


def register_handlers(app: Client):

    @app.on_message(filters.command("ping"))
    async def ping_cmd(client: Client, message: Message):
        if not _is_owner(message):
            return
        t0 = time.time()
        await message.reply("🏓 Pong · HLS ToDus activo")
        print(f"[PING] latencia={time.time() - t0:.2f}s cola={STATE.cola.qsize()}")

    @app.on_message(filters.command("reload"))
    async def reload_cmd(client: Client, message: Message):
        if not _is_owner(message):
            return
        _reload_settings_if_changed(force=True)
        todus = hls_core.get_todus()
        await message.reply(
            "🔄 **Ajustes recargados desde config.ini**\n\n"
            f"⚙️ Perfil: `{RUNTIME.compression_profile}`\n"
            f"🎚️ Calidades: {', '.join(RUNTIME.calidades)}\n"
            f"☁️ ToDus: {'✅' if RUNTIME.guardar_en_todus else '❌'}\n"
            f"📤 MP4 Telegram: {'✅' if RUNTIME.subir_mp4_telegram else '❌'}\n"
            f"📺 Canal MP4: `{RUNTIME.canal_mp4 or '-'}`\n"
            f"🖥️ Host: `{todus.default_host}`\n"
            f"🌐 Endpoint: `{todus.public_base}`"
        )

    @app.on_message(filters.command("host"))
    async def host_cmd(client: Client, message: Message):
        if not _is_owner(message):
            return

        todus = hls_core.get_todus()
        args = (message.text or "").split()[1:]

        if not args:
            await message.reply(
                f"🖥️ **Host activo:** `{todus.default_host}`\n"
                f"🌐 **Endpoint:** `{todus.public_base}`\n"
                f"📁 **Ruta HLS:** `{todus.hls_prefix}`\n\n"
                f"**Endpoints disponibles:**\n"
                f"• `stream`   → `{todus.stream_base}`\n"
                f"• `stickers` → `{todus.stickers_base}`\n\n"
                f"**Uso:**\n"
                f"• `/host stream` — sube a `{todus.stream_base}`\n"
                f"• `/host stickers` — sube a `{todus.stickers_base}`\n\n"
                f"_Los videos nuevos y los enlaces generados usan el host activo. "
                f"Los ya subidos mantienen su URL original (guardada en DB)._"
            )
            return

        nuevo = args[0].strip().lower()
        if nuevo not in ("stream", "stickers"):
            await message.reply("❌ Usa `/host stream` o `/host stickers`")
            return

        todus.default_host = nuevo
        _persist_host(nuevo)

        await message.reply(
            f"✅ **Host cambiado a {nuevo}.**\n\n"
            f"🌐 **Endpoint activo:** `{todus.public_base}`\n"
            f"📁 **Ruta HLS:** `{todus.hls_prefix}`\n\n"
            f"_A partir de ahora las nuevas subidas usan este endpoint. "
            f"Los videos ya subidos conservan su URL original._"
        )

    @app.on_message(filters.command("streamStats"))
    async def stream_stats(client: Client, message: Message):
        if not _is_owner(message):
            return
        _reload_settings_if_changed()
        counts = count_by_status()
        total = sum(counts.values())
        completados = counts.get("completed", 0)
        procesando = counts.get("processing", 0)
        errores = counts.get("error", 0)
        todus = hls_core.get_todus()
        texto = (
            "📊 **Estadísticas HLS**\n\n"
            f"📹 Total: {total}\n"
            f"✅ Completados: {completados}\n"
            f"⏳ Procesando: {procesando}\n"
            f"❌ Errores: {errores}\n\n"
            f"📥 Cola: {STATE.cola.qsize()} pendientes\n"
            f"⚙️ Perfil: `{RUNTIME.compression_profile}`\n"
            f"🎚️ Calidades: {', '.join(RUNTIME.calidades)}\n"
            f"🖥️ Host: `{todus.default_host}`\n"
            f"🌐 Endpoint: `{todus.public_base}`\n"
            f"📁 Ruta HLS: `{todus.hls_prefix}`\n"
            f"☁️ ToDus: {'✅ activado' if RUNTIME.guardar_en_todus else '❌ desactivado'}\n"
            f"📤 MP4 Telegram: {'✅ activado' if RUNTIME.subir_mp4_telegram else '❌ desactivado'}"
        )
        await message.reply(texto)

    @app.on_message(filters.command("streamQueue"))
    async def stream_queue(client: Client, message: Message):
        if not _is_owner(message):
            return
        if STATE.cola.empty():
            return await message.reply("📭 Cola vacía.")
        items = []
        for i, item in enumerate(list(STATE.cola._queue)[:10], start=1):
            m = item["msg"]
            items.append(f"{i}. `{m.id}` — {_filename_from_msg(m)}")
        texto = f"📥 **Cola ({STATE.cola.qsize()}):**\n\n" + "\n".join(items)
        await message.reply(texto)

    @app.on_message(filters.command("stopStream"))
    async def stream_stop(client: Client, message: Message):
        if not _is_owner(message):
            return
        pendientes = STATE.cola.qsize()
        while not STATE.cola.empty():
            try:
                item = STATE.cola.get_nowait()
                STATE.cola.task_done()
                mid = item["msg"].id
                STATE.en_cola.discard(mid)
                sm = STATE.status_msgs.pop(mid, None)
                if sm:
                    try:
                        await sm.edit_text("🛑 Cancelado (stopStream)")
                    except Exception:
                        pass
            except Exception:
                break
        if STATE.worker_task is None or STATE.worker_task.done():
            STATE.activo = True
            STATE.worker_task = asyncio.create_task(_worker_descarga())
        await message.reply(f"🛑 Cola vaciada. Descartados: {pendientes}")

    @app.on_message(filters.private & (filters.video | filters.document))
    async def recibir_video(client: Client, message: Message):
        if not _is_owner(message):
            return
        if not PROCESAR_AUTOMATICO:
            return
        if not _is_video(message):
            return
        if message.id in STATE.procesados or message.id in STATE.en_cola:
            return

        size = _msg_size(message)
        status_msg = await message.reply(
            _render_status_text(
                "queued",
                filename=_filename_from_msg(message),
                downloaded=0,
                total=size,
                queue_len=STATE.cola.qsize(),
            )
        )
        STATE.status_msgs[message.id] = status_msg

        ok = await _encolar(message)
        if not ok:
            try:
                await status_msg.delete()
            except Exception:
                pass
            STATE.status_msgs.pop(message.id, None)

    @app.on_message(filters.command("todusVerify"))
    async def todus_verify(client: Client, message: Message):
        if not _is_owner(message):
            return

        args = (message.text or "").split()
        solo_todus = "--solo" in args
        sync = "--sync" in args

        msg = await message.reply("🔍 Verificando ToDus…")

        loop = asyncio.get_running_loop()
        try:
            data = await loop.run_in_executor(None, verificar_todos_todus, solo_todus, sync)
        except Exception as e:
            await msg.edit_text(f"💥 Error: {e}")
            return

        r = data["resumen"]
        iconos = {"ok": "✅", "parcial": "⚠️", "ausente": "❌", "sin_info": "➖", "error": "💥"}

        texto = (
            "📊 **Verificación ToDus**\n\n"
            f"📹 Total DB: `{r['total_db']}`\n"
            f"🔎 Revisados: `{r['revisados']}`\n"
            f"✅ OK: `{r['ok']}`\n"
            f"⚠️ Parcial: `{r['parcial']}`\n"
            f"❌ Ausente: `{r['ausente']}`\n"
            f"➖ Sin info: `{r['sin_info']}`\n"
            f"💥 Error: `{r['error']}`"
        )
        if "db_corregidos" in r:
            texto += f"\n\n🔧 **DB corregidos:** `{r['db_corregidos']}`"

        problemas = [
            x for x in data["resultados"] if x["estado"] in ("ausente", "parcial", "error")
        ][:10]
        if problemas:
            texto += "\n\n**Problemas:**\n"
            for p in problemas:
                nombre = (p["display_name"] or p["media_id"])[:28]
                faltan = ",".join(p["calidades_faltantes"])
                linea = f"{iconos[p['estado']]} `{p['media_id']}` — {nombre}"
                if faltan:
                    linea += f" _(falta: {faltan})_"
                texto += linea + "\n"
            if len(problemas) == 10:
                texto += "_… (más en consola)_\n"
                for p in data["resultados"]:
                    if p["estado"] in ("ausente", "parcial", "error"):
                        print(
                            f"[VERIFY] {iconos[p['estado']]} {p['media_id']} {p['estado']} "
                            f"faltan={p['calidades_faltantes']} bucket={p['archivos_bucket']}"
                        )

        if r["revisados"] == 0:
            texto += "\n\n_Aún no hay videos marcados en ToDus._"

        try:
            await msg.edit_text(texto)
        except FloodWait as e:
            print(f"[VERIFY] FloodWait {e.value}s (skip edit)")
        except Exception as e:
            if "not modified" not in str(e).lower():
                print(f"[VERIFY] {e}")