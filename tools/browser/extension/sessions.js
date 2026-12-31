import { agentLabel } from './protocol.js';
import { approvedUrl } from './permissions.js';

const palette = ['green', 'purple', 'blue', 'orange', 'cyan', 'pink', 'yellow', 'red', 'grey'];
const actions = new Set(['click', 'type', 'select', 'scroll', 'press', 'upload', 'download', 'history']);
const observations = new Set(['read', 'screenshot', 'hidden', 'json', 'snapshot', 'find', 'wait']);

async function changePage(client, perform) {
  client.busy = true;
  try {
    return await perform();
  } finally {
    client.next = Date.now() + 1000;
    client.busy = false;
  }
}

const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

export function createSessions(clients, { listTabs, openTab, pageCommand }, access) {
  function newClient(id, label) {
    const used = new Set([...clients.values()].map(client => client.color));
    const color = palette.find(value => !used.has(value)) || 'grey';
    return { id, label: agentLabel(label, 48), color, isBlocked: access.isBlocked, tabs: new Map(), next: 0 };
  }

  async function run(client, name, args, live) {
    await access.ready;
    if (!live()) return { error: 'Cancelled' };
    if (name === 'tabs') return listTabs(client, live);
    if (name === 'request_access') return access.requestAccess(client, args.domain, live);
    const delay = client.next - Date.now();
    if (client.busy || (delay > 0 && !['read', 'wait', 'screenshot', 'close_tab'].includes(name))) {
      return { error: 'Wait for the page to settle before the next action.' };
    }
    if (delay > 0 && name !== 'close_tab') await pause(delay);
    if (!live()) return { error: 'Cancelled' };
    if (name === 'open') {
      if (!approvedUrl(client, args.url)) return { error: 'Site or URL not allowed.' };
      return changePage(client, () => openTab(client, args.url, live));
    }
    if (name !== 'close_tab' && !actions.has(name) && !observations.has(name)) return { error: 'Unsupported command' };
    const execute = (current = live) => pageCommand(client, name, args, current);
    if (name !== 'wait') return actions.has(name) ? changePage(client, execute) : execute();

    const timeout = args.timeoutMs ?? 5000;
    const timedOut = { error: 'Wait timed out' };
    if (timeout === 0) {
      const result = await execute();
      return result.pending ? timedOut : result;
    }
    const deadline = performance.now() + timeout;
    const signal = AbortSignal.timeout(timeout);
    const expired = new Promise(resolve => {
      signal.onabort = () => resolve(timedOut);
    });
    const current = () => live() && !signal.aborted && performance.now() < deadline;
    try {
      while (current()) {
        const result = await Promise.race([execute(current), expired]);
        if (!current()) break;
        if (!result.pending) return result;
        await pause(Math.min(deadline - performance.now(), 250));
      }
      return live() ? timedOut : { error: 'Wait cancelled' };
    } finally {
      signal.onabort = null;
    }
  }

  async function dispatch({ session, id, name, args, label }) {
    if (!clients.has(session)) clients.set(session, newClient(session, label));
    const client = clients.get(session);
    const origin = client.tabs.get(args.tabId);
    const audit = origin ? { domain: new URL(origin).hostname } : {};
    if (name === 'screenshot') Object.assign(audit, { stage: 'check tab', fullPage: !!args.fullPage });
    const pending = { id, audit };
    pending.cancelled = new Promise(resolve => { pending.cancel = resolve; });
    client.pending = pending;
    const live = () => clients.get(session) === client && client.pending === pending;
    let response;
    try {
      response = await run(client, name, args, live);
    } catch {
      response = { error: 'Operation interrupted. Check the page before retrying.' };
    }
    if (!live()) {
      if (name === 'screenshot') return { session, id, event: 'capture', audit };
      return;
    }
    response.audit = audit;
    pending.cancel();
    client.pending = undefined;
    return { session, id, response };
  }

  function reset() {
    for (const client of clients.values()) client.pending?.cancel();
    clients.clear();
  }
  return { dispatch, reset };
}
