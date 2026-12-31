const credentialSegment = /\/(?:tfa|2fa|mfa|totp|recovery|backup[-_]?codes?|tokens?|api[-_]?keys?|credentials?|secrets?|password)(?:\/|$|[?#])/i;

const referencePath = /^\/(?:docs|documentation|design-tokens|usage)\//i;
const publicEnd = /\/(?:tokens|secrets)\/?$/i;
export const pathRules = {
  credential: credentialSegment.source,
  reference: referencePath.source,
  publicEnd: publicEnd.source
};

function isCredentialPath(pathname) {
  let path;
  try { path = decodeURIComponent(pathname); } catch { return true; }
  if (referencePath.test(path)) path = path.replace(publicEnd, '');
  return credentialSegment.test(path);
}

export function siteOrigin(host) {
  if (!/^[\p{L}\p{N}\p{M}.-]+$/u.test(host)) return;
  let url;
  try { url = new URL('https://' + host); } catch { return; }
  if (url.hostname.length > 253 || url.hostname.split('.').some(label =>
    !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(label))) return;
  if (/^[0-9.]+$/.test(url.hostname) && url.hostname !== host) return;
  return url.origin;
}

const pattern = origin => origin + '/*';

export async function permitted(client, origin, live) {
  if (client.isBlocked(origin)) return false;
  const granted = await chrome.permissions.contains({ origins: [pattern(origin)] });
  return granted && live() && !client.isBlocked(origin);
}

export function approvedUrl(client, value) {
  let url;
  try { url = new URL(value); } catch { return; }
  if (url.protocol === 'https:' && !url.username && !url.password && !url.port &&
      !client.isBlocked(url.origin) && !isCredentialPath(url.pathname)) return url;
}

export function createAccess(clients, decisions, releaseTab) {
  const blocked = new Set();
  const requests = new Set();
  const prefix = 'domain:';

  function valid(origin) {
    return typeof origin === 'string' && origin.startsWith('https://') && siteOrigin(origin.slice(8)) === origin;
  }

  function isBlocked(origin) {
    const host = new URL(origin).hostname.replace(/\.+$/, '');
    for (const site of blocked) {
      const domain = site.slice(8);
      if (host === domain || host.endsWith('.' + domain)) return true;
    }
    return false;
  }

  function release(matches) {
    for (const client of clients.values()) {
      for (const [tabId, site] of client.tabs) if (matches(site)) releaseTab(tabId);
    }
    decisions.dismissStale();
  }

  async function restore() {
    const saved = await chrome.storage.local.get(null);
    for (const [key, value] of Object.entries(saved)) {
      if (!key.startsWith(prefix)) continue;
      const origin = key.slice(prefix.length);
      if (valid(origin) && value === 'block') blocked.add(origin);
    }
  }

  const ready = restore();
  let writes = ready;
  function changeAccess({ action, origin }) {
    if (!valid(origin)) return Promise.resolve('Invalid site.');
    const change = writes.then(async () => {
      const key = prefix + origin;
      if (action === 'block') {
        await chrome.storage.local.set({ [key]: 'block' });
        blocked.add(origin);
        release(isBlocked);
      } else if (action === 'unblock') {
        await chrome.storage.local.remove(key);
        blocked.delete(origin);
      }
    });
    writes = change.catch(() => ready);
    return change;
  }

  chrome.permissions.onRemoved.addListener(({ origins = [] }) => {
    if (origins.length) release(site => origins.includes(pattern(site)) || origins.some(value => value === '<all_urls>' || value.includes('://*')));
  });

  async function requestAccess(client, domain, live) {
    const origin = typeof domain === 'string' && siteOrigin(domain);
    if (!origin) return { error: 'Provide an exact domain without a path or port.' };
    if (isBlocked(origin)) return { error: 'Site blocked by owner.' };
    if (await permitted(client, origin, live)) return { text: 'Already allowed: ' + origin };
    if (!live() || isBlocked(origin)) return { error: 'Site unavailable.' };
    if (requests.has(origin)) return { error: 'Approval already pending for this site.' };
    requests.add(origin);
    const current = () => live() && !isBlocked(origin);
    try {
      const details = { origin, label: client.label, code: client.id.slice(0, 8), target: ['site'] };
      const allow = await decisions.ask(details, client.pending.cancelled, current);
      if (!allow || !await permitted(client, origin, current)) return { error: 'Site access not approved.' };
      return { text: 'Allowed for all agents: ' + origin };
    } finally {
      requests.delete(origin);
    }
  }

  return { ready, blocked, isBlocked, changeAccess, requestAccess };
}
