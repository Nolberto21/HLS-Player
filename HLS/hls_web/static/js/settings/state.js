/* ============================================================
   ESTADO GLOBAL DE SETTINGS
   ============================================================ */
const streamState = {
  perfil: null,
  calidades: [],
  perfilesDisponibles: [],
  calidadesDisponibles: [],
  original: { perfil: null, calidades: [] },
  saving: false,
};

const todusState = {
  guardar_en_todus: false,
  auto_reparar_todus: false,
  original: { guardar_en_todus: false, auto_reparar_todus: false },
  saving: false,
};

const mp4State = {
  subir: false,
  canal: '',
  original: { subir: false, canal: '' },
  saving: false,
};