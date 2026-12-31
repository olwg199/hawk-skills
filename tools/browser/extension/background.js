import { createDecisions } from './decisions.js';
import { createAccess } from './permissions.js';
import { maxMessageBytes, maxReplyBytes } from './protocol.js';
import { createSessions } from './sessions.js';
import { createWorkspace } from './workspace.js';

const clients = new Map();
const decisions = createDecisions();
const workspace = createWorkspace(clients, decisions);
const access = createAccess(clients, decisions, workspace.release);
const { dispatch, reset } = createSessions(clients, workspace, access);
let port;
let status = 'Off';
let retryTimer;
let retryDelay = 1000;
const cleanupResults = [];

function flushCleanup() {
  while (port && status === 'Connected' && cleanupResults.length) {
    try {
      port.postMessage(cleanupResults[0]);
      cleanupResults.shift();
    } catch {
      reconnect('Disconnected');
      return;
    }
  }
}

function reportCleanup(session, entry) {
  cleanupResults.push({ event: 'cleanup', session, ...entry, occurredAt: Date.now() });
  if (cleanupResults.length > 1000) cleanupResults.shift();
  flushCleanup();
}

function stop(reason) {
  clearTimeout(retryTimer);
  retryTimer = undefined;
  const connection = port;
  port = undefined;
  reset();
  status = reason;
  connection?.disconnect();
}

function reconnect(reason) {
  for (const [session, client] of clients) {
    void workspace.closeSession(client, entry => reportCleanup(session, entry));
  }
  stop(reason);
  retryTimer = setTimeout(start, retryDelay);
  retryDelay = Math.min(20000, retryDelay * 2);
}

function start() {
  if (port) return;
  clearTimeout(retryTimer);
  retryTimer = undefined;
  status = 'Connecting';
  let connection;
  try {
    connection = chrome.runtime.connectNative('local.hawkbrowser');
  } catch {
    reconnect('Host unavailable');
    return;
  }
  port = connection;
  connection.onDisconnect.addListener(() => {
    const failed = chrome.runtime.lastError;
    if (port === connection) reconnect(failed ? 'Host unavailable' : 'Disconnected');
  });
  connection.onMessage.addListener(async message => {
    if (port !== connection) return;
    const { session, event, id } = message;
    if (event === 'ready') {
      retryDelay = 1000;
      status = 'Connected';
      flushCleanup();
      return;
    }
    if (event === 'leave') {
      const client = clients.get(session);
      if (!client) return;
      client.pending?.cancel();
      clients.delete(session);
      await workspace.closeSession(client, entry => reportCleanup(session, entry));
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
    const limit = message.name === 'screenshot' ? maxReplyBytes : maxMessageBytes;
    if (new TextEncoder().encode(JSON.stringify(reply)).byteLength > limit) {
      reply.response = { error: 'Response exceeds the local message limit.', audit: reply.response.audit };
    }
    connection.postMessage(reply);
  });
}

chrome.runtime.onStartup.addListener(start);
chrome.runtime.onInstalled.addListener(start);

function panelState() {
  return {
    status, running: !!port, retrying: retryTimer !== undefined,
    blocked: [...access.blocked].sort(),
    sessions: [...clients.values()].map(client => ({
      id: client.id, label: client.label, color: client.color,
      tabs: Array.from(client.tabs, ([id, origin]) => ({ id, host: new URL(origin).hostname }))
    }))
  };
}

chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (message.action === 'checkAction') {
    const client = clients.get(message.session);
    const action = client?.pending?.action;
    respond(Boolean(action && action.token === message.token && sender.frameId === 0 &&
      sender.tab?.id === action.tabId && sender.origin === action.origin &&
      client.tabs.get(action.tabId) === action.origin && !access.isBlocked(action.origin)));
    return;
  }
  if (sender.url !== chrome.runtime.getURL('popup.html')) return decisions.respond(message, sender, respond);
  if (message.action === 'sites') {
    decisions.sites(message.reset).then(sites => respond({ sites }), () => respond({ error: 'Could not load saved decisions.' }));
    return true;
  }
  if (message.action === 'start') start();
  if (message.action === 'stop') {
    workspace.stopCleanup();
    stop('Off');
    retryDelay = 1000;
  }
  if (message.action === 'release') workspace.release(message.tabId);
  const pending = ['block', 'unblock'].includes(message.action)
    ? access.changeAccess(message) : access.ready;
  pending.then(error => respond({ ...panelState(), error }), () => {
    respond({ ...panelState(), error: 'Could not load or update site access.' });
  });
  return true;
});
