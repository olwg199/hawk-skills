import { siteOrigin } from './permissions.js';

const el = id => document.getElementById(id);
let refreshTimer;
let lastSessions;
let lastBlocked;
let revision = 0;
let generalError = '';
let sitesError = '';

function showError() {
  el('error').textContent = generalError || sitesError;
}

function addRow(list, name, action, handler) {
  const row = document.createElement('div');
  row.className = 'row';
  const label = document.createElement('span');
  label.textContent = name;
  row.append(label);
  const button = document.createElement('button');
  button.textContent = action;
  button.setAttribute('aria-label', action + ' · ' + name);
  button.onclick = handler;
  row.append(button);
  list.append(row);
  return row;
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

function renderTabs(list, tabs) {
  const rows = new Map(Array.from(list.children, row => [Number(row.dataset.tabId), row]));
  for (const tab of tabs) {
    const id = tab.id ?? tab;
    const host = tab.host ?? '#' + id;
    const existing = rows.get(id);
    if (existing) {
      rows.delete(id);
      const label = existing.querySelector('span');
      if (label.textContent !== host) {
        label.textContent = host;
        existing.querySelector('button').setAttribute('aria-label', 'Take back tab · ' + host);
      }
    } else {
      const row = addRow(list, host, 'Take back tab', () => update('release', { tabId: id }));
      row.dataset.tabId = id;
      row.title = 'Tab #' + id;
    }
  }
  for (const row of rows.values()) row.remove();
}

function renderAgents(sessions) {
  const list = el('clients');
  const sections = new Map(Array.from(list.children, section => [section.dataset.sessionId, section]));
  for (const session of sessions) {
    let section = sections.get(session.id);
    if (!section) {
      section = el('agent').content.firstElementChild.cloneNode(true);
      section.dataset.sessionId = session.id;
      section.querySelector('h2').textContent = session.label;
      section.querySelector('code').textContent = session.id.slice(0, 8);
      section.querySelector('.dot').style.backgroundColor = session.color;
      list.append(section);
    }
    sections.delete(session.id);
    renderTabs(section.querySelector('.tabs'), session.tabs);
  }
  for (const section of sections.values()) section.remove();
}

async function update(action, fields = {}) {
  clearTimeout(refreshTimer);
  const request = ++revision;
  let data;
  try {
    data = await chrome.runtime.sendMessage({ action, ...fields });
  } catch {
    if (request !== revision) return;
    generalError = 'Reload HawkBrowser in chrome://extensions.';
    showError();
    return;
  }
  if (request !== revision) return;
  if (!data || !Array.isArray(data.sessions) || !Array.isArray(data.blocked)) {
    generalError = 'Reload HawkBrowser in chrome://extensions.';
    showError();
    return;
  }
  if (action !== 'refresh' || data.error) generalError = data.error || '';
  showError();
  el('status').textContent = data.status;
  el('status').dataset.running = data.running;
  if (data.running || data.retrying) refreshTimer = setTimeout(() => update('refresh'), 1000);
  el('start').hidden = data.running;
  el('stop').hidden = !data.running && !data.retrying;
  const blocked = JSON.stringify(data.blocked);
  if (blocked !== lastBlocked) {
    renderAccess(data);
    lastBlocked = blocked;
  }
  const sessions = JSON.stringify(data.sessions);
  if (sessions !== lastSessions) {
    renderAgents(data.sessions);
    lastSessions = sessions;
  }
  return !data.error;
}
for (const id of ['start', 'stop']) el(id).onclick = () => update(id);
el('refresh').onclick = () => showSites();
el('more').onclick = () => {
  const details = el('details');
  details.hidden = !details.hidden;
  el('more').setAttribute('aria-expanded', String(!details.hidden));
  if (!details.hidden) showSites();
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
    addRow(list, url.hostname, 'Reset', () => showSites(origin));
  }
  list.hidden = !list.childElementCount;
}
