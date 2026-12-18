"""Watcher que repara los HLS subidos a ToDus cada 5 s."""
import asyncio

import hls_core
from hls_core import (
    MEDIA_DIR,
    RUNTIME,
    list_videos,
    reparar_hls_todus,
    get_playback_position,
    get_playback_quality,
)
from .deps import (
    _TODUS_REPAIR_LOCK,
    _TODUS_STATUS_CACHE,
    _get_todus_job,
    _run_blocking,
    _set_todus_job,
)


async def _vigilar_hls_todus():
    """Cada 5 s repara los HLS completados.

    Si el reproductor está enviando heartbeat (video reproduciéndose), la
    reparación es PARCIAL: solo se resuben los segmentos de la calidad
    activa desde `posición − 30 s` hasta el final, priorizando los futuros.
    Si no hay heartbeat, se hace reparación completa como antes.
    """
    while True:
        try:
            if RUNTIME.auto_reparar_todus:
                async with _TODUS_REPAIR_LOCK:
                    videos, _ = await _run_blocking(list_videos, 0)
                    for media_id, media in videos:
                        if (media.get("status") != "completed"
                                or media.get("hls_local_borrado")):
                            continue
                        active_job = _get_todus_job(media_id)
                        if active_job.get("status") in ("uploading", "checking", "repairing"):
                            continue
                        local_root = MEDIA_DIR / media.get("internal_id", "")
                        if not local_root.is_dir():
                            continue

                        position = get_playback_position(media_id)
                        active_quality = get_playback_quality(media_id)

                        from_seconds = None
                        current_position = None
                        only_quality = None

                        if position is not None:
                            from_seconds = max(
                                0.0,
                                position - hls_core.PLAYBACK_REPAIR_BUFFER_SECONDS,
                            )
                            current_position = position
                            only_quality = active_quality

                        modo = "parcial" if from_seconds is not None else "completo"
                        msg = f"Comprobando archivos remotos (modo {modo}"
                        if only_quality:
                            msg += f", calidad {only_quality}"
                        if from_seconds is not None:
                            msg += f", desde {int(from_seconds)}s"
                        msg += ")"
                        _set_todus_job(media_id, status="checking",
                                       action="repair", message=msg)

                        def _repair_progress(done, total, filename):
                            _set_todus_job(
                                media_id, status="repairing", action="repair",
                                message=f"Resubiendo archivo {done}/{total}: {filename}",
                                archivos_subidos=done, archivos_total=total,
                            )

                        resultado = await _run_blocking(
                            reparar_hls_todus, media_id, _repair_progress,
                            from_seconds, current_position, only_quality,
                        )

                        if (resultado.get("estado") in ("error", "parcial")
                                or resultado.get("errores")):
                            _set_todus_job(
                                media_id,
                                status="error" if resultado.get("estado") == "error" else "partial",
                                action="repair",
                                message="Reparación con archivos pendientes",
                                error=resultado.get("errores", resultado.get("error")),
                            )
                            print(f"[TODUS-WATCH] {media_id}: {resultado}")
                        elif resultado.get("archivos_subidos"):
                            _TODUS_STATUS_CACHE.pop(media_id, None)
                            _set_todus_job(
                                media_id, status="completed", action="repair",
                                message=(f"Reparación {modo} completada: "
                                         f"{resultado['archivos_subidos']} archivo(s) subidos"),
                                archivos_subidos=resultado["archivos_subidos"],
                            )
                            print(f"[TODUS-WATCH] {media_id}: "
                                  f"{resultado['archivos_subidos']} reparado(s) ({modo})")
                        else:
                            _TODUS_STATUS_CACHE.pop(media_id, None)
                            _set_todus_job(
                                media_id, status="idle", action=None,
                                message=f"Revisión automática ({modo}) sin archivos que subir",
                                archivos_subidos=0,
                            )
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[TODUS-WATCH] Error verificando ToDus: {e}")
        await asyncio.sleep(5)
