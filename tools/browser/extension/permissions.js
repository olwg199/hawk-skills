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
  const granted = await chrome.permissions.contains({ origins: [pattern(origin)] });
  return granted && live() && client.origins.has(origin) && !client.blocked.has(origin);
}

export function approvedUrl(client, value) {
  let url;
  try { url = new URL(value); } catch { return; }
  if (url.protocol === 'https:' && !url.username && !url.password && !url.port &&
      client.origins.has(url.origin) && !client.blocked.has(url.origin) && !isCredentialPath(url.pathname)) return url;
}

export function createAccess(clients, dismissStale) {
  function revoke(client, origin) {
    client.origins.delete(origin);
    for (const [tabId, site] of client.tabs) if (origin === site) client.tabs.delete(tabId);
    dismissStale();
  }

  async function revokeUnused() {
    const { origins = [] } = await chrome.permissions.getAll();
    const used = new Set();
    for (const client of clients.values()) {
      for (const origin of client.origins) used.add(pattern(origin));
    }
    const unused = origins.filter(value => !used.has(value));
    if (unused.length) await chrome.permissions.remove({ origins: unused });
  }

  async function changeAccess({ action, session, origin }) {
    const client = clients.get(session);
    if (!client || typeof origin !== 'string' || !origin.startsWith('https://') || siteOrigin(origin.slice(8)) !== origin) {
      return 'The session or site is unavailable.';
    }
    if (action === 'approve') {
      if (client.blocked.has(origin)) return 'Unblock this site first.';
      const granted = await chrome.permissions.request({ origins: [pattern(origin)] });
      if (!granted) return 'Access was not granted.';
      if (clients.get(session) === client && !client.blocked.has(origin)) client.origins.add(origin);
      else await revokeUnused();
    } else if (action === 'unblock') {
      client.blocked.delete(origin);
    } else {
      if (action === 'block') client.blocked.add(origin);
      revoke(client, origin);
      await revokeUnused();
    }
  }

  chrome.permissions.onRemoved.addListener(({ origins = [] }) => {
    for (const client of clients.values()) {
      for (const origin of client.origins) if (origins.includes(pattern(origin))) revoke(client, origin);
    }
  });
  chrome.runtime.onStartup.addListener(revokeUnused);
  chrome.runtime.onInstalled.addListener(revokeUnused);
  return { changeAccess, revokeUnused };
}
