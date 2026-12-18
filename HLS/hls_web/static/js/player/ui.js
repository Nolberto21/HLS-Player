/* ============================================================
   UI DEL PLAYER: ESTADO, BADGES Y ITEMS HLS
   ============================================================ */
function setStatus(state, text) {
  const el = document.getElementById('videoStatus');
  if (!el) return;
  el.className = 'status-badge ' + state;
  const icons = {
    idle: 'fa-circle',
    loading: 'fa-spinner fa-spin',
    playing: 'fa-play',
    error: 'fa-exclamation-triangle',
  };
  el.innerHTML = `<i class="fas ${icons[state] || icons.idle}"></i> ${text}`;
}

function renderHlsStatusItem(id, state, title, detail) {
  const el = document.getElementById(id);
  if (!el) return;
  el.className = `hls-status-item ${state}`;
  el.replaceChildren();
  const heading = document.createElement('b');
  heading.textContent = title;
  const text = document.createElement('span');
  text.textContent = detail;
  el.append(heading, text);
}

function setSourceBadge(source, host) {
  const el = document.getElementById('sourceBadge');
  const hostEl = document.getElementById('hostBadge');
  if (!el) return;

  if (source === 'todus') {
    el.style.display = 'inline-flex';
    el.innerHTML = '<i class="fas fa-cloud"></i> ToDus';
    el.className = 'status-badge todus';

    if (host && hostEl) {
      hostEl.style.display = 'inline-flex';
      if (host === 'stream') {
        hostEl.innerHTML = '<i class="fas fa-server"></i> stream';
        hostEl.className = 'status-badge stream-host';
      } else {
        hostEl.innerHTML = '<i class="fas fa-server"></i> stickers';
        hostEl.className = 'status-badge todus';
      }
    } else if (hostEl) {
      hostEl.style.display = 'none';
    }
  } else {
    el.style.display = 'none';
    if (hostEl) hostEl.style.display = 'none';
  }
}