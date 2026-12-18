/* ============================================================
   POLLING DE ESTADO HLS (LOCAL / TODUS)
   ============================================================ */
function stopHlsStatusPolling() {
  if (hlsStatusInterval) clearInterval(hlsStatusInterval);
  hlsStatusInterval = null;
  hlsStatusRequestId++;
}

function startHlsStatusPolling(mediaId) {
  stopHlsStatusPolling();
  const panel = document.getElementById('hlsStatusPanel');
  if (panel) panel.classList.add('show');
  pollHlsStatus(mediaId);
  hlsStatusInterval = setInterval(() => pollHlsStatus(mediaId), 3000);
}

async function pollHlsStatus(mediaId) {
  if (mediaId !== currentMediaId) return;
  const requestId = hlsStatusRequestId;
  try {
    const response = await fetch(
      `${SERVER_URL}/api/media/${encodeURIComponent(mediaId)}/hls-status`,
      { cache: 'no-store' }
    );
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (requestId !== hlsStatusRequestId || mediaId !== currentMediaId) return;

    const local = data.local || {};
    if (data.hls_local_borrado) {
      renderHlsStatusItem('hlsLocalStatus', 'warn', 'Servidor local', 'Archivos locales borrados');
    } else if (local.available) {
      renderHlsStatusItem(
        'hlsLocalStatus', 'ok', 'Servidor local',
        `${local.files} archivos · ${formatHlsBytes(local.bytes)} · ${
          Object.entries(local.qualities || {})
            .filter(([, q]) => q.available)
            .map(([q]) => q)
            .join(', ') || 'sin calidades'
        }`
      );
    } else {
      renderHlsStatusItem('hlsLocalStatus', 'err', 'Servidor local', 'No se encontraron archivos HLS');
    }

    const remote = data.remote || {};
    const job = remote.job || {};
    const labels = {
      available: `Disponible · ${remote.files || 0} archivos${remote.qualities_ok?.length ? ` · ${remote.qualities_ok.join(', ')}` : ''}`,
      partial: `Incompleto · faltan: ${(remote.qualities_missing || []).join(', ') || 'archivos HLS'}`,
      missing: 'No se encontraron archivos remotos',
      unreachable: 'No se pudo verificar ToDus (error de conexión)',
      not_uploaded: 'Aún no subido a ToDus',
      uploading: 'Subiendo archivos a ToDus…',
      checking: 'Comprobando archivos en ToDus…',
      repairing: 'Resubiendo archivos faltantes…',
      error: `Error al subir: ${job.message || remote.error || 'revisa el servidor'}`,
    };
    let remoteState = remote.status || 'not_uploaded';
    let remoteTitle = remoteState === 'uploading' || remoteState === 'repairing'
      ? (job.action === 'resubir' || job.action === 'repair' ? 'Resubiendo a ToDus' : 'Subiendo a ToDus')
      : remoteState === 'checking' ? 'Verificando ToDus' : 'ToDus';
    let remoteText = labels[remoteState] || remoteState;
    if (['uploading', 'checking', 'repairing'].includes(job.status) && job.message) remoteText = job.message;
    if (job.status === 'completed' && job.message) remoteText = job.message;
    if (job.status === 'partial') remoteText = job.message || 'Reparación parcial; quedan archivos pendientes';
    const remoteClass = remoteState === 'available' || job.status === 'completed' ? 'ok'
      : ['partial', 'missing', 'uploading', 'checking', 'repairing'].includes(remoteState) ? 'warn'
      : ['unreachable', 'error'].includes(remoteState) ? 'err' : '';
    renderHlsStatusItem('hlsRemoteStatus', remoteClass, remoteTitle, remoteText);
    document.getElementById('hlsStatusUpdated').textContent = `Actualizado ${new Date().toLocaleTimeString()}`;
  } catch (e) {
    if (requestId !== hlsStatusRequestId) return;
    renderHlsStatusItem('hlsRemoteStatus', 'err', 'Estado del servidor', 'No se pudo consultar el estado HLS');
    console.error('HLS status:', e);
  }
}
