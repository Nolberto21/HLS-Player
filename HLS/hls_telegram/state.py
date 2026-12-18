"""Estado global del bot y throttle de ediciones en Telegram."""

import asyncio
import time

from pyrogram.errors import FloodWait
from pyrogram.types import Message


class BotState:
    def __init__(self):
        self.client = None
        self.procesando = False
        self.activo = False
        self.cola = asyncio.Queue()
        self.worker_task = None
        self.procesados = set()
        self.en_cola = set()
        self.status_msgs = {}
        self.estadisticas = {
            "encolados": 0,
            "descargados": 0,
            "errores": 0,
            "iniciado": None,
        }


STATE = BotState()

_LAST_EDIT = {}
_EDIT_LOCK = {}
MIN_EDIT_INTERVAL = 8.0


def _get_edit_lock(msg_id: int) -> asyncio.Lock:
    if msg_id not in _EDIT_LOCK:
        _EDIT_LOCK[msg_id] = asyncio.Lock()
    return _EDIT_LOCK[msg_id]


async def _edit_status(msg: Message, text: str, msg_id: int = None):
    if not msg:
        return
    mid = msg_id or msg.id
    lock = _get_edit_lock(mid)
    async with lock:
        now = time.time()
        last = _LAST_EDIT.get(mid, 0)
        if now - last < MIN_EDIT_INTERVAL:
            return
        try:
            await msg.edit_text(text)
            _LAST_EDIT[mid] = time.time()
        except FloodWait as e:
            print(f"[EDIT] FloodWait {e.value}s (skip, msg {mid})")
            _LAST_EDIT[mid] = time.time() + min(e.value, 30)
        except Exception as e:
            if "not modified" not in str(e).lower():
                print(f"[EDIT] {e}")