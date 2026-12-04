// NetGrab — popup : envoie le lien au serveur, suit la progression et laisse
// le service worker remettre le fichier au navigateur.
const $ = (id) => document.getElementById(id);
const DEFAULT_SERVER = 'https://netgrab-web.onrender.com';
const ACTIVE = ['queued', 'running', 'finishing'];
const PANELS = ['permPanel', 'loginPanel', 'mainPanel', 'settingsPanel'];

let server = DEFAULT_SERVER;
let quality = 'best';
let jobTimer = null;

const fmtTime = (s) => { if (s == null) return ''; s = Math.round(s); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const fmtSize = (b) => (!b ? '' : b >= 1e9 ? (b / 1e9).toFixed(2) + ' Go' : (b / 1e6).toFixed(1) + ' Mo');

function originOf(url) {
  try { return new URL(url).origin; } catch (e) { return null; }
}

function withScheme(value) {
  let v = (value || '').trim();
  if (!v) return '';
  if (!/^https?:\/\//i.test(v)) v = 'http://' + v;
  return v.replace(/\/+$/, '');
}

async function getServer() {
  const { server } = await chrome.storage.sync.get({ server: DEFAULT_SERVER });
  return withScheme(server) || DEFAULT_SERVER;
}

async function hasPermission(srv) {
  const origin = originOf(srv);
  return origin ? chrome.permissions.contains({ origins: [origin + '/*'] }) : false;
}

async function api(path, opts = {}) {
  const res = await fetch(server + path, { credentials: 'include', cache: 'no-store', ...opts });
  let data = {};
  try { data = await res.json(); } catch (e) { /* réponse sans JSON */ }
  if (!res.ok) throw new Error(data.error || 'Erreur du serveur (' + res.status + ').');
  return data;
}

function show(panelId) {
  for (const id of PANELS) $(id).classList.toggle('hidden', id !== panelId);
}

function setNote(text, isError) {
  const el = $('note');
  el.textContent = text;
  el.classList.toggle('err', !!isError);
}

function setJob(text, isError) {
  const el = $('jobStatus');
  el.textContent = text;
  el.classList.toggle('err', !!isError);
}

function setBusy(busy) {
  for (const id of ['url', 'pasteBtn', 'videoBtn', 'mp3Btn']) $(id).disabled = busy;
  document.querySelectorAll('.chips button').forEach((b) => b.disabled = busy);
}

async function ensureSession() {
  const config = await api('/api/config');
  if (config.auth_required && !config.authenticated) {
    throw new Error('Le navigateur n’a pas gardé la session. Ouvre le site NetGrab dans un onglet, connecte-toi, puis rouvre l’extension.');
  }
}

async function init() {
  server = await getServer();
  $('server').value = server;

  if (!(await hasPermission(server))) {
    show('permPanel');
    $('permOrigin').textContent = originOf(server) || server;
    return;
  }

  let config = null;
  try { config = await api('/api/config'); } catch (e) { /* serveur éteint : on montre quand même l'interface */ }

  if (config && config.auth_required && !config.authenticated) { show('loginPanel'); return; }

  show('mainPanel');
  $('note').textContent = config
    ? 'Fichiers effacés du serveur après ' + config.ttl_min + ' min.' + (config.max_duration_min ? ' Durée max : ' + config.max_duration_min + ' min.' : '')
    : 'Serveur injoignable — vérifie son adresse dans ⚙.';
  $('note').classList.toggle('err', !config);
  prefill();
  pollJob();
}

async function prefill() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.url && /^https?:/i.test(tab.url)) {
      $('url').value = tab.url;
      analyse();
    }
  } catch (e) { /* pas d'accès à l'onglet */ }
}

let analyseTimer = null;
async function analyse() {
  const url = ($('url').value.match(/https?:\/\/\S+/) || [])[0];
  $('preview').classList.add('hidden');
  if (!url) return;
  try {
    const d = await api('/api/info', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    if (($('url').value.match(/https?:\/\/\S+/) || [])[0] !== url) return;
    $('title').textContent = d.title || 'Vidéo';
    $('meta').textContent = [d.site, d.uploader, d.duration ? fmtTime(d.duration) : '', d.max_height ? '≤ ' + d.max_height + 'p' : '']
      .filter(Boolean).join(' · ');
    if (d.thumbnail) { $('thumb').src = d.thumbnail; $('thumb').classList.remove('hidden'); }
    else $('thumb').classList.add('hidden');
    $('preview').classList.remove('hidden');
  } catch (e) { /* aperçu facultatif : l'erreur réelle s'affichera au téléchargement */ }
}

function renderJob(job) {
  if (!job) { $('jobPanel').classList.add('hidden'); setBusy(false); return; }
  $('jobPanel').classList.remove('hidden');
  const active = ACTIVE.includes(job.status);
  setBusy(active);
  $('cancelBtn').classList.toggle('hidden', !active);
  const fill = $('fill');

  if (job.status === 'queued') {
    fill.style.width = '0';
    setJob('En file d’attente…');
  } else if (job.status === 'running') {
    const pct = Math.round(job.progress || 0);
    fill.style.width = pct + '%';
    const extra = [job.eta != null ? 'reste ' + fmtTime(job.eta) : '', job.speed ? fmtSize(job.speed) + '/s' : ''].filter(Boolean).join(' · ');
    setJob(pct + ' %' + (extra ? ' — ' + extra : ''));
  } else if (job.status === 'finishing') {
    fill.style.width = '99%';
    setJob(job.quality === 'mp3' ? 'Conversion en MP3…' : 'Finalisation (fusion vidéo + audio)…');
  } else if (job.status === 'done') {
    fill.style.width = '100%';
    setJob('Téléchargé : ' + job.filename + (job.size ? ' (' + fmtSize(job.size) + ')' : '') + ' — enregistré par le navigateur.');
  } else if (job.status === 'cancelled') {
    fill.style.width = '0';
    setJob('Téléchargement annulé.');
  } else if (job.status === 'error') {
    fill.style.width = '0';
    setJob('Échec : ' + (job.error || 'erreur inconnue'), true);
  }
}

function pollJob() {
  clearTimeout(jobTimer);
  chrome.runtime.sendMessage({ type: 'STATE' }, (res) => {
    if (chrome.runtime.lastError) return;
    if (!res || !res.ok) return;
    renderJob(res.job);
    if (res.job && ACTIVE.includes(res.job.status)) jobTimer = setTimeout(pollJob, 900);
  });
}

function start(q) {
  const url = ($('url').value.match(/https?:\/\/\S+/) || [])[0];
  if (!url) { setNote('Colle d’abord un lien valide.', true); return; }
  $('jobPanel').classList.remove('hidden');
  $('fill').style.width = '0';
  setJob('Envoi au serveur…');
  setBusy(true);
  chrome.runtime.sendMessage({ type: 'START', url, quality: q }, (res) => {
    if (chrome.runtime.lastError) return fail(chrome.runtime.lastError.message);
    if (!res || !res.ok) return fail(res ? res.error : 'Extension injoignable.');
    renderJob(res.job);
    pollJob();
  });
}

function fail(message) {
  setBusy(false);
  setJob('Échec : ' + message, true);
  $('cancelBtn').classList.add('hidden');
}

$('gear').addEventListener('click', () => {
  if (!$('settingsPanel').classList.contains('hidden')) { init(); return; }
  $('server').value = server;
  $('settingsMsg').textContent = '';
  show('settingsPanel');
  $('server').focus();
});

$('saveBtn').addEventListener('click', async () => {
  const srv = withScheme($('server').value);
  const origin = originOf(srv);
  if (!origin) { $('settingsMsg').textContent = 'Adresse invalide.'; return; }
  try {
    const granted = await chrome.permissions.request({ origins: [origin + '/*'] });
    if (!granted) throw new Error('Accès refusé au serveur.');
    await chrome.storage.sync.set({ server: srv });
    server = srv;
    const password = $('srvPass').value;
    if (password) {
      await api('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password }),
      });
      await ensureSession();
    }
    $('settingsMsg').textContent = 'Enregistré.';
    setTimeout(init, 400);
  } catch (e) {
    $('settingsMsg').textContent = e.message;
  }
});

$('permBtn').addEventListener('click', async () => {
  try {
    const granted = await chrome.permissions.request({ origins: [originOf(server) + '/*'] });
    if (!granted) throw new Error('Accès refusé.');
    init();
  } catch (e) { $('permMsg').textContent = e.message; }
});

$('loginBtn').addEventListener('click', async () => {
  $('loginMsg').textContent = '';
  try {
    await api('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password: $('pass').value }),
    });
    await ensureSession();
    init();
  } catch (e) { $('loginMsg').textContent = e.message; }
});

$('pasteBtn').addEventListener('click', async () => {
  try {
    const text = await navigator.clipboard.readText();
    const m = text.match(/https?:\/\/\S+/);
    $('url').value = m ? m[0] : text;
    analyse();
  } catch (e) { $('url').focus(); }
});

$('url').addEventListener('input', () => {
  clearTimeout(analyseTimer);
  analyseTimer = setTimeout(analyse, 700);
});

document.querySelectorAll('.chips button').forEach((b) => b.addEventListener('click', () => {
  quality = b.dataset.q;
  document.querySelectorAll('.chips button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
}));

$('videoBtn').addEventListener('click', () => start(quality));
$('mp3Btn').addEventListener('click', () => start('mp3'));
$('cancelBtn').addEventListener('click', () => {
  chrome.runtime.sendMessage({ type: 'CANCEL' }, (res) => {
    if (res && res.ok) renderJob(res.job);
  });
});

function openWeb(event) {
  event.preventDefault();
  const target = withScheme($('server').value) || server;
  chrome.tabs.create({ url: target });
}
$('webLink').addEventListener('click', openWeb);
$('webBtn').addEventListener('click', openWeb);

init();
