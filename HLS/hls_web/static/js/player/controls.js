/* ============================================================
   CONTROLES PERSONALIZADOS DEL VIDEO
   ============================================================ */
function initCustomPlayer() {
  const video = document.getElementById('video');
  const playerWrapper = document.getElementById('playerWrapper');
  const customControls = document.getElementById('customControls');

  const playPauseBtn = document.getElementById('playPauseBtn');
  const muteBtn = document.getElementById('muteBtn');
  const volumeBar = document.getElementById('volumeBar');
  const timeDisplay = document.getElementById('timeDisplay');

  const progressContainer = document.getElementById('progressContainer');
  const progressBuffered = document.getElementById('progressBuffered');
  const progressPlayed = document.getElementById('progressPlayed');
  const progressThumb = document.getElementById('progressThumb');

  function updateBuffered() {
    if (!video.duration || !isFinite(video.duration) || video.buffered.length === 0) {
      progressBuffered.style.width = '0%';
      return;
    }
    const currentTime = video.currentTime;
    let bufferedEnd = 0;

    for (let i = 0; i < video.buffered.length; i++) {
      const start = video.buffered.start(i);
      const end = video.buffered.end(i);

      if (currentTime >= start - 0.5 && currentTime <= end + 0.5) {
        bufferedEnd = end;
        break;
      }
      if (currentTime < start) {
        bufferedEnd = end;
        break;
      }
      bufferedEnd = Math.max(bufferedEnd, end);
    }

    const percent = Math.min((bufferedEnd / video.duration) * 100, 100);
    progressBuffered.style.width = `${percent}%`;
  }

  setInterval(updateBuffered, 400);
  video.addEventListener('timeupdate', updateBuffered);
  video.addEventListener('progress', updateBuffered);
  video.addEventListener('loadedmetadata', updateBuffered);
  video.addEventListener('seeked', updateBuffered);
  video.addEventListener('durationchange', updateBuffered);

  video.addEventListener('timeupdate', () => {
    if (!video.duration) return;
    const percent = (video.currentTime / video.duration) * 100;
    progressPlayed.style.width = `${percent}%`;
    progressThumb.style.left = `${percent}%`;

    const fmt = (t) => `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
    timeDisplay.textContent = `${fmt(video.currentTime)} / ${fmt(video.duration)}`;
  });

  playPauseBtn.addEventListener('click', () => {
    if (video.paused) video.play(); else video.pause();
  });

  video.addEventListener('play', () => {
    playPauseBtn.innerHTML = '<i class="fas fa-pause"></i>';
    customControls.classList.remove('paused');
  });

  video.addEventListener('pause', () => {
    playPauseBtn.innerHTML = '<i class="fas fa-play"></i>';
    customControls.classList.add('paused');
  });

  muteBtn.addEventListener('click', () => {
    video.muted = !video.muted;
    muteBtn.innerHTML = video.muted ? '<i class="fas fa-volume-mute"></i>' : '<i class="fas fa-volume-up"></i>';
    volumeBar.value = video.muted ? 0 : video.volume;
  });

  volumeBar.addEventListener('input', (e) => {
    video.volume = e.target.value;
    video.muted = video.volume == 0;
    muteBtn.innerHTML = video.muted ? '<i class="fas fa-volume-mute"></i>' : '<i class="fas fa-volume-up"></i>';
  });

  let isDragging = false;
  const seek = (e) => {
    const rect = progressContainer.getBoundingClientRect();
    let pos = ((e.clientX || e.touches[0].clientX) - rect.left) / rect.width;
    pos = Math.max(0, Math.min(1, pos));
    progressPlayed.style.width = `${pos * 100}%`;
    progressThumb.style.left = `${pos * 100}%`;
    return pos;
  };

  progressContainer.addEventListener('mousedown', (e) => { isDragging = true; video.currentTime = seek(e) * video.duration; });
  window.addEventListener('mousemove', (e) => { if (isDragging) video.currentTime = seek(e) * video.duration; });
  window.addEventListener('mouseup', () => { isDragging = false; });

  progressContainer.addEventListener('touchstart', (e) => { isDragging = true; video.currentTime = seek(e) * video.duration; }, { passive: true });
  window.addEventListener('touchmove', (e) => { if (isDragging) video.currentTime = seek(e) * video.duration; }, { passive: true });
  window.addEventListener('touchend', () => { isDragging = false; });

  let hideTimeout;
  function resetHideTimer() {
    customControls.style.opacity = '1';
    playerWrapper.classList.remove('hide-ui');
    clearTimeout(hideTimeout);
    if (!video.paused) {
      const delay = document.fullscreenElement ? 3000 : 5000;
      hideTimeout = setTimeout(() => {
        customControls.style.opacity = '0';
        if (document.fullscreenElement) playerWrapper.classList.add('hide-ui');
      }, delay);
    }
  }

  playerWrapper.addEventListener('mousemove', resetHideTimer);
  playerWrapper.addEventListener('touchstart', resetHideTimer);
  playerWrapper.addEventListener('touchmove', resetHideTimer);
  playerWrapper.addEventListener('mouseleave', () => {
    if (!video.paused) {
      customControls.style.opacity = '0';
      if (document.fullscreenElement) playerWrapper.classList.add('hide-ui');
    }
  });
  video.addEventListener('pause', () => { clearTimeout(hideTimeout); customControls.style.opacity = '1'; playerWrapper.classList.remove('hide-ui'); });
  video.addEventListener('play', resetHideTimer);

  document.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'SELECT') {
      return;
    }

    switch (e.key) {
      case ' ':
      case 'Spacebar':
        e.preventDefault();
        if (video.paused) video.play(); else video.pause();
        break;
      case 'Enter':
        e.preventDefault();
        toggleFullscreen();
        break;
      case 'ArrowUp':
        e.preventDefault();
        video.volume = Math.min(1, video.volume + 0.1);
        volumeBar.value = video.volume;
        if (video.muted) video.muted = false;
        muteBtn.innerHTML = '<i class="fas fa-volume-up"></i>';
        break;
      case 'ArrowDown':
        e.preventDefault();
        video.volume = Math.max(0, video.volume - 0.1);
        volumeBar.value = video.volume;
        if (video.volume === 0) {
          muteBtn.innerHTML = '<i class="fas fa-volume-mute"></i>';
        }
        break;
      case 'ArrowRight':
        e.preventDefault();
        video.currentTime = Math.min(video.duration, video.currentTime + 10);
        break;
      case 'ArrowLeft':
        e.preventDefault();
        video.currentTime = Math.max(0, video.currentTime - 10);
        break;
    }
  });

  let lastTap = 0;
  let tapTimeout;

  video.addEventListener('touchend', (e) => {
    if (e.target.closest('.custom-controls')) return;
    e.preventDefault();

    const now = Date.now();
    const timesince = now - lastTap;
    const touch = e.changedTouches[0];
    const rect = video.getBoundingClientRect();
    const x = touch.clientX - rect.left;
    const width = rect.width;

    const zoneLeft = x < width * 0.3;
    const zoneRight = x > width * 0.7;
    const zoneCenter = !zoneLeft && !zoneRight;

    if (timesince < 300 && timesince > 0) {
      clearTimeout(tapTimeout);
      if (zoneLeft) {
        video.currentTime = Math.max(0, video.currentTime - 10);
        showToast('⏪ -10s', 'info');
      } else if (zoneRight) {
        video.currentTime = Math.min(video.duration, video.currentTime + 10);
        showToast('⏩ +10s', 'info');
      } else {
        toggleFullscreen();
      }
    } else {
      if (zoneCenter) {
        tapTimeout = setTimeout(() => {
          if (video.paused) video.play(); else video.pause();
        }, 300);
      }
    }
    lastTap = now;
  }, { passive: false });
}