/* ============================================================
   PANEL INFO (ALMACENAMIENTO + DB)
   ============================================================ */
async function cargarInfo(){
  setStatus('status-info', 'Cargando…', 'saving');

  try {
    const s = await fetch('/storage').then(r => r.json());
    const pct = Math.min(100, s.percent || 0);
    const color = pct > 90 ? '#f5576c' : pct > 70 ? '#ffc107' : '#43e97b';
    $('#storage-info').innerHTML = `
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:10px">
        <span style="color:var(--text-dim)">Total</span>
        <span style="color:#fff;font-weight:700">${s.total} GB</span>
      </div>
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:10px">
        <span style="color:var(--text-dim)">Usado</span>
        <span style="color:${color};font-weight:700">${s.used} GB (${pct}%)</span>
      </div>
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:10px">
        <span style="color:var(--text-dim)">Disponible</span>
        <span style="color:#fff;font-weight:700">${s.free} GB</span>
      </div>
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px">
        <span style="color:var(--text-dim)">Videos</span>
        <span style="color:#4facfe;font-weight:700">${s.video_count}</span>
      </div>
      <div style="margin-top:12px;height:8px;border-radius:4px;background:rgba(255,255,255,.08);overflow:hidden">
        <div style="height:100%;width:${pct}%;background:${color};transition:width .4s"></div>
      </div>`;
  } catch (e) {
    $('#storage-info').innerHTML = '<div class="loading" style="color:var(--err)">Error cargando storage</div>';
  }

  try {
    const d = await fetch('/debug/db').then(r => r.json());
    const byStatus = d.count_by_status || {};
    const entries = Object.entries(byStatus).slice(0, 6);
    const rows = entries.map(([k, v]) =>
      `<span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;background:rgba(255,255,255,.05);border-radius:6px;font-size:.8rem">
        <strong>${k}</strong>: ${v}
      </span>`).join('');
    $('#db-info').innerHTML = `
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:10px">
        <span style="color:var(--text-dim)">Ruta</span>
        <span style="color:#fff;font-family:monospace;font-size:.78rem;word-break:break-all">${d.db_path || '-'}</span>
      </div>
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:10px">
        <span style="color:var(--text-dim)">Tamaño</span>
        <span style="color:#fff;font-weight:700">${d.db_size_mb || 0} MB</span>
      </div>
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:10px">
        <span style="color:var(--text-dim)">Videos totales</span>
        <span style="color:#4facfe;font-weight:700">${d.total_videos || 0}</span>
      </div>
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:10px">
        <span style="color:var(--text-dim)">Media dir</span>
        <span style="color:#fff">${d.media_dir_entries || 0} entradas</span>
      </div>
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px">
        <span style="color:var(--text-dim)">Cache MP4</span>
        <span style="color:#fff">${d.cache_mp4_entries || 0} archivos</span>
      </div>
      <div style="margin-top:12px;display:flex;gap:6px;flex-wrap:wrap">${rows || '<span style="color:var(--text-dim)">Sin datos</span>'}</div>`;
  } catch (e) {
    $('#db-info').innerHTML = '<div class="loading" style="color:var(--err)">Error cargando DB</div>';
  }

  setStatus('status-info', 'Listo');
}

$('#btn-reload-info').addEventListener('click', cargarInfo);