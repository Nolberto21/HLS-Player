"""Manejo de la cola de procesamiento de videos."""

import asyncio
from datetime import datetime

from pyrogram.types import Message

from ..config import OWNER_ID
from ..state import STATE
from ..utils import _is_video
from ..workers import _worker_descarga


async def _ensure_worker():
    if STATE.worker_task is None or STATE.worker_task.done():
        STATE.activo = True
        STATE.worker_task = asyncio.create_task(_worker_descarga())
        print("[worker] relanzado por _ensure_worker")


async def _encolar(msg: Message) -> bool:
    if not msg.from_user or msg.from_user.id != OWNER_ID:
        return False
    if msg.id in STATE.procesados or msg.id in STATE.en_cola:
        return False
    if not _is_video(msg):
        return False

    STATE.en_cola.add(msg.id)
    STATE.estadisticas["encolados"] += 1
    await _ensure_worker()
    await STATE.cola.put({"msg": msg, "encolado_en": datetime.utcnow().isoformat()})
    return True