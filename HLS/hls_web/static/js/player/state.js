/* ============================================================
   ESTADO GLOBAL DEL PLAYER
   ============================================================ */
const uploadingSet = new Set();
let hls = null;
let currentMediaId = null;
let currentMediaHasTodus = false;
let activeQualityLevel = -1;
let qualityLevels = [];
let qualityUploadInProgress = false;
let progressInterval = null;
let currentProgressId = null;
let hlsStatusInterval = null;
let hlsStatusRequestId = 0;

let allVideos = [];
let filteredVideos = [];
const filters = { search: '', status: 'all', source: 'any' };