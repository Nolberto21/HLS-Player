/* ============================================================
   NÚCLEO DEL REPRODUCTOR Y CALIDADES
   ============================================================ */
async function playVideo(mediaId) {
  const video = document.getElementById('video');

  let earlyStatus;
  try {
    earlyStatus = await fetch(`${SERVER_URL}/status/${mediaId}`).then(r => r.json());

    if (earlyStatus.status === 'processing') {
      return showIndepProgress(mediaId);
    }
    if (earlyStatus.status === 'error') {
      showToast('Error: ' + (earlyStatus.error || 'desconocido'), 'error');
      return;
    }
    if (currentMediaId === mediaId && video.src) {
      video.play().catch(() => {});
      return;
    }
  } catch (e) {
    showToast('No se pudo obtener el estado del video', 'error');
    return;
  }

  const titleEl = document.getElementById('videoTitle');
  const metaEl = document.getElementById('videoMeta');
  const infoPanel = document.getElementById('infoPanel');
  const progressPanel = document.getElementById('progressPanel');

  stopProgressPolling();

  if (hls) { hls.destroy(); hls = null; window.hls = null; }
  video.pause();
  video.removeAttribute('src');
  video.load();

  document.getElementById('progressBuffered').style.width = '0%';
  document.getElementById('progressPlayed').style.width = '0%';
  document.getElementById('progressThumb').style.left = '0%';
  document.getElementById('timeDisplay').textContent = '00:00 / 00:00';

  currentMediaId = mediaId;
  currentMediaHasTodus = !!earlyStatus.en_todus;
  activeQualityLevel = -1;
  updateResubirCalidadButton();
  startHlsStatusPolling(mediaId);
  document.getElementById('qualitySelector').querySelectorAll('.quality-badge:not(.auto)').forEach(b => b.remove());
  infoPanel.style.display = 'none';
  progressPanel.classList.remove('show');
  setSourceBadge(null);
  setStatus('loading', 'Cargando…');
  titleEl.textContent = earlyStatus.display_name || mediaId;
  metaEl.textContent = '';

  titleEl.textContent = earlyStatus.display_name || mediaId;
  metaEl.textContent = earlyStatus.description ? earlyStatus.description.substring(0, 100) : '';
  infoPanel.style.display = 'block';
  document.getElementById('codecInfo').textContent = earlyStatus.codec || 'H.264';
  document.getElementById('profileInfo').textContent = earlyStatus.compression_profile || '-';

  const hostInfoEl = document.getElementById('hostInfo');
  const todusHls = earlyStatus.todus_hls || {};
  const hostActivo = todusHls.host || (earlyStatus.en_todus ? 'stickers' : null);
  if (hostActivo === 'stream') {
    hostInfoEl.innerHTML = '<span style="display:inline-flex;align-items:center;gap:4px;background:rgba(124,92,255,.15);color:#a78bfa;padding:2px 8px;border-radius:6px;font-size:.8rem;"><i class="fas fa-server"></i> stream</span>';
  } else if (hostActivo === 'stickers') {
    hostInfoEl.innerHTML = '<span style="display:inline-flex;align-items:center;gap:4px;background:rgba(34,197,94,.12);color:#22c55e;padding:2px 8px;border-radius:6px;font-size:.8rem;"><i class="fas fa-server"></i> stickers</span>';
  } else {
    hostInfoEl.textContent = 'Local';
  }

  const descEl = document.getElementById('descriptionInfo');
  if (earlyStatus.description) {
    descEl.textContent = earlyStatus.description;
    descEl.className = 'text';
  } else {
    descEl.textContent = 'Sin descripción';
    descEl.className = 'text empty';
  }

  setSourceBadge(
    earlyStatus.hls_source === 'todus' ? 'todus' : null,
    hostActivo
  );

  const url = `${SERVER_URL}/stream/${mediaId}/master.m3u8`;
  loadHls(url, video);
}

function loadHls(url, video) {
  if (Hls.isSupported()) {
    hls = new Hls({
      enableWorker: true,

	  // Objetivo y tope de buffer delantero
      maxBufferLength: 600,
      maxMaxBufferLength: 1500,
	  
	  // Límite de bytes para no acumular RAM ni pedir de más
	  maxBufferSize: 80 * 1000 * 1000,      // 80 MB

	  // Liberar lo ya reproducido
	  backBufferLength: 60,        // 60 s detrás

	  // Behavior en red inestable
	  maxLoadingRetry: 10,
	  startFragPrefetch: true,

	  // Reintentos y tolerancia
	  manifestLoadingMaxRetry: 6,
	  levelLoadingMaxRetry: 6,
	  fragLoadingMaxRetry: 10,
	  fragLoadingRetryDelay: 1000,
	  fragLoadingMaxRetryTimeout: 15000,

	  // No descargar demasiado agresivamente
	  maxBufferHole: 0.5,
	  lowLatencyMode: false,
	  
    });
    window.hls = hls;
    hls.loadSource(url);
    hls.attachMedia(video);

    hls.on(Hls.Events.MANIFEST_PARSED, (event, data) => {
      qualityLevels = data.levels || [];
      buildQualitySelector(qualityLevels);
      setStatus('playing', 'Reproduciendo');
      video.play().catch(() => setStatus('idle', 'Pulsa play'));
      showToast('Video cargado', 'success');
    });

    hls.on(Hls.Events.LEVEL_SWITCHED, (event, data) => {
      activeQualityLevel = data.level;
      updateResubirCalidadButton();
      const level = hls.levels[data.level];
      if (level) {
        document.getElementById('bitrateInfo').textContent = `${Math.round(level.bitrate / 1000)} Kbps`;
        document.getElementById('resolutionInfo').textContent = `${level.width}x${level.height}`;
        updateQualityActive(data.level);
      }
    });

    hls.on(Hls.Events.ERROR, (event, data) => {
      console.error('[HLS]', data);
      if (data.fatal) {
        setStatus('error', 'Error');
        showToast('Error HLS: ' + (data.details || 'desconocido'), 'error');
      }
    });
  } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
    video.src = url;
    video.addEventListener('loadedmetadata', () => {
      setStatus('playing', 'Reproduciendo');
      video.play().catch(() => setStatus('idle', 'Pulsa play'));
    }, { once: true });
    video.addEventListener('error', () => {
      setStatus('error', 'Error');
      showToast('No se pudo cargar el video', 'error');
    }, { once: true });
  } else {
    setStatus('error', 'No soportado');
    showToast('Tu navegador no soporta HLS', 'error');
  }
}

function buildQualitySelector(levels) {
  const container = document.getElementById('qualitySelector');
  container.querySelectorAll('.quality-badge:not(.auto)').forEach(b => b.remove());

  const sorted = levels
    .map((lvl, idx) => ({ ...lvl, idx }))
    .sort((a, b) => (b.height || 0) - (a.height || 0));

  sorted.forEach(lvl => {
    const badge = document.createElement('span');
    badge.className = 'quality-badge';
    badge.dataset.level = lvl.idx;
    badge.innerHTML = `${lvl.height}p <span class="bitrate">(${Math.round(lvl.bitrate / 1000)}k)</span>`;
    badge.onclick = () => switchQuality(lvl.idx);
    container.appendChild(badge);
  });
}

function updateResubirCalidadButton() {
  const button = document.getElementById('resubirCalidadBtn');
  if (!button) return;
  const hasLevel = activeQualityLevel >= 0 && activeQualityLevel < qualityLevels.length;
  button.disabled = !currentMediaId || !currentMediaHasTodus || !hasLevel || qualityUploadInProgress;
  button.title = !currentMediaId ? 'Reproduce un video primero'
    : !currentMediaHasTodus ? 'Este video todavía no está subido a ToDus'
    : !hasLevel ? 'Espera a que el reproductor detecte la calidad activa'
    : qualityUploadInProgress ? 'Resubida en curso'
    : `Resubir solo ${qualityLevels[activeQualityLevel].height}p a ToDus`;
}

async function resubirCalidadActual() {
  if (!currentMediaId || !currentMediaHasTodus || qualityUploadInProgress
      || activeQualityLevel < 0 || !qualityLevels[activeQualityLevel]) return;

  const mediaId = currentMediaId;
  const level = qualityLevels[activeQualityLevel];
  const quality = `${level.height}p`;
  const video = document.getElementById('video');
  const wasPlaying = !video.paused && !video.ended;
  const button = document.getElementById('resubirCalidadBtn');

  qualityUploadInProgress = true;
  updateResubirCalidadButton();
  button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Resubiendo…';
  renderHlsStatusItem('hlsRemoteStatus', 'warn', `Resubiendo ${quality}`, 'Preparando archivos…');

  try {
    // Manual: si hay posición de reproducción, resubida parcial
    const position = isFinite(video.currentTime) ? video.currentTime : 0;
    const sincePlayback = position > 5 ? '?since_playback=true' : '';
    const response = await fetch(
      `${SERVER_URL}/api/todus/upload/${encodeURIComponent(mediaId)}/${encodeURIComponent(quality)}${sincePlayback}`,
      { method: 'POST' }
    );
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `HTTP ${response.status}`);
    if (mediaId !== currentMediaId) return;

    const playingLevel = hls && hls.levels[activeQualityLevel];
    if (playingLevel && playingLevel.height === level.height) {
      const urls = Array.isArray(playingLevel.url) ? playingLevel.url.slice() : [playingLevel.url];
      const refreshToken = Date.now();
      const refreshedUrls = urls.map(url => {
        const playlistUrl = new URL(url, window.location.href);
        playlistUrl.searchParams.set('refresh', refreshToken);
        return playlistUrl.toString();
      });
      playingLevel.url = Array.isArray(playingLevel.url) ? refreshedUrls : refreshedUrls[0];
      playingLevel.details = null;
      hls.stopLoad();
      hls.startLoad(video.currentTime);
      if (wasPlaying) video.play().catch(() => {});
    }
    const modo = data.parcial ? 'parcial' : 'completa';
    showToast(`✅ Calidad ${quality} resubida (${modo}); la reproducción continúa`, 'success');
    pollHlsStatus(mediaId);
  } catch (e) {
    console.error('Resubir calidad:', e);
    showToast(`❌ No se pudo resubir ${quality}: ${e.message}`, 'error');
    renderHlsStatusItem('hlsRemoteStatus', 'err', `Error en ${quality}`, e.message);
  } finally {
    qualityUploadInProgress = false;
    button.innerHTML = '<i class="fas fa-cloud-upload-alt"></i> Resubir calidad a ToDus';
    updateResubirCalidadButton();
  }
}

function switchQuality(levelIndex) {
  if (!hls) return;
  if (levelIndex === -1) {
    hls.currentLevel = -1;
    activeQualityLevel = -1;
    updateResubirCalidadButton();
    document.getElementById('bitrateInfo').textContent = 'Adaptativo';
    updateQualityActive(-1);
    showToast('Calidad automática', 'info');
  } else if (levelIndex >= 0 && levelIndex < qualityLevels.length) {
    hls.currentLevel = levelIndex;
    activeQualityLevel = levelIndex;
    updateResubirCalidadButton();
    const lvl = qualityLevels[levelIndex];
    document.getElementById('bitrateInfo').textContent = `${Math.round(lvl.bitrate / 1000)} Kbps`;
    updateQualityActive(levelIndex);
    showToast(`Calidad ${lvl.height}p`, 'info');
  }
}

function updateQualityActive(activeLevel) {
  document.querySelectorAll('.quality-badge').forEach(b => {
    b.classList.remove('active');
    const lvl = parseInt(b.dataset.level);
    if (lvl === activeLevel) b.classList.add('active');
  });
}

function toggleFullscreen() {
  const wrapper = document.getElementById('playerWrapper');
  if (!document.fullscreenElement) {
    wrapper.requestFullscreen().catch(err => console.log(err));
  } else {
    document.exitFullscreen();
  }
}

function toggleFitMode() {
  const video = document.getElementById('video');
  const btn = document.getElementById('btn-fit-mode');
  const isCover = video.classList.toggle('fit-cover');

  if (isCover) {
    btn.classList.add('active-fit');
    btn.title = "Rellenar pantalla (puede recortar bordes)";
    showToast('Modo Rellenar', 'info');
  } else {
    btn.classList.remove('active-fit');
    btn.title = "Ajustar a pantalla (mantiene proporción)";
    showToast('Modo Ajustar', 'info');
  }
}
