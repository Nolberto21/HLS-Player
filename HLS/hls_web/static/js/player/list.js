/* ============================================================
   LISTA DE VIDEOS, FILTROS Y RENDERIZADO
   ============================================================ */
async function loadList(showLoading = false) {
  const listEl = document.getElementById('videoList');
  if (showLoading && allVideos.length === 0) {
    listEl.innerHTML = `
      <div class="skeleton"><div class="bar"></div><div class="bar small"></div></div>
      <div class="skeleton"><div class="bar"></div><div class="bar small"></div></div>
      <div class="skeleton"><div class="bar"></div><div class="bar small"></div></div>`;
  }

  try {
    const data = await fetch(`${SERVER_URL}/list?limit=500`).then(r => r.json());
    if (!data || !Array.isArray(data.media)) {
      throw new Error('Respuesta inválida del servidor');
    }
    allVideos = data.media;
    document.getElementById('totalCount').textContent = allVideos.length;
    updateCounts();
    applyFilters();
  } catch (e) {
    console.error('List:', e);
    listEl.innerHTML = `
      <div class="empty">
        <i class="fas fa-exclamation-triangle" style="color:var(--err)"></i>
        <p>Error cargando la lista: <strong>${e.message}</strong></p>
        <p style="font-size:.8rem">Verifica que el servidor FastAPI (hls_server.py) esté encendido y revisa la consola del navegador (F12).</p>
        <button class="btn btn-ghost btn-sm" onclick="loadList(true)">
          <i class="fas fa-sync"></i> Reintentar
        </button>
      </div>`;
    if (showLoading) showToast('No se pudo cargar la lista', 'error');
  }
}

async function refreshListSoft() {
  const button = document.getElementById('refreshListBtn');
  const icon = button?.querySelector('i');
  if (button?.disabled) return;
  if (button) button.disabled = true;
  if (icon) icon.classList.add('fa-spin');
  try {
    const response = await fetch(`${SERVER_URL}/list?limit=500`, { cache: 'no-store' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (!data || !Array.isArray(data.media)) return;
    allVideos = data.media;
    document.getElementById('totalCount').textContent = allVideos.length;
    updateCounts();
    applyFilters();
  } catch (e) {
    console.error('refreshListSoft:', e);
    showToast('No se pudo actualizar la lista', 'error');
  } finally {
    if (button) button.disabled = false;
    if (icon) icon.classList.remove('fa-spin');
  }
}

function listsIguales(a, b) {
  if (a.length !== b.length) return false;
  const key = v => `${v._ui_id}|${v.status}|${v.en_todus}|${v.hls_local_borrado}|${v.mp4_ready}|${v.display_name}|${v.description}|${(v.qualities || []).join(',')}|${JSON.stringify(v.quality_sizes || {})}|${JSON.stringify(v.mp4_available || {})}`;
  const sa = a.map(key).sort().join('|');
  const sb = b.map(key).sort().join('|');
  return sa === sb;
}

function updateCounts() {
  const counts = { all: 0, completed: 0, processing: 0, error: 0 };
  allVideos.forEach(v => {
    counts.all++;
    if (v.status === 'completed') counts.completed++;
    else if (v.status === 'processing') counts.processing++;
    else if (v.status === 'error') counts.error++;
  });
  document.getElementById('count-all').textContent = counts.all;
  document.getElementById('count-completed').textContent = counts.completed;
  document.getElementById('count-processing').textContent = counts.processing;
  document.getElementById('videoCount').textContent = counts.all;
}

function applyFilters() {
  const q = (filters.search || '').toLowerCase().trim();
  let processList = [];

  allVideos.forEach(v => {
    if (v.en_todus) {
      processList.push({ ...v, _ui_source: 'todus', _ui_id: `todus_${v.media_id}` });
    }
    if (!v.hls_local_borrado) {
      const name = v.en_todus ? `${v.display_name || v.filename} (Copia Local)` : (v.display_name || v.filename);
      processList.push({ ...v, _ui_source: 'local', _ui_id: `local_${v.media_id}`, display_name: name });
    }
  });

  const nextFiltered = processList.filter(v => {
    if (filters.status !== 'all' && v.status !== filters.status) return false;
    if (filters.source === 'todus' && v._ui_source !== 'todus') return false;
    if (filters.source === 'local' && v._ui_source !== 'local') return false;

    if (q) {
      const haystack = [v.display_name || '', v.filename || '', v.description || '', v.media_id || '', (v.qualities || []).join(' ')].join(' ').toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    return true;
  });

  if (listsIguales(filteredVideos, nextFiltered) && filteredVideos.length > 0) {
    document.getElementById('showingCount').textContent = nextFiltered.length;
    return;
  }

  filteredVideos = nextFiltered;
  document.getElementById('showingCount').textContent = filteredVideos.length;
  renderList();
}

function renderList() {
  const listEl = document.getElementById('videoList');

  if (allVideos.length === 0) {
    listEl.innerHTML = `
      <div class="empty">
        <i class="fas fa-folder-open"></i>
        <p>No hay videos todavía.</p>
        <p style="font-size:.82rem">Envía un video por Telegram o usa <a href="/settings" style="color:#4facfe">Settings</a> para configurar ToDus.</p>
      </div>`;
    return;
  }

  if (filteredVideos.length === 0) {
    listEl.innerHTML = `
      <div class="empty">
        <i class="fas fa-search"></i>
        <p>No hay videos que coincidan con los filtros.</p>
      </div>`;
    return;
  }

  listEl.innerHTML = '';
  filteredVideos.forEach(v => listEl.appendChild(renderVideoItem(v)));
}

function renderVideoItem(v) {
  const div = document.createElement('div');
  div.className = 'video-item';

  const isLocal = v._ui_source === 'local';
  const uiId = v._ui_id;

  let statusClass = 'idle';
  let statusIcon = '<i class="fas fa-circle"></i>';
  let statusText = v.status;
  if (v.status === 'completed') {
    statusClass = 'playing';
    statusIcon = '<i class="fas fa-check-circle"></i>';
    statusText = 'Listo';
  } else if (v.status === 'error') {
    statusClass = 'error';
    statusIcon = '<i class="fas fa-exclamation-triangle"></i>';
    statusText = 'Error';
  } else if (v.status === 'processing') {
    statusClass = 'loading';
    statusIcon = '<i class="fas fa-spinner fa-spin"></i>';
    statusText = 'Procesando';
  }

  const qualities = (v.qualities || []);
  const qualitySizes = (v.quality_sizes || {});
  const qualityTags = qualities.map(q => {
    const size = qualitySizes[q];
    const sizeLabel = (size && size > 0)
      ? ` <span style="opacity:.75; font-size:.85em; margin-left:2px;">${size}MB</span>`
      : '';
    return `<span class="quality-tag">${q}${sizeLabel}</span>`;
  }).join('');

  let sourceTag;
  if (isLocal) {
    sourceTag = `<span class="local-tag"><i class="fas fa-hdd"></i> Local</span>`;
  } else {
    const host = v.todus_host || 'stickers';
    const hostClass = host === 'stream' ? 'todus-tag stream' : 'todus-tag';
    const hostIcon = host === 'stream' ? 'fa-server' : 'fa-cloud';
    sourceTag = `<span class="${hostClass}"><i class="fas ${hostIcon}"></i> ${host}</span>`;
  }

  const descPreview = v.description
    ? `<div class="desc"><i class="fas fa-align-left"></i>${escapeHtml(v.description.substring(0, 100))}${v.description.length > 100 ? '…' : ''}</div>`
    : '';

  let actions = '';
  if (v.status === 'completed') {
    const availableQualities = qualities;
    const options = availableQualities.map(q => `<option value="${q}">${q}</option>`).join('');

    const playBtn = isLocal
      ? `<button class="btn btn-ghost btn-sm" onclick="playVideo('${v.media_id}', 'local')" title="Reproducir desde Local"><i class="fas fa-play"></i> Local</button>`
      : `<button class="btn btn-primary btn-sm" onclick="playVideo('${v.media_id}', 'todus')" title="Reproducir desde ToDus"><i class="fas fa-play"></i> ToDus</button>`;

    let uploadBtn = '';
    if (isLocal && !v.en_todus) {
      const isUploading = (typeof uploadingSet !== 'undefined') && uploadingSet.has(v.media_id);
      const label = isUploading ? 'Subiendo…' : 'Subir';
      const icon = isUploading
        ? '<i class="fas fa-spinner fa-spin"></i>'
        : '<i class="fas fa-cloud-upload-alt"></i>';

      uploadBtn = `
        <button class="btn btn-ghost btn-sm" id="todusbtn_${v.media_id}"
                onclick="uploadToTodus('${v.media_id}')"
                title="Subir a ToDus" ${isUploading ? 'disabled' : ''}>
          ${icon} <span>${label}</span>
        </button>`;
    }

    const deleteBtn = `
      <button class="btn btn-danger btn-sm" onclick="deleteVideo('${v.media_id}', '${isLocal ? 'local' : 'todus'}')" title="Eliminar esta versión">
        <i class="fas fa-trash"></i>
      </button>`;

    actions = `
      ${playBtn}
      <select class="quality-select-download" id="quality_${uiId}" title="Calidad para descarga">
        <option value="">Calidad</option>
        ${options}
      </select>
      <button class="btn btn-ghost btn-sm" onclick="downloadVideo('${v.media_id}', '${uiId}')" title="Descargar MP4">
        <i class="fas fa-download"></i>
      </button>
      ${uploadBtn}
      ${deleteBtn}`;
  } else if (v.status === 'processing') {
    actions = `
      <button class="btn btn-ghost btn-sm" onclick="showIndepProgress('${v.media_id}')" title="Ver progreso">
        <i class="fas fa-chart-bar"></i> Progreso
      </button>
      <button class="btn btn-danger btn-sm" onclick="deleteVideo('${v.media_id}', 'all')" title="Eliminar todo">
        <i class="fas fa-trash"></i>
      </button>`;
  } else {
    actions = `
      <button class="btn btn-danger btn-sm" onclick="deleteVideo('${v.media_id}', 'all')" title="Eliminar todo">
        <i class="fas fa-trash"></i>
      </button>`;
  }

  div.innerHTML = `
    <div class="info">
      <div class="filename" title="${escapeHtml(v.display_name || v.filename || v.media_id)}">
        ${escapeHtml(v.display_name || v.filename || v.media_id)}
      </div>
      ${descPreview}
      <div class="details">
        ${v.compression ? `<span>Perfil: ${escapeHtml(v.compression)}</span>` : ''}
        ${v.file_size_mb ? `<span>📄 ${v.file_size_mb} MB</span>` : ''}
        ${sourceTag}
        ${qualityTags}
      </div>
    </div>
    <div class="actions">
      <span class="status-badge ${statusClass}">
        ${statusIcon} ${statusText}
      </span>
      ${actions}
    </div>`;
  return div;
}

function initFilters() {
  const searchInput = document.getElementById('searchInput');
  let debounce = null;
  searchInput.addEventListener('input', (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      filters.search = e.target.value;
      applyFilters();
    }, 180);
  });

  document.querySelectorAll('.chip[data-filter="status"]').forEach(chip => {
    chip.addEventListener('click', () => {
      filters.status = chip.dataset.value;
      document.querySelectorAll('.chip[data-filter="status"]').forEach(c => {
        c.classList.toggle('active', c.dataset.value === chip.dataset.value);
      });
      applyFilters();
    });
  });

  document.querySelectorAll('.chip[data-filter="source"]').forEach(chip => {
    chip.addEventListener('click', () => {
      filters.source = chip.dataset.value;
      document.querySelectorAll('.chip[data-filter="source"]').forEach(c => {
        c.classList.toggle('active', c.dataset.value === chip.dataset.value);
      });
      applyFilters();
    });
  });
}