/* ============================================================
   PANEL STREAM
   ============================================================ */
function streamHayCambios(){
  const a = [...streamState.calidades].sort();
  const b = [...streamState.original.calidades].sort();
  return streamState.perfil !== streamState.original.perfil || !deepEqual(a, b);
}

function streamActualizarBoton(){
  const btn = $('#btn-save-stream');
  if (btn) btn.disabled = !streamHayCambios() || streamState.saving;
}

function renderPerfiles(){
  const grid = $('#profiles-grid');
  if (!grid) return;
  grid.innerHTML = '';
  streamState.perfilesDisponibles.forEach(p => {
    const d = document.createElement('div');
    d.className = 'option';
    if (streamState.perfil === p.id) d.classList.add('selected');
    d.innerHTML = `
      <div class="top">
        <span class="name">${p.nombre}</span>
        <span class="check">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5"
               stroke-linecap="round" stroke-linejoin="round">
            <polyline points="20 6 9 17 4 12"/>
          </svg>
        </span>
      </div>
      <div class="info">${p.descripcion || ''}</div>
      <div class="meta">
        <span class="tag">CRF ${p.crf}</span>
        <span class="tag">${p.preset}</span>
        <span class="tag">🔊 ${p.audio_bitrate}</span>
      </div>`;
    d.addEventListener('click', () => {
      streamState.perfil = p.id;
      renderPerfiles();
      streamActualizarBoton();
    });
    grid.appendChild(d);
  });
}

function renderCalidades(){
  const grid = $('#qualities-grid');
  if (!grid) return;
  grid.innerHTML = '';
  streamState.calidadesDisponibles.forEach(q => {
    const d = document.createElement('div');
    d.className = 'option';
    if (streamState.calidades.includes(q)) d.classList.add('selected');
    d.innerHTML = `
      <div class="top">
        <span class="name">${q}</span>
        <span class="check">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5"
               stroke-linecap="round" stroke-linejoin="round">
            <polyline points="20 6 9 17 4 12"/>
          </svg>
        </span>
      </div>
      <div class="info">Resolución vertical ${parseInt(q)}p</div>`;
    d.addEventListener('click', () => {
      if (streamState.calidades.includes(q)) {
        streamState.calidades = streamState.calidades.filter(x => x !== q);
      } else {
        streamState.calidades.push(q);
      }
      renderCalidades();
      streamActualizarBoton();
    });
    grid.appendChild(d);
  });
}

async function cargarStream(){
  setStatus('status-stream', 'Cargando…', 'saving');
  try {
    const data = await fetch('/api/settings/stream').then(r => r.json());
    streamState.perfil = data.compression_profile;
    streamState.calidades = [...data.calidades];
    streamState.perfilesDisponibles = data.perfiles_disponibles;
    streamState.calidadesDisponibles = data.calidades_disponibles;
    streamState.original = {
      perfil: data.compression_profile,
      calidades: [...data.calidades]
    };
    renderPerfiles();
    renderCalidades();
    streamActualizarBoton();
    setStatus('status-stream', 'Listo');
  } catch (e) {
    console.error(e);
    setStatus('status-stream', 'Error cargando', 'error');
    showToast('No se pudo cargar la config de stream', 'err');
  }
}

async function guardarStream(){
  if (streamState.saving) return;
  if (!streamState.calidades.length) {
    showToast('Selecciona al menos una calidad', 'err');
    return;
  }
  streamState.saving = true;
  streamActualizarBoton();
  setStatus('status-stream', 'Guardando…', 'saving');
  try {
    const res = await fetch('/api/settings/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        compression_profile: streamState.perfil,
        calidades: streamState.calidades
      })
    }).then(async r => {
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.detail || 'Error');
      return j;
    });

    streamState.original = {
      perfil: res.compression_profile,
      calidades: [...res.calidades]
    };
    streamState.perfil = res.compression_profile;
    streamState.calidades = [...res.calidades];
    renderPerfiles();
    renderCalidades();
    setStatus('status-stream', 'Guardado ✓');
    showToast('Configuración de stream aplicada', 'ok');
  } catch (e) {
    console.error(e);
    setStatus('status-stream', 'Error al guardar', 'error');
    showToast(e.message || 'Error al guardar', 'err');
  } finally {
    streamState.saving = false;
    streamActualizarBoton();
    setTimeout(() => setStatus('status-stream', 'Listo'), 2500);
  }
}

$('#btn-save-stream').addEventListener('click', guardarStream);
$('#btn-reload-stream').addEventListener('click', () => {
  if (streamHayCambios() && !confirm('Hay cambios sin guardar. ¿Descartar?')) return;
  cargarStream();
});