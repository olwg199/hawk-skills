import { createDecisions } from './decisions.js';
import { createAccess } from './permissions.js';
import { maxMessageBytes } from './protocol.js';
import { createSessions } from './sessions.js';
import { createWorkspace } from './workspace.js';

const clients = new Map();
const decisions = createDecisions();
const workspace = createWorkspace(clients, decisions);
const { dispatch, reset } = createSessions(clients, workspace);
const { changeAccess, revokeUnused } = createAccess(clients, decisions.dismissStale);
let port;
let status = 'Off';

function stop(reason) {
  const connection = port;
  port = undefined;
  reset();
  status = reason;
  connection?.disconnect();
  void revokeUnused();
}

function start() {
  if (port) return;
  status = 'Connecting';
  const connection = chrome.runtime.connectNative('local.beatbrowser');
  port = connection;
  connection.onDisconnect.addListener(() => {
    const failed = chrome.runtime.lastError;
    if (port === connection) stop(failed ? 'Host unavailable' : 'Disconnected');
  });
  connection.onMessage.addListener(async message => {
    if (port !== connection) return;
    const { session, event, id } = message;
    if (event === 'ready') {
      status = 'Connected';
      return;
    }
    if (event === 'leave') {
      clients.get(session)?.pending?.cancel();
      clients.delete(session);
      void revokeUnused();
      return;
    }
    if (event === 'cancel') {
      const client = clients.get(session);
      if (client?.pending && client.pending.id === id) {
        client.pending.cancel();
        client.pending = undefined;
      }
      return;
    }
    const reply = await dispatch(message);
    if (!reply || connection !== port) return;
    if (new TextEncoder().encode(JSON.stringify(reply)).byteLength > maxMessageBytes) {
      reply.response = { error: 'Response exceeds the local message limit.' };
    }
    connection.postMessage(reply);
  });
}

function panelState() {
  return { status, running: !!port, sessions: [...clients.values()].map(client => ({
    id: client.id, label: client.label, color: client.color, origins: [...client.origins],
    blocked: [...client.blocked], tabs: [...client.tabs.keys()]
  })) };
}

chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (message.action === 'checkAction') {
    const client = clients.get(message.session);
    const action = client?.pending?.action;
    respond(Boolean(action && action.token === message.token && sender.frameId === 0 &&
      sender.tab?.id === action.tabId && sender.origin === action.origin &&
      client.tabs.get(action.tabId) === action.origin && client.origins.has(action.origin)));
    return;
  }
  if (sender.url !== chrome.runtime.getURL('popup.html')) return decisions.respond(message, sender, respond);
  if (message.action === 'sites') {
    decisions.sites(message.reset).then(sites => respond({ sites }), () => respond({ error: 'Could not load saved decisions.' }));
    return true;
  }
  if (message.action === 'start') start();
  if (message.action === 'stop') stop('Off');
  if (['approve', 'revoke', 'block', 'unblock'].includes(message.action)) {
    changeAccess(message).then(error => respond({ ...panelState(), error }), () => {
      respond({ ...panelState(), error: 'Could not update site access.' });
    });
    return true;
  }
  if (message.action === 'release') workspace.release(message.tabId);
  respond(panelState());
});
