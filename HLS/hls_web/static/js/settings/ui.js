/* ============================================================
   UTILIDADES DE UI
   ============================================================ */
const $  = s => document.querySelector(s);
const $$ = s => document.querySelectorAll(s);
const deepEqual = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function setStatus(id, text, mode){
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.remove('saving','error');
  if (mode) el.classList.add(mode);
  const t = document.getElementById(id.replace('status','status-text'));
  if (t) t.textContent = text;
}

function showToast(text, type='ok'){
  const t = $('#toast');
  const ic = $('#toast-ic');
  if (!t || !ic) return;
  t.classList.remove('ok','err');
  t.classList.add(type);
  ic.innerHTML = type === 'ok'
    ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>'
    : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
  $('#toast-text').textContent = text;
  t.classList.add('show');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => t.classList.remove('show'), 3200);
}

function renderSwitch(el, value){
  if (!el) return;
  el.classList.toggle('on', !!value);
}