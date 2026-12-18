/* ============================================================
   INICIALIZACIÓN, AUTO-REFRESH Y HEARTBEAT
   ============================================================ */
document.addEventListener('DOMContentLoaded', () => {
  initCustomPlayer();
  initFilters();
  loadStorage();
  loadList(true);

  setInterval(loadStorage, 30000);

  setInterval(() => {
    const video = document.getElementById('video');
    if (!video.paused && currentMediaId) return;
    refreshListSoft();
  }, 120000);

  const params = new URLSearchParams(window.location.search);
  const videoId = params.get('video');
  if (videoId) {
    setTimeout(() => playVideo(videoId), 300);
  }
});

/* Heartbeat → /api/playback/{media_id} */
(function () {
  const INTERVAL_MS = 3000;
  let lastSent = 0;
  let lastMediaId = null;

  function getMediaId() {
    try {
      return new URLSearchParams(window.location.search).get('video') || currentMediaId;
    } catch (e) { return currentMediaId; }
  }

  function getCurrentQuality() {
    try {
      const h = window.hls || hls;
      if (h && h.levels && typeof h.currentLevel === 'number' && h.currentLevel >= 0) {
        const lvl = h.levels[h.currentLevel];
        if (lvl && lvl.height) return lvl.height + 'p';
      }
    } catch (e) {}
    return null;
  }

  function sendHeartbeat() {
    const mediaId = getMediaId();
    if (!mediaId) return;
    const video = document.querySelector('video');
    if (!video || !isFinite(video.currentTime)) return;

    const now = Date.now();
    if (now - lastSent < INTERVAL_MS && lastMediaId === mediaId) return;
    lastSent = now;
    lastMediaId = mediaId;

    fetch('/api/playback/' + encodeURIComponent(mediaId), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        position: video.currentTime,
        quality: getCurrentQuality(),
        playing: !video.paused && !video.ended,
      }),
      keepalive: true,
    }).catch(function () {});
  }

  setInterval(sendHeartbeat, INTERVAL_MS);
})();

console.log('🎬 Player cargado');
