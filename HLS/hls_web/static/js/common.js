/* ============================================================
   COMÚN: CONFIG, TOASTS, STORAGE Y HELPERS
   ============================================================ */
const SERVER_URL = window.location.origin;

function showToast(message, type = 'info') {
  const c = document.getElementById('toastContainer');
  if (!c) return;
  const t = document.createElement('div');
  t.className = 'toast ' + type;
  const icons = {
    success: 'fa-check',
    error: 'fa-exclamation',
    info: 'fa-info',
    warning: 'fa-exclamation-triangle',
  };
  t.innerHTML = `
    <span class="ic"><i class="fas ${icons[type] || icons.info}"></i></span>
    <span>${message}</span>`;
  c.appendChild(t);
  setTimeout(() => {
    t.style.opacity = '0';
    t.style.transition = 'opacity .3s';
    setTimeout(() => t.remove(), 300);
  }, 4500);
}

function escapeHtml(s) {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function formatHlsBytes(bytes) {
  const n = Number(bytes) || 0;
  return n >= 1024 * 1024
    ? `${(n / (1024 * 1024)).toFixed(1)} MB`
    : `${(n / 1024).toFixed(0)} KB`;
}

async function loadStorage() {
  try {
    const s = await fetch(`${SERVER_URL}/storage`).then(r => r.json());
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
    set('storageTotal', s.total ?? 15);
    set('storageUsed', (s.used ?? 0).toFixed(1));
    set('storageFree', (s.free ?? 15).toFixed(1));
    set('storagePercent', (s.percent ?? 0) + '% usado');
    const pct = Math.min(100, s.percent ?? 0);
    const bar = document.getElementById('storageBar');
    if (bar) {
      bar.style.width = pct + '%';
      if (pct > 90) bar.style.background = 'linear-gradient(90deg,#f5576c,#ff6b6b)';
      else if (pct > 70) bar.style.background = 'linear-gradient(90deg,#ffc107,#f5576c)';
      else bar.style.background = 'linear-gradient(90deg,#43e97b,#4facfe)';
    }
  } catch (e) {
    console.error('Storage:', e);
  }
}

/* Marcar pestaña activa en la navegación */
(function marcarNavActivo() {
  const path = window.location.pathname;
  document.querySelectorAll('.top-nav a.nav-btn').forEach(a => {
    const href = a.getAttribute('href');
    if (path === href) a.classList.add('active');
    else a.classList.remove('active');
  });
})();