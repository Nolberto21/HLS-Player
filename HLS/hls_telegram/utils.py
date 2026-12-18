"""Utilidades de formato, validación de videos y permisos."""

from pathlib import Path

from pyrogram.types import Message

import hls_core
from .config import OWNER_ID

_VIDEO_EXTS = {
    ".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv",
    ".m4v", ".3gp", ".mpg", ".mpeg", ".wmv",
}


def _is_owner(msg: Message) -> bool:
    return bool(msg.from_user and msg.from_user.id == OWNER_ID)


def _is_video(msg: Message) -> bool:
    if not msg or not msg.media:
        return False
    if msg.video:
        return True
    if msg.document:
        name = (msg.document.file_name or "").lower()
        if any(name.endswith(ext) for ext in _VIDEO_EXTS):
            return True
        mime = (msg.document.mime_type or "").lower()
        if "video" in mime:
            return True
    return False


def _filename_from_msg(msg: Message) -> str:
    if msg.video and msg.video.file_name:
        return msg.video.file_name
    if msg.document and msg.document.file_name:
        return msg.document.file_name
    text = (msg.caption or msg.text or "").strip()
    if text:
        safe = hls_core._sanitize(text[:80])
        if safe:
            return f"{safe}.mp4"
    return f"video_{msg.id}.mp4"


def _msg_size(msg: Message) -> int:
    try:
        if msg.video and msg.video.file_size:
            return msg.video.file_size
        if msg.document and msg.document.file_size:
            return msg.document.file_size
    except Exception:
        pass
    return 0


def _fmt_bytes(n: int) -> str:
    if not n:
        return "0 B"
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    if n < 1024 * 1024 * 1024:
        return f"{n / 1024 / 1024:.1f} MB"
    return f"{n / 1024 / 1024 / 1024:.2f} GB"


def _fmt_eta(sec: int) -> str:
    if not sec or sec <= 0:
        return "--:--"
    m = sec // 60
    s = sec % 60
    return f"{m:02d}:{s:02d}"


def _bar(pct: int, width: int = 18) -> str:
    pct = max(0, min(100, int(pct)))
    filled = int(width * pct / 100)
    return "█" * filled + "░" * (width - filled)


def _render_status_text(
    state: str,
    filename: str = "",
    downloaded: int = 0,
    total: int = 0,
    speed: float = 0,
    eta: int = 0,
    queue_len: int = 0,
    error: str = "",
    etapa: str = "",
    calidad: str = "",
    pct_override: int = None,
) -> str:
    if state == "queued":
        head = "🕒 **En cola…**"
    elif state == "downloading":
        head = "⬇️ **Descargando desde Telegram…**"
    elif state == "downloaded":
        head = "✅ **Descarga completada**"
    elif state == "processing":
        head = "⚙️ **Procesando HLS…**"
    elif state == "completed":
        head = "✅ **Listo**"
    elif state == "error":
        head = "❌ **Error**"
    else:
        head = f"**{state}**"

    lines = [head]
    if filename:
        fn = filename if len(filename) <= 40 else filename[:37] + "..."
        lines.append(f"📄 `{fn}`")

    if state in ("downloading", "downloaded", "processing", "completed"):
        if pct_override is not None:
            pct = max(0, min(100, int(pct_override)))
        else:
            pct = int(downloaded * 100 / total) if total else 0
        lines.append(f"`{_bar(pct)}` **{pct}%**")
        if state in ("downloading", "downloaded"):
            lines.append(f"📦 {_fmt_bytes(downloaded)} / {_fmt_bytes(total)}")
        if state == "downloading":
            lines.append(f"⚡ {_fmt_bytes(int(speed))}/s · ⏱ ETA {_fmt_eta(eta)}")
        if state == "processing" and etapa:
            extra = f"🎬 {etapa}"
            if calidad:
                extra += f" · `{calidad}`"
            lines.append(extra)

    if queue_len > 1:
        lines.append(f"📥 Cola: {queue_len} pendiente(s)")

    if error:
        lines.append(f"⚠️ `{error[:200]}`")

    return "\n".join(lines)