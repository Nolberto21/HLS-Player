/* ============================================================
   PROGRESO FFMPEG (INLINE Y MODAL INDEPENDIENTE)
   ============================================================ */
function startProgressPolling(mediaId) {
  stopProgressPolling();
  currentProgressId = mediaId;
  pollProgress(mediaId);
  progressInterval = setInterval(() => pollProgress(mediaId), 2000);
}

function stopProgressPolling() {
  if (progressInterval) {
    clearInterval(progressInterval);
    progressInterval = null;
  }
  currentProgressId = null;
}

async function pollProgress(mediaId) {
  if (mediaId !== currentProgressId) return;
  try {
    const data = await fetch(`${SERVER_URL}/progress/${mediaId}`).then(r => r.json());

    if (data.status === 'completed') {
      stopProgressPolling();
      document.getElementById('progressPct').textContent = '100%';
      document.getElementById('progressBar').style.width = '100%';
      document.getElementById('progressTitle').textContent = '✅ Completado';
      document.getElementById('progressStage').textContent = 'Listo para reproducir';
      showToast('Transcodificación completada', 'success');
      setTimeout(() => {
        document.getElementById('progressPanel').classList.remove('show');
        loadList(true);
      }, 1500);
      return;
    }

    if (data.status === 'error') {
      stopProgressPolling();
      document.getElementById('progressPct').textContent = '⚠️';
      document.getElementById('progressTitle').textContent = '❌ Error';
      document.getElementById('progressStage').textContent = data.error || 'Error desconocido';
      showToast('Error en la transcodificación', 'error');
      return;
    }

    const pct = Math.min(100, data.progress || 0);
    document.getElementById('progressPct').textContent = pct + '%';
    document.getElementById('progressBar').style.width = pct + '%';
    document.getElementById('progressTitle').textContent = 'Procesando video…';
    document.getElementById('progressStage').textContent = data.etapa || 'Preparando…';
    document.getElementById('progressQuality').textContent = data.calidad_actual || '—';

    const total = data.total_duracion || 0;
    const actual = data.tiempo_actual || 0;
    const fmt = (s) => {
      s = Math.floor(s);
      const m = Math.floor(s / 60);
      const sec = s % 60;
      return `${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`;
    };
    document.getElementById('progressTime').textContent = `${fmt(actual)} / ${fmt(total)}`;
    document.getElementById('progressFps').textContent = `FPS: ${data.fps || 0}`;
  } catch (e) {
    console.error('Progress:', e);
  }
}

/* Panel flotante independiente */
let indepProgressInterval = null;
let indepProgressId = null;

async function showIndepProgress(mediaId) {
  const modal = document.getElementById('independentProgressModal');
  if (!modal) return;
  modal.style.display = 'block';

  document.getElementById('indepProgressTitle').textContent = `Obteniendo datos...`;
  document.getElementById('indepProgressStage').textContent = 'Iniciando...';
  document.getElementById('indepProgressPct').textContent = '0%';
  document.getElementById('indepProgressBar').style.width = '0%';
  document.getElementById('indepProgressQuality').textContent = '—';

  if (indepProgressInterval) clearInterval(indepProgressInterval);
  indepProgressId = mediaId;

  try {
    const status = await fetch(`${SERVER_URL}/status/${mediaId}`).then(r => r.json());

    let titulo = status.description;
    if (!titulo) titulo = status.display_name;
    if (!titulo && status.original_filename) titulo = status.original_filename.split('.').slice(0, -1).join('.');
    if (!titulo) titulo = mediaId;

    titulo = titulo.replace(/\s+/g, ' ').trim();
    if (titulo.length > 35) titulo = titulo.substring(0, 32) + '...';

    const titleEl = document.getElementById('indepProgressTitle');
    titleEl.innerHTML = `<span style="display:block; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${escapeHtml(titulo)}">${escapeHtml(titulo)}</span>`;

    if (status.status === 'completed') {
      document.getElementById('indepProgressStage').textContent = '✅ Completado';
      document.getElementById('indepProgressPct').textContent = '100%';
      document.getElementById('indepProgressBar').style.width = '100%';
      setTimeout(closeIndepProgress, 3000);
      return;
    }
  } catch (e) {
    document.getElementById('indepProgressTitle').textContent = 'Error de conexión';
  }

  pollIndepProgress(mediaId);
  indepProgressInterval = setInterval(() => pollIndepProgress(mediaId), 2000);
}

async function pollIndepProgress(mediaId) {
  if (mediaId !== indepProgressId) return;
  try {
    const data = await fetch(`${SERVER_URL}/progress/${mediaId}`).then(r => r.json());

    if (data.status === 'completed') {
      clearInterval(indepProgressInterval);
      indepProgressInterval = null;
      document.getElementById('indepProgressPct').textContent = '100%';
      document.getElementById('indepProgressBar').style.width = '100%';
      document.getElementById('indepProgressStage').textContent = '✅ Completado';
      loadList(true);
      setTimeout(closeIndepProgress, 3000);
      return;
    }

    if (data.status === 'error') {
      clearInterval(indepProgressInterval);
      document.getElementById('indepProgressStage').textContent = '❌ ' + (data.error || 'Error');
      document.getElementById('indepProgressPct').textContent = '⚠️';
      return;
    }

    const pct = Math.min(100, data.progress || 0);
    document.getElementById('indepProgressPct').textContent = pct + '%';
    document.getElementById('indepProgressBar').style.width = pct + '%';
    document.getElementById('indepProgressStage').textContent = data.etapa || 'Procesando...';
    document.getElementById('indepProgressQuality').textContent = data.calidad_actual || '—';

    const total = data.total_duracion || 0;
    const actual = data.tiempo_actual || 0;
    const fmt = (s) => {
      s = Math.floor(s);
      return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
    };
    document.getElementById('indepProgressTime').textContent = `${fmt(actual)} / ${fmt(total)}`;
  } catch (e) {}
}

function closeIndepProgress() {
  const modal = document.getElementById('independentProgressModal');
  if (modal) modal.style.display = 'none';
  if (indepProgressInterval) {
    clearInterval(indepProgressInterval);
    indepProgressInterval = null;
  }
  indepProgressId = null;
}