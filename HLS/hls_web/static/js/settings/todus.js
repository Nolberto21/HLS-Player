/* ============================================================
   PANEL TODUS
   ============================================================ */
function todusHayCambios(){
  return !!todusState.guardar_en_todus !== !!todusState.original.guardar_en_todus
      || !!todusState.auto_reparar_todus !== !!todusState.original.auto_reparar_todus;
}

function todusActualizarBoton(){
  const btn = $('#btn-save-todus');
  if (btn) btn.disabled = !todusHayCambios() || todusState.saving;
}

function renderTodusStatus(){
  const el = $('#todus-status');
  const txt = $('#todus-status-text');
  if (!el || !txt) return;
  const on = !!todusState.guardar_en_todus;
  el.classList.toggle('off', !on);
  txt.textContent = on
    ? 'ToDus activado · nuevos videos se subirán a stickers.todus.cu'
    : 'ToDus desactivado · solo se guarda localmente';
}

async function cargarTodus(){
  setStatus('status-todus', 'Cargando…', 'saving');
  try {
    const data = await fetch('/api/settings/stream').then(r => r.json());
    todusState.guardar_en_todus = !!data.guardar_en_todus;
    todusState.auto_reparar_todus = !!data.auto_reparar_todus;
    todusState.original = {
      guardar_en_todus: todusState.guardar_en_todus,
      auto_reparar_todus: todusState.auto_reparar_todus
    };
    renderSwitch($('#sw-todus'), todusState.guardar_en_todus);
    renderSwitch($('#sw-auto-reparar-todus'), todusState.auto_reparar_todus);
    renderTodusStatus();
    todusActualizarBoton();
    setStatus('status-todus', 'Listo');
  } catch (e) {
    console.error(e);
    setStatus('status-todus', 'Error cargando', 'error');
    showToast('No se pudo cargar la config de ToDus', 'err');
  }
}

async function guardarTodus(){
  if (todusState.saving) return;
  todusState.saving = true;
  todusActualizarBoton();
  setStatus('status-todus', 'Guardando…', 'saving');
  try {
    const res = await fetch('/api/settings/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        guardar_en_todus: !!todusState.guardar_en_todus,
        auto_reparar_todus: !!todusState.auto_reparar_todus
      })
    }).then(async r => {
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.detail || 'Error');
      return j;
    });

    todusState.guardar_en_todus = !!res.guardar_en_todus;
    todusState.auto_reparar_todus = !!res.auto_reparar_todus;
    todusState.original = {
      guardar_en_todus: todusState.guardar_en_todus,
      auto_reparar_todus: todusState.auto_reparar_todus
    };
    renderSwitch($('#sw-todus'), todusState.guardar_en_todus);
    renderSwitch($('#sw-auto-reparar-todus'), todusState.auto_reparar_todus);
    renderTodusStatus();
    setStatus('status-todus', 'Guardado ✓');
    showToast(
      res.auto_reparar_todus
        ? 'Ajustes guardados · verificación automática activa'
        : 'Ajustes de ToDus guardados',
      'ok'
    );
  } catch (e) {
    console.error(e);
    setStatus('status-todus', 'Error al guardar', 'error');
    showToast(e.message || 'Error al guardar', 'err');
  } finally {
    todusState.saving = false;
    todusActualizarBoton();
    setTimeout(() => setStatus('status-todus', 'Listo'), 2500);
  }
}

$('#sw-todus').addEventListener('click', () => {
  todusState.guardar_en_todus = !todusState.guardar_en_todus;
  renderSwitch($('#sw-todus'), todusState.guardar_en_todus);
  renderTodusStatus();
  todusActualizarBoton();
});

$('#sw-auto-reparar-todus').addEventListener('click', () => {
  todusState.auto_reparar_todus = !todusState.auto_reparar_todus;
  renderSwitch($('#sw-auto-reparar-todus'), todusState.auto_reparar_todus);
  todusActualizarBoton();
});

$('#btn-save-todus').addEventListener('click', guardarTodus);
$('#btn-reload-todus').addEventListener('click', () => {
  if (todusHayCambios() && !confirm('Hay cambios sin guardar. ¿Descartar?')) return;
  cargarTodus();
});