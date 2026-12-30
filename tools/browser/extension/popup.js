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

function renderAgent(session) {
  const section = el('agent').content.firstElementChild.cloneNode(true);
  section.querySelector('h2').textContent = session.label;
  section.querySelector('code').textContent = session.id.slice(0, 8);
  section.querySelector('.dot').style.backgroundColor = session.color;
  const input = section.querySelector('input');
  const change = (action, origin) => update(action, { session: session.id, origin });
  for (const action of ['approve', 'block']) {
    section.querySelector('.' + action).onclick = () => {
      const origin = siteOrigin(input.value.trim());
      if (!origin) {
        generalError = 'Enter a domain such as example.org without a path or port.';
        showError();
        input.focus();
        return;
      }
      const host = new URL(origin).hostname;
      if (action === 'approve' && session.blocked.includes(origin)) {
        generalError = 'First unblock ' + host + '.';
        showError();
        return;
      }
      change(action, origin);
    };
  }
  for (const origin of session.origins) {
    const host = new URL(origin).hostname;
    addRow(section.querySelector('.allowed'), 'Allowed', host, [
      ['Revoke', () => change('revoke', origin)],
      ['Block', () => change('block', origin)]
    ]);
  }
  for (const origin of session.blocked) {
    addRow(section.querySelector('.denied'), 'Blocked', new URL(origin).hostname, [
      ['Unblock', () => change('unblock', origin)]
    ]);
  }
  if (session.blocked.length) {
    const note = document.createElement('p');
    note.textContent = 'After unblocking a site, click Allow to grant access.';
    section.querySelector('.denied').append(note);
  }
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
    generalError = 'The extension did not respond. Click Refresh to try again.';
    showError();
    return;
  }
  if (!data || !Array.isArray(data.sessions)) {
    generalError = 'The extension did not respond. Click Refresh to try again.';
    showError();
    return;
  }
  generalError = data.error || '';
  showError();
  el('status').textContent = data.status;
  el('status').dataset.running = data.running;
  if (data.status === 'Connecting') refreshTimer = setTimeout(() => update('refresh'), 600);
  el('start').hidden = data.running;
  el('stop').hidden = !data.running;
  el('hint').textContent = data.sessions.length
    ? 'Check that the code matches the one from your agent. Access ends when the agent disconnects.'
    : data.running ? 'No agents connected. Click Refresh after an agent connects.' : 'Click Start to manage agent access.';
  el('clients').replaceChildren(...data.sessions.map(renderAgent));
}
for (const id of ['start', 'stop']) el(id).onclick = () => update(id);
el('refresh').onclick = () => { update('refresh'); showSites(); };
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
  if (!data || data.error || !Array.isArray(data.sites) || data.sites.some(origin =>
    typeof origin !== 'string' || !origin.startsWith('https://') || siteOrigin(origin.slice(8)) !== origin)) {
    sitesError = data?.error || 'Could not load saved decisions.';
    showError();
    return;
  }
  sitesError = '';
  showError();
  const list = el('decisions');
  list.replaceChildren();
  list.hidden = !data.sites.length;
  for (const origin of data.sites) {
    addRow(list, 'Saved read decisions', new URL(origin).hostname, [['Reset', () => showSites(origin)]]);
  }
}
await showSites();
