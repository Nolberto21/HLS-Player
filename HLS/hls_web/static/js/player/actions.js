/* ============================================================
   DESCARGAS, SUBIDA A TODUS Y ELIMINACIÓN
   ============================================================ */
function downloadVideo(mediaId, uiId) {
  const select = document.getElementById(`quality_${uiId}`);
  const quality = select ? select.value : '';

  if (!quality) {
    showToast('Selecciona una calidad primero', 'warning');
    return;
  }

  showToast(`Iniciando descarga de ${quality}…`, 'info');
  const url = `${SERVER_URL}/download/${mediaId}/${quality}`;

  const a = document.createElement('a');
  a.href = url;
  a.download = '';
  a.style.display = 'none';
  document.body.appendChild(a);
  a.click();
  setTimeout(() => a.remove(), 1000);
}

async function uploadToTodus(mediaId) {
  if (uploadingSet.has(mediaId)) return;

  const item = allVideos.find(v => v.media_id === mediaId);
  const alreadyInTodus = !!(item && item.en_todus);
  const force = alreadyInTodus;

  uploadingSet.add(mediaId);
  refreshTodusButton(mediaId);

  showToast(
    alreadyInTodus ? '☁️ Re-subiendo a ToDus (forzado)…' : '☁️ Subiendo a ToDus…',
    'info'
  );

  try {
    const url = `${SERVER_URL}/api/todus/upload/${mediaId}${force ? '?force=true' : ''}`;
    const res = await fetch(url, { method: 'POST' });
    const data = await res.json().catch(() => ({}));

    if (!res.ok) {
      throw new Error(data.detail || data.error || `HTTP ${res.status}`);
    }

    if (data.status === 'already') {
      showToast('ℹ️ Ya estaba en ToDus (usa Re-subir para forzar)', 'warning');
    } else if (data.status === 'ok') {
      const host = (data.todus_hls || {}).host || 'stickers';
      showToast(`✅ Subido a ToDus (${host})`, 'success');
      loadList(true);
    } else {
      showToast('Respuesta inesperada del servidor', 'warning');
    }
  } catch (e) {
    console.error('uploadToTodus:', e);
    showToast('❌ Error al subir a ToDus: ' + (e.message || 'desconocido'), 'error');
  } finally {
    uploadingSet.delete(mediaId);
    refreshTodusButton(mediaId);
  }
}

function refreshTodusButton(mediaId) {
  const btn = document.getElementById(`todusbtn_${mediaId}`);
  if (!btn) return;
  const item = allVideos.find(v => v.media_id === mediaId);
  if (!item) return;
  const isUploading = uploadingSet.has(mediaId);
  const hasLocal = !item.hls_local_borrado;
  const label = item.en_todus
    ? (isUploading ? 'Re-subiendo…' : 'Re-subir')
    : (isUploading ? 'Subiendo…' : 'Subir');
  btn.disabled = isUploading || !hasLocal;
  btn.title = !hasLocal
    ? 'HLS local borrado: no se puede subir'
    : (item.en_todus
        ? 'Re-subir a ToDus (por si se borró del bucket)'
        : 'Subir a ToDus');
  btn.innerHTML = `
    ${isUploading
      ? '<i class="fas fa-spinner fa-spin"></i>'
      : '<i class="fas fa-cloud-upload-alt"></i>'}
    <span>${label}</span>`;
}

async function deleteVideo(mediaId, source = 'all') {
  let textoConfirm = 'el video completo (ToDus y Local)';
  if (source === 'todus') textoConfirm = 'SOLO la versión en ToDus';
  if (source === 'local') textoConfirm = 'SOLO la copia Local';

  if (!confirm(`¿Eliminar ${textoConfirm}?\n\nEsta acción no se puede deshacer.`)) return;

  try {
    showToast('Eliminando…', 'info');
    const res = await fetch(`${SERVER_URL}/media/${mediaId}?source=${source}`, { method: 'DELETE' });

    if (!res.ok) throw new Error('Error al eliminar');
    const data = await res.json();

    let msg = '✅ Eliminado';
    if (data.todus_deleted > 0) msg += ` · ${data.todus_deleted} archivos ToDus`;
    if (data.local_deleted) msg += ' · Archivos locales';
    showToast(msg, 'success');

    if (currentMediaId === mediaId) {
      const sourceBadgeVisible = document.getElementById('sourceBadge').style.display !== 'none';
      const borroLocal = (source === 'all' || source === 'local');
      const borroTodus = (source === 'all' || source === 'todus');

      const estabaDesdeTodus = sourceBadgeVisible;
      const afecta =
        (estabaDesdeTodus && borroTodus) ||
        (!estabaDesdeTodus && borroLocal);

      if (afecta) {
        const video = document.getElementById('video');
        video.pause();
        video.removeAttribute('src');
        video.load();
        if (hls) { hls.destroy(); hls = null; window.hls = null; }

        document.getElementById('videoTitle').textContent = 'Sin video cargado';
        document.getElementById('videoMeta').textContent = '';
        document.getElementById('infoPanel').style.display = 'none';
        document.getElementById('progressPanel').classList.remove('show');
        setStatus('idle', 'Esperando');
        setSourceBadge(null);
        currentMediaId = null;
        stopProgressPolling();
        stopHlsStatusPolling();
        document.getElementById('hlsStatusPanel').classList.remove('show');
      }
    }

    await refreshListSoft();
    loadStorage();
  } catch (e) {
    console.error('Delete:', e);
    showToast('Error al eliminar el video', 'error');
  }
}