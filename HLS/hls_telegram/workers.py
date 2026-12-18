"""Workers de descarga, procesamiento HLS y subida a Telegram."""

import asyncio
import time
import uuid
from datetime import datetime
from pathlib import Path

from pyrogram import Client
from pyrogram.errors import FloodWait
from pyrogram.types import Message

import hls_core
from hls_core import (
    MEDIA_DIR,
    RUNTIME,
    read_db_one,
    insert_video,
    update_video,
    generate_hls,
)

from .config import _reload_settings_if_changed
from .state import STATE, _edit_status, MIN_EDIT_INTERVAL
from .utils import (
    _filename_from_msg,
    _msg_size,
    _fmt_bytes,
    _render_status_text,
)


async def _watch_ffmpeg(
    media_id: str,
    msg_id: int,
    filename: str,
    cancel: asyncio.Event = None,
    max_seconds: int = 10800,
):
    status_msg = STATE.status_msgs.get(msg_id)
    started = time.time()
    last_edit = 0.0
    while True:
        if cancel is not None and cancel.is_set():
            return
        if time.time() - started > max_seconds:
            print(f"[WATCH] timeout {media_id}")
            return
        media = read_db_one(media_id) or {}
        st = media.get("status")
        if st == "completed":
            await _edit_status(
                status_msg,
                _render_status_text(
                    "completed",
                    filename=filename,
                    pct_override=100,
                    queue_len=STATE.cola.qsize(),
                ),
                msg_id=msg_id,
            )
            STATE.status_msgs.pop(msg_id, None)
            return
        if st == "error":
            await _edit_status(
                status_msg,
                _render_status_text(
                    "error",
                    filename=filename,
                    error=media.get("error", "Error"),
                ),
                msg_id=msg_id,
            )
            STATE.status_msgs.pop(msg_id, None)
            return
        ff = media.get("ffmpeg_progress") or {}
        if ff and (time.time() - last_edit) >= MIN_EDIT_INTERVAL:
            last_edit = time.time()
            pct = ff.get("porcentaje_global", 0)
            etapa = ff.get("etapa", "Procesando…")
            calidad = ff.get("calidad_nombre", "")
            await _edit_status(
                status_msg,
                _render_status_text(
                    "processing",
                    filename=filename,
                    pct_override=pct,
                    etapa=etapa,
                    calidad=calidad,
                    queue_len=STATE.cola.qsize(),
                ),
                msg_id=msg_id,
            )
        for _ in range(4):
            if cancel is not None and cancel.is_set():
                return
            await asyncio.sleep(0.5)


async def _subir_mp4_a_telegram(app: Client, media_id: str, msg_id: int, filename: str):
    _reload_settings_if_changed()

    if not RUNTIME.subir_mp4_telegram or not RUNTIME.canal_mp4:
        return
    canal = RUNTIME.canal_mp4.strip()
    if not canal:
        return

    if canal.startswith("https://t.me/+"):
        try:
            chat = await app.join_chat(canal)
            chat_id = chat.id
            print(f"[TG-MP4] Canal resuelto: {chat_id}")
        except Exception as e:
            print(f"[TG-MP4] No se pudo unir al canal {canal}: {e}")
            return
    else:
        try:
            chat_id = int(canal)
        except ValueError:
            chat_id = canal

    media = read_db_one(media_id) or {}
    qualities = media.get("qualities", [])
    if not qualities:
        return

    status_msg = STATE.status_msgs.get(msg_id)

    for q in qualities:
        mp4_path = hls_core.CACHE_DIR / f"{media_id}_{q}.mp4"
        if not mp4_path.exists() or mp4_path.stat().st_size < 1000:
            continue
        try:
            caption = f"🎬 {filename} · {q}"
            if status_msg:
                await _edit_status(
                    status_msg,
                    _render_status_text(
                        "processing",
                        filename=filename,
                        etapa=f"Subiendo MP4 {q} a Telegram…",
                        queue_len=STATE.cola.qsize(),
                    ),
                    msg_id=msg_id,
                )
            await app.send_video(
                chat_id=chat_id,
                video=str(mp4_path),
                caption=caption,
                supports_streaming=True,
            )
            print(f"[TG-MP4] ✅ {media_id} {q} subido a {chat_id}")
        except Exception as e:
            print(f"[TG-MP4] ❌ {media_id} {q}: {e}")


async def _worker_descarga():
    while STATE.activo:
        try:
            item = await asyncio.wait_for(STATE.cola.get(), timeout=2.0)
        except asyncio.TimeoutError:
            continue
        except asyncio.CancelledError:
            break

        msg: Message = item["msg"]
        msg_id = msg.id
        try:
            if msg_id in STATE.procesados:
                continue

            status_msg = STATE.status_msgs.get(msg_id)
            if status_msg:
                size = _msg_size(msg)
                await _edit_status(
                    status_msg,
                    _render_status_text(
                        "downloading",
                        filename=_filename_from_msg(msg),
                        downloaded=0,
                        total=size,
                        queue_len=STATE.cola.qsize(),
                    ),
                    msg_id=msg_id,
                )

            await _procesar_video(msg)
        except Exception as e:
            STATE.estadisticas["errores"] += 1
            print(f"[COLA] ❌ {msg_id}: {e}")
        finally:
            STATE.en_cola.discard(msg_id)
            STATE.cola.task_done()


async def _procesar_video(msg: Message):
    _reload_settings_if_changed()

    internal_id = str(uuid.uuid4())
    media_id = f"media_{internal_id[:12]}"
    media_dir = MEDIA_DIR / internal_id
    media_dir.mkdir(parents=True, exist_ok=True)

    filename = _filename_from_msg(msg)
    safe_name = hls_core._sanitize(Path(filename).stem) or f"video_{msg.id}"
    safe_name = safe_name[:120]
    ext = Path(filename).suffix.lower() or ".mp4"
    target = media_dir / f"{safe_name}{ext}"

    size = _msg_size(msg)
    print(f"[DESC] ⬇️ {msg.id} → {target.name} ({_fmt_bytes(size)})")

    insert_video(
        media_id,
        {
            "media_id": media_id,
            "internal_id": internal_id,
            "original_filename": target.name,
            "display_name": safe_name,
            "upload_time": datetime.utcnow().isoformat(),
            "status": "processing",
            "compression_profile": RUNTIME.compression_profile,
            "codec": "H.264 (Compatible)",
            "qualities": list(RUNTIME.calidades),
            "master_playlist": None,
            "file_size_mb": round(size / (1024 * 1024), 2) if size else 0,
            "telegram_message_id": msg.id,
            "telegram_chat_id": msg.chat.id if msg.chat else None,
            "description": (msg.caption or msg.text or "")[:500],
            "mp4_ready": False,
            "mp4_sizes": {},
            "hls_source": "local",
        },
    )

    status_msg = STATE.status_msgs.get(msg.id)
    await _edit_status(
        status_msg,
        _render_status_text(
            "downloading",
            filename=target.name,
            downloaded=0,
            total=size,
            queue_len=STATE.cola.qsize(),
        ),
        msg_id=msg.id,
    )

    dl_state = {
        "current": 0,
        "total": size or 0,
        "start": time.time(),
        "done": False,
    }

    def _progress_sync(current, total, *args):
        try:
            dl_state["current"] = int(current)
            if total:
                dl_state["total"] = int(total)
        except Exception:
            pass

    async def _editor_progreso():
        last_edit = 0.0
        while not dl_state["done"]:
            now = time.time()
            if now - last_edit >= 3.0:
                last_edit = now
                cur = dl_state["current"]
                tot = dl_state["total"] or size or cur or 1
                elapsed = now - dl_state["start"] or 0.001
                speed = cur / elapsed if elapsed > 0 else 0
                eta = int((tot - cur) / speed) if speed > 0 and tot > cur else 0
                await _edit_status(
                    status_msg,
                    _render_status_text(
                        "downloading",
                        filename=target.name,
                        downloaded=cur,
                        total=tot,
                        speed=speed,
                        eta=eta,
                        queue_len=STATE.cola.qsize(),
                    ),
                    msg_id=msg.id,
                )
            await asyncio.sleep(0.5)

    editor_task = asyncio.create_task(_editor_progreso())
    downloaded = None

    try:
        downloaded = await msg.download(file_name=str(target), progress=_progress_sync)
    except FloodWait as e:
        print(f"[DESC] FloodWait {e.value}s, reintentando...")
        await asyncio.sleep(min(e.value + 5, 60))
        try:
            downloaded = await msg.download(file_name=str(target), progress=_progress_sync)
        except Exception as e2:
            dl_state["done"] = True
            try:
                await asyncio.wait_for(editor_task, timeout=5.0)
            except Exception:
                editor_task.cancel()
            update_video(media_id, status="error", error=f"download: {e2}")
            await _edit_status(
                status_msg,
                _render_status_text("error", filename=target.name, error=str(e2)),
                msg_id=msg.id,
            )
            STATE.estadisticas["errores"] += 1
            print(f"[DESC] ❌ {msg.id}: {e2}")
            return
    except Exception as e:
        dl_state["done"] = True
        try:
            await asyncio.wait_for(editor_task, timeout=5.0)
        except Exception:
            editor_task.cancel()
        update_video(media_id, status="error", error=f"download: {e}")
        await _edit_status(
            status_msg,
            _render_status_text("error", filename=target.name, error=str(e)),
            msg_id=msg.id,
        )
        STATE.estadisticas["errores"] += 1
        print(f"[DESC] ❌ {msg.id}: {e}")
        return
    finally:
        dl_state["done"] = True
        try:
            await asyncio.wait_for(editor_task, timeout=5.0)
        except Exception:
            editor_task.cancel()
            try:
                await editor_task
            except Exception:
                pass

    if not downloaded or not Path(downloaded).exists():
        update_video(media_id, status="error", error="download: archivo vacío")
        await _edit_status(
            status_msg,
            _render_status_text("error", filename=target.name, error="archivo vacío"),
            msg_id=msg.id,
        )
        STATE.estadisticas["errores"] += 1
        return

    real_size = Path(downloaded).stat().st_size
    update_video(media_id, file_size_mb=round(real_size / (1024 * 1024), 2))
    STATE.estadisticas["descargados"] += 1
    print(f"[DESC] ✅ {msg.id} descargado ({_fmt_bytes(real_size)})")

    await _edit_status(
        status_msg,
        _render_status_text(
            "downloaded",
            filename=target.name,
            downloaded=real_size,
            total=real_size,
            queue_len=STATE.cola.qsize(),
        ),
        msg_id=msg.id,
    )

    loop = asyncio.get_running_loop()
    cancel_watch = asyncio.Event()
    watch_task = asyncio.create_task(
        _watch_ffmpeg(media_id, msg.id, target.name, cancel=cancel_watch)
    )

    try:
        await loop.run_in_executor(
            None,
            generate_hls,
            media_id,
            internal_id,
            Path(downloaded),
            target.name,
            (msg.caption or msg.text or "")[:500],
        )
    finally:
        cancel_watch.set()
        try:
            await asyncio.wait_for(watch_task, timeout=10.0)
        except (asyncio.TimeoutError, Exception):
            watch_task.cancel()
            try:
                await watch_task
            except Exception:
                pass

    await _subir_mp4_a_telegram(STATE.client, media_id, msg.id, target.name)

    STATE.procesados.add(msg.id)
    STATE.status_msgs.pop(msg.id, None)
    print(f"[HLS] ✅ {media_id} procesado")