import { siteOrigin } from './permissions.js';

const el = id => document.getElementById(id);
let refreshTimer;
let generalError = '';
let sitesError = '';

function showError() {
  el('error').textContent = generalError || sitesError;
}

function addRow(list, heading, name, actions) {
  if (!list.childElementCount) {
    const title = document.createElement('strong');
    title.textContent = heading;
    list.append(title);
  }
  const row = document.createElement('div');
  row.className = 'row';
  const label = document.createElement('span');
  label.textContent = name;
  row.append(label);
  for (const [text, handler] of actions) {
    const button = document.createElement('button');
    button.textContent = text;
    button.setAttribute('aria-label', text + ' · ' + name);
    button.onclick = handler;
    row.append(button);
  }
  list.append(row);
}

el('access').onsubmit = async event => {
  event.preventDefault();
  const input = el('domain');
  const value = input.value;
  const origin = siteOrigin(value.trim());
  if (!origin) {
    generalError = 'Enter a domain without a path or port.';
    showError();
    input.focus();
    return;
  }
  if (await update('block', { origin }) && input.value === value) input.value = '';
};

function renderAccess({ blocked }) {
  el('block').disabled = false;
  const list = el('domains');
  list.replaceChildren();
  for (const origin of blocked) {
    const host = new URL(origin).hostname;
    const row = document.createElement('div');
    row.className = 'row';
    const label = document.createElement('span');
    label.textContent = host;
    const status = document.createElement('small');
    status.textContent = 'Blocked';
    const remove = document.createElement('button');
    remove.textContent = '×';
    remove.title = 'Unblock ' + host;
    remove.setAttribute('aria-label', remove.title);
    remove.onclick = () => update('unblock', { origin });
    row.append(label, status, remove);
    list.append(row);
  }
}

function renderAgent(session) {
  const section = el('agent').content.firstElementChild.cloneNode(true);
  section.querySelector('h2').textContent = session.label;
  section.querySelector('code').textContent = session.id.slice(0, 8);
  section.querySelector('.dot').style.backgroundColor = session.color;
  for (const tabId of session.tabs) {
    addRow(section.querySelector('.tabs'), 'Agent tabs', '#' + tabId, [
      ['Take back tab', () => update('release', { tabId })]
    ]);
  }
  return section;
}

async function update(action, fields = {}) {
  clearTimeout(refreshTimer);
  let data;
  try {
    data = await chrome.runtime.sendMessage({ action, ...fields });
  } catch {
    generalError = 'Reload Hawk in chrome://extensions.';
    showError();
    return;
  }
  if (!data || !Array.isArray(data.sessions) || !Array.isArray(data.blocked)) {
    generalError = 'Reload Hawk in chrome://extensions.';
    showError();
    return;
  }
  generalError = data.error || '';
  showError();
  el('status').textContent = data.status;
  el('status').dataset.running = data.running;
  if (data.status === 'Connecting' || data.retrying) refreshTimer = setTimeout(() => update('refresh'), 1000);
  el('start').hidden = data.running;
  el('stop').hidden = !data.running && !data.retrying;
  renderAccess(data);
  el('clients').replaceChildren(...data.sessions.map(renderAgent));
  return !data.error;
}
for (const id of ['start', 'stop']) el(id).onclick = () => update(id);
el('refresh').onclick = () => { update('refresh'); showSites(); };
el('more').onclick = () => {
  const details = el('details');
  details.hidden = !details.hidden;
  el('more').setAttribute('aria-expanded', String(!details.hidden));
  if (!details.hidden) el('refresh').click();
};
await update('refresh');

async function showSites(reset) {
  let data;
  try {
    data = await chrome.runtime.sendMessage({ action: 'sites', reset });
  } catch {
    sitesError = 'Could not load saved decisions.';
    showError();
    return;
  }
  if (!data || data.error || !Array.isArray(data.sites)) {
    sitesError = data?.error || 'Could not load saved decisions.';
    showError();
    return;
  }
  sitesError = '';
  showError();
  const list = el('decisions');
  list.replaceChildren();
  for (const origin of data.sites) {
    if (typeof origin !== 'string' || !origin.startsWith('https://')) continue;
    let url;
    try { url = new URL(origin); } catch { continue; }
    if (url.origin !== origin || url.port) continue;
    addRow(list, 'Saved read decisions', url.hostname, [['Reset', () => showSites(origin)]]);
  }
  list.hidden = !list.childElementCount;
}
