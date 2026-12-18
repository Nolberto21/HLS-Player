/* ============================================================
   TABS, NAV Y ARRANQUE DE SETTINGS
   ============================================================ */
$$('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    $$('.tab').forEach(t => t.classList.remove('active'));
    $$('.panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById('panel-' + tab.dataset.tab).classList.add('active');
    if (tab.dataset.tab === 'todus') cargarTodus();
    if (tab.dataset.tab === 'telegram') cargarMp4Telegram();
    if (tab.dataset.tab === 'info') cargarInfo();
  });
});

/* Marcar pestaña activa según path */
(function marcarNavActivo(){
  const path = window.location.pathname;
  document.querySelectorAll('.top-nav a.nav-btn').forEach(a => {
    const href = a.getAttribute('href');
    if (path === href) a.classList.add('active');
    else a.classList.remove('active');
  });
})();

/* Arranque */
document.addEventListener('DOMContentLoaded', () => {
  cargarStream();
  cargarTodus();
  cargarMp4Telegram();
  cargarInfo();
  console.log('⚙️ Settings cargado');
});