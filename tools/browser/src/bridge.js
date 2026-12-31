#!/usr/bin/env node
import { randomUUID } from 'node:crypto';
import { createConnection, createServer } from 'node:net';
import { lstatSync, mkdirSync, rmSync, unlinkSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { pipeFile, receive, recordedPipe, send, socketPath } from './channel.js';
import { createJournal, startRequest } from './journal.js';
import { maxReplyBytes } from '../extension/protocol.js';

if (!/^chrome-extension:\/\/[a-p]{32}\/$/.test(process.argv[2] || '')) process.exit(1);
process.umask(0o077);
const windows = process.platform === 'win32';

function isStale(path, closedCode) {
  return new Promise(resolve => {
    const probe = createConnection(path);
    probe.setTimeout(1000);
    probe.once('connect', () => { probe.destroy(); resolve(false); });
    probe.once('timeout', () => { probe.destroy(); resolve(false); });
    probe.once('error', error => resolve(error.code === closedCode));
  });
}

async function claimSocket() {
  const path = socketPath(true);
  const previous = lstatSync(path, { throwIfNoEntry: false });
  if (previous) {
    if (!previous.isSocket() || previous.uid !== process.getuid()) process.exit(1);
    const stale = await isStale(path, 'ECONNREFUSED');
    const current = lstatSync(path, { throwIfNoEntry: false });
    if (!stale || !current?.isSocket() || current.dev !== previous.dev || current.ino !== previous.ino) process.exit(1);
    unlinkSync(path);
  }
  return path;
}

async function claimPipe() {
  mkdirSync(dirname(pipeFile), { recursive: true });
  const previous = recordedPipe();
  if (previous && !await isStale(previous, 'ENOENT')) process.exit(1);
  if (recordedPipe() !== previous) process.exit(1);
  rmSync(pipeFile, { force: true });
  return '\\\\.\\pipe\\hawkbrowser-' + randomUUID();
}

const path = windows ? await claimPipe() : await claimSocket();
const sessions = new Map();
const journal = createJournal();
let stopping = false;
const server = createServer(socket => {
  const session = randomUUID();
  const state = { socket, pending: null };
  sessions.set(session, state);
  socket.on('error', () => socket.destroy());
  socket.on('close', () => {
    sessions.delete(session);
    if (!stopping && state.agent) journal.disconnect(session, state.agent, state.pending, false);
    if (!stopping) send(process.stdout, { session, event: 'leave' });
  });
  receive(socket, ({ event, id, name, args, label, reason }) => {
    if (typeof id !== 'string' || id.length !== 36) return socket.destroy();
    if (event === 'cancel') {
      if (state.pending?.id !== id) return;
      journal.cancel(session, state.agent, state.pending, reason);
      state.pending = null;
      send(process.stdout, { event, session, id });
      return;
    }
    if (event !== undefined || state.pending) return socket.destroy();
    state.agent ??= ['Codex', 'Claude Code', 'Antigravity'].includes(label) ? label : 'MCP';
    state.pending = startRequest(id, name, args);
    send(process.stdout, { session, id, name, args, label });
  });
});
server.maxConnections = 12;
const stop = () => {
  if (stopping) return;
  stopping = true;
  if (windows && recordedPipe() === path) rmSync(pipeFile, { force: true });
  for (const [session, state] of sessions) {
    if (state.agent) journal.disconnect(session, state.agent, state.pending, true);
    state.socket.destroy();
  }
  server.close(() => process.exit(0));
};
process.stdin.on('end', stop);
process.stdin.on('error', stop);
process.stdout.on('error', stop);
process.on('SIGTERM', stop);
receive(process.stdin, message => {
  if (message.event === 'cleanup') return journal.cleanup(message);
  if (message.event === 'capture') return journal.capture(message);
  const { session, id, response } = message;
  const state = sessions.get(session);
  if (!state || !id || state.pending?.id !== id) {
    if (response?.audit && typeof response.audit === 'object') journal.capture({ session, id, audit: response.audit });
    return;
  }
  if (!response || typeof response !== 'object') return state.socket.destroy();
  journal.reply(session, state.agent, state.pending, response);
  delete response.audit;
  state.pending = null;
  try {
    send(state.socket, { id, response }, maxReplyBytes);
  } catch (error) {
    state.socket.destroy(error);
  }
}, maxReplyBytes);
server.on('error', () => process.exit(1));
server.listen(path, () => {
  if (windows) writeFileSync(pipeFile, path, { flag: 'wx' });
  send(process.stdout, { event: 'ready' });
});
