import { maxKeyLength, validJsonPath } from './protocol.js';

export function createDecisions() {
  const prefix = 'read:';
  const dialogs = new Map();
  const revisions = new Map();
  const siteWrites = new Map();

  function writeSite(origin, write) {
    const previous = siteWrites.get(origin) ?? Promise.resolve();
    const result = previous.then(write);
    const release = () => {
      if (siteWrites.get(origin) === pending) siteWrites.delete(origin);
    };
    const pending = result.then(release, release);
    siteWrites.set(origin, pending);
    return result;
  }

  chrome.windows.onRemoved.addListener(id => {
    for (const request of dialogs.values()) {
      if (request.windowId === id) request.finish();
    }
  });

  function dismissStale() {
    for (const request of dialogs.values()) {
      if (!request.current()) request.finish();
    }
  }

  async function ask(details, cancelled, current) {
    const url = chrome.runtime.getURL('decision.html') + '?request=' + crypto.randomUUID();
    const request = { details, current };
    const answer = new Promise(resolve => { request.finish = resolve; });
    dialogs.set(url, request);
    const timeout = AbortSignal.timeout(25000);
    timeout.onabort = () => request.finish();
    try {
      const win = await chrome.windows.create({ url, type: 'popup', width: 490, height: 440, focused: true });
      request.windowId = win.id;
      return await Promise.race([answer, cancelled]);
    } finally {
      timeout.onabort = null;
      dialogs.delete(url);
      if (request.dismiss) request.dismiss(true);
      else if (request.windowId !== undefined) {
        try {
          const tabs = await chrome.tabs.query({ windowId: request.windowId });
          const popup = tabs.find(tab => (tab.pendingUrl || tab.url) === url);
          if (popup) await chrome.tabs.remove(popup.id);
        } catch (error) {
          if (!/No (tab|window) with id/i.test(error.message)) throw error;
        }
      }
    }
  }

  function respond(message, sender, reply) {
    const pending = dialogs.get(sender.url);
    if (!pending) return;
    if (!pending.current()) {
      pending.finish();
      reply(false);
      return;
    }
    if (message.action === 'dismiss') {
      pending.dismiss = reply;
      return true;
    }
    if (message.action === 'details') reply(pending.details);
    if (message.action === 'choose' && typeof message.allow === 'boolean') {
      pending.finish(message.allow);
      reply(true);
    }
  }

  function lookup(saved, target) {
    const [name, index, path] = target;
    if (name === 'json') {
      for (const [key, allow] of Object.entries(saved)) {
        const [kind, savedIndex, savedPath] = JSON.parse(key);
        if (kind !== 'json' || savedIndex !== index || allow) continue;
        const common = Math.min(savedPath.length, path.length);
        if (savedPath.slice(0, common).every((part, i) => part === path[i])) return false;
      }
    }
    return saved[JSON.stringify(target)];
  }

  async function decide(client, origin, name, args, live) {
    const target = name === 'hidden' ? ['hidden', args.name] : ['json', args.index, args.path ?? []];
    if (name === 'hidden' && (typeof args.name !== 'string' || !args.name || args.name.length > maxKeyLength)) return;
    if (name === 'json' && (!Number.isSafeInteger(args.index) || args.index < 0 || !validJsonPath(target[2]))) return;
    const key = prefix + origin;
    const before = revisions.get(origin);
    const current = () => live() && before === revisions.get(origin);
    const load = async () => (await chrome.storage.local.get(key))[key] ?? {};
    async function readSaved() {
      await siteWrites.get(origin);
      return lookup(await load(), target);
    }
    const saved = await readSaved();
    if (!current() || saved === false) return;
    const allow = saved ?? await ask({ origin, target, label: client.label, code: client.id.slice(0, 8) }, client.pending.cancelled, current);
    if (typeof allow !== 'boolean' || !current()) return;

    async function canRead() {
      const latest = await readSaved();
      return allow && current() && latest !== false;
    }

    async function save() {
      const latest = await load();
      if (!current()) return false;
      if (allow) {
        const previous = lookup(latest, target);
        if (previous !== undefined) return previous;
      }
      latest[JSON.stringify(target)] = allow;
      await chrome.storage.local.set({ [key]: latest });
      return current();
    }
    return { allow, current, canRead, commit: () => writeSite(origin, save) };
  }

  async function sites(reset) {
    if (reset) {
      revisions.set(reset, Symbol());
      dismissStale();
      await writeSite(reset, () => chrome.storage.local.remove(prefix + reset));
    }
    return Object.keys(await chrome.storage.local.get(null)).filter(key => key.startsWith(prefix))
      .map(key => key.slice(prefix.length)).sort();
  }
  return { ask, decide, respond, sites, dismissStale };
}
