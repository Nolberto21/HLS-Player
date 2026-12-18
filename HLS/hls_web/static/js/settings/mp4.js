/* ============================================================
   PANEL TELEGRAM MP4
   ============================================================ */
function mp4HayCambios(){
  return !!mp4State.subir !== !!mp4State.original.subir
      || (mp4State.canal || '') !== (mp4State.original.canal || '');
}

function mp4ActualizarBoton(){
  const btn = $('#btn-save-mp4');
  if (btn) btn.disabled = !mp4HayCambios() || mp4State.saving;
}

function renderMp4Status(){
  const el = $('#mp4-status');
  const txt = $('#mp4-status-text');
  if (!el || !txt) return;
  const on = !!mp4State.subir && !!mp4State.canal;
  el.classList.toggle('off', !on);
  if (!mp4State.subir) {
    txt.textContent = 'Subida a Telegram desactivada';
  } else if (!mp4State.canal) {
    txt.textContent = 'Subida activada · falta configurar el canal';
  } else {
    txt.textContent = `Subida activada · canal: ${mp4State.canal}`;
  }
}

async function cargarMp4Telegram(){
  setStatus('status-mp4', 'Cargando…', 'saving');
  try {
    const data = await fetch('/api/settings/stream').then(r => r.json());
    mp4State.subir = !!data.subir_mp4_telegram;
    mp4State.canal = data.canal_mp4 || '';
    mp4State.original = { subir: mp4State.subir, canal: mp4State.canal };
    renderSwitch($('#sw-mp4-telegram'), mp4State.subir);
    $('#inp-canal-mp4').value = mp4State.canal;
    renderMp4Status();
    mp4ActualizarBoton();
    setStatus('status-mp4', 'Listo');
  } catch (e) {
    console.error(e);
    setStatus('status-mp4', 'Error cargando', 'error');
    showToast('No se pudo cargar la config de MP4 Telegram', 'err');
  }
}

async function guardarMp4Telegram(){
  if (mp4State.saving) return;
  mp4State.saving = true;
  mp4ActualizarBoton();
  setStatus('status-mp4', 'Guardando…', 'saving');
  try {
    const res = await fetch('/api/settings/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        subir_mp4_telegram: !!mp4State.subir,
        canal_mp4: mp4State.canal || ''
      })
    }).then(async r => {
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.detail || 'Error');
      return j;
    });

    mp4State.subir = !!res.subir_mp4_telegram;
    mp4State.canal = res.canal_mp4 || '';
    mp4State.original = { subir: mp4State.subir, canal: mp4State.canal };
    renderSwitch($('#sw-mp4-telegram'), mp4State.subir);
    $('#inp-canal-mp4').value = mp4State.canal;
    renderMp4Status();
    setStatus('status-mp4', 'Guardado ✓');
    showToast('Configuración de MP4 Telegram guardada', 'ok');
  } catch (e) {
    console.error(e);
    setStatus('status-mp4', 'Error al guardar', 'error');
    showToast(e.message || 'Error al guardar', 'err');
  } finally {
    mp4State.saving = false;
    mp4ActualizarBoton();
    setTimeout(() => setStatus('status-mp4', 'Listo'), 2500);
  }
}

$('#sw-mp4-telegram').addEventListener('click', () => {
  mp4State.subir = !mp4State.subir;
  renderSwitch($('#sw-mp4-telegram'), mp4State.subir);
  renderMp4Status();
  mp4ActualizarBoton();
});

$('#inp-canal-mp4').addEventListener('input', (e) => {
  mp4State.canal = e.target.value.trim();
  renderMp4Status();
  mp4ActualizarBoton();
});

$('#btn-save-mp4').addEventListener('click', guardarMp4Telegram);
$('#btn-reload-mp4').addEventListener('click', () => {
  if (mp4HayCambios() && !confirm('Hay cambios sin guardar. ¿Descartar?')) return;
  cargarMp4Telegram();
});