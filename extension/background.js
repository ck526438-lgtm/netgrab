// NetGrab — service worker : lance le téléchargement côté serveur, suit la progression
// (même si la popup est fermée) puis remet le fichier au navigateur.
const DEFAULT_SERVER = 'https://netgrab-web.onrender.com';
const ACTIVE = new Set(['queued', 'running', 'finishing']);

let job = null;
let timer = null;

async function getServer() {
  const { server } = await chrome.storage.sync.get({ server: DEFAULT_SERVER });
  return String(server || DEFAULT_SERVER).replace(/\/+$/, '');
}

async function api(path, opts = {}) {
  const res = await fetch((await getServer()) + path, { credentials: 'include', cache: 'no-store', ...opts });
  let data = {};
  try { data = await res.json(); } catch (e) { /* réponse sans JSON */ }
  if (!res.ok) throw new Error(data.error || 'Erreur du serveur (' + res.status + ').');
  return data;
}

async function persist() {
  try { await chrome.storage.session.set({ job }); } catch (e) { /* stockage de session indisponible */ }
}

function updateBadge() {
  if (!job || !ACTIVE.has(job.status)) { chrome.action.setBadgeText({ text: '' }); return; }
  const pct = Math.round(job.progress || 0);
  chrome.action.setBadgeBackgroundColor({ color: '#0a7a25' });
  chrome.action.setBadgeText({ text: pct > 0 ? pct + '%' : '…' });
}

function schedule(ms) {
  clearTimeout(timer);
  timer = setTimeout(poll, ms);
}

async function startJob(url, quality) {
  if (job && ACTIVE.has(job.status)) throw new Error('Un téléchargement est déjà en cours.');
  job = await api('/api/jobs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, quality }),
  });
  await persist();
  updateBadge();
  schedule(600);
  return job;
}

async function poll() {
  if (!job) return;
  try {
    job = await api('/api/jobs/' + job.id);
  } catch (e) {
    job.error = e.message;
    schedule(4000);
    return;
  }
  await persist();
  updateBadge();
  if (job.status === 'done') { await saveFile(); return; }
  if (job.status === 'error' || job.status === 'cancelled') return;
  schedule(1200);
}

async function saveFile() {
  if (job.saved) return;
  const name = (job.filename || 'netgrab').replace(/[\\/:*?"<>|]+/g, '_');
  try {
    await chrome.downloads.download({
      url: (await getServer()) + '/api/jobs/' + job.id + '/file',
      filename: name,
      saveAs: false,
    });
    job = { ...job, saved: true };
  } catch (e) {
    job = { ...job, status: 'error', error: 'Téléchargement refusé par le navigateur : ' + e.message };
  }
  await persist();
  updateBadge();
}

async function cancelJob() {
  if (!job) return null;
  try { job = await api('/api/jobs/' + job.id, { method: 'DELETE' }); } catch (e) { /* déjà terminé */ }
  updateBadge();
  return job;
}

async function resume() {
  try {
    const { job: saved } = await chrome.storage.session.get('job');
    if (!saved) return;
    job = saved;
    if (job.status === 'done' && !job.saved) { await saveFile(); return; }
    if (ACTIVE.has(job.status)) { updateBadge(); schedule(800); }
  } catch (e) { /* première exécution */ }
}

chrome.runtime.onMessage.addListener((msg, _sender, respond) => {
  (async () => {
    try {
      if (msg.type === 'START') respond({ ok: true, job: await startJob(msg.url, msg.quality) });
      else if (msg.type === 'STATE') respond({ ok: true, job });
      else if (msg.type === 'CANCEL') respond({ ok: true, job: await cancelJob() });
      else respond({ ok: false, error: 'Message inconnu.' });
    } catch (e) {
      respond({ ok: false, error: e.message });
    }
  })();
  return true;
});

resume();
chrome.runtime.onStartup.addListener(resume);
