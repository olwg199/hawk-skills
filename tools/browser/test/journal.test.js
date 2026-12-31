import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { EventEmitter, once } from 'node:events';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { createConnection } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { receive, send } from '../src/channel.js';
import { createJournal, startRequest } from '../src/journal.js';

const windows = process.platform === 'win32';
function fixture(t) {
  const home = mkdtempSync(windows ? join(tmpdir(), 'hawk-events-') : '/tmp/hawk-events-');
  t.after(() => rmSync(home, { recursive: true, force: true }));
  const dir = join(home, '.hawkbrowser');
  mkdirSync(dir, { mode: 0o700 });
  const file = join(dir, 'events.jsonl');
  return { home, dir, file, rows: () => readFileSync(file, 'utf8').trim().split('\n').map(JSON.parse) };
}

test('bridge keeps one redacted history for two clients, including late capture and cleanup', { timeout: 5000 }, async t => {
  const { home, dir, file, rows } = fixture(t);
  const host = spawn(process.execPath, [fileURLToPath(new URL('../src/bridge.js', import.meta.url)), 'chrome-extension://' + 'a'.repeat(32) + '/'], {
    env: windows ? { USERPROFILE: home, SystemRoot: process.env.SystemRoot } : { HOME: home },
    stdio: ['pipe', 'pipe', 'inherit']
  });
  const exit = once(host, 'exit');
  const sockets = [];
  t.after(async () => {
    for (const socket of sockets) socket.destroy();
    host.kill();
    await exit;
  });
  const frames = new EventEmitter();
  receive(host.stdout, message => frames.emit('frame', message));
  const next = async () => (await once(frames, 'frame', { signal: t.signal }))[0];
  assert.equal((await next()).event, 'ready');
  function client(label) {
    const socket = createConnection(windows ? readFileSync(join(dir, 'control.pipe'), 'utf8') : join(dir, 'control.sock'));
    sockets.push(socket);
    receive(socket, message => socket.emit('reply', message));
    async function request(name, args) {
      const id = randomUUID();
      send(socket, { id, name, args, label });
      const frame = await next();
      assert.equal(frame.id, id);
      return { session: frame.session, id };
    }
    async function reply(request, response) {
      send(host.stdin, { ...request, response });
      const [message] = await once(socket, 'reply', { signal: t.signal });
      assert.equal(message.id, request.id);
      return message.response;
    }
    return { socket, request, reply };
  }
  const first = client('Codex');
  const second = client('private-label');
  const open = await first.request('open', { url: 'https://example.org/private-path?token=private-query' });
  const type = await second.request('type', { tabId: 6, text: 'private-input', selector: 'private-selector' });
  assert.deepEqual(await first.reply(open, { text: 'private-output', audit: { tabId: 4 } }), { text: 'private-output' });
  await second.reply(type, { error: 'private-error', audit: { domain: 'private-domain/path', stage: 'private-stage', active: 'private-status' } });
  const shot = await first.request('screenshot', { tabId: 4, fullPage: true });
  send(first.socket, { event: 'cancel', id: shot.id });
  assert.equal((await next()).event, 'cancel');
  first.socket.end();
  assert.equal((await next()).event, 'leave');
  send(host.stdin, { ...shot, response: { text: 'private-stale' } });
  send(host.stdin, { ...shot, event: 'capture', audit: { stage: 'Page.captureScreenshot', detached: true, focused: false, interruption: 'cancelled' } });
  send(host.stdin, { session: shot.session, event: 'cleanup', tabId: 4, domain: 'example.org', result: 'skipped', reason: 'Pinned tab' });
  const deny = await second.request('hidden', { tabId: 6, name: 'private-field' });
  await second.reply(deny, { error: 'Read not approved.', audit: { domain: 'example.net' } });
  await second.request('upload', { tabId: 6, files: ['/private-path'] });
  second.socket.end();
  assert.equal((await next()).event, 'leave');
  host.stdin.end();
  assert.equal((await exit)[0], 0);
  const events = rows();
  assert.deepEqual(events.map(row => [row.tool, row.result]), [
    ['open', 'success'], ['type', 'error'], ['screenshot', 'cancelled'], ['session', 'disconnected'],
    ['cleanup', 'skipped'], ['hidden', 'denied'], ['upload', 'disconnected']
  ]);
  assert.equal(events[0].domain, 'example.org');
  assert.equal(events[0].tabId, 4);
  assert.equal(events[0].agent, 'Codex');
  assert.equal(events[1].agent, 'MCP');
  assert.equal(events[1].reason, 'Unrecognized error');
  assert.equal(events[2].stage, 'Page.captureScreenshot');
  assert.equal(events[2].focused, false);
  assert.equal(events[2].detached, true);
  assert.equal(events[2].fullPage, true);
  assert.equal(events[2].interruption, 'cancelled');
  assert.equal(events[4].session, open.session);
  assert.equal(events[4].reason, 'Pinned tab');
  assert.equal(events[5].domain, 'example.net');
  assert.equal(events[5].reason, 'Read not approved.');
  assert.equal(events[6].session, type.session);
  assert.doesNotMatch(readFileSync(file, 'utf8'), /private-/);
  if (!windows) assert.equal(statSync(file).mode & 0o777, 0o600);
});

test('journal distinguishes a reload retry from a changed URL', t => {
  const { file, rows } = fixture(t);
  const journal = createJournal(file);
  const session = randomUUID();
  const request = startRequest(randomUUID(), 'screenshot', { tabId: 7 });
  journal.reply(session, 'Codex', request, { audit: { retried: true, stage: 'complete' } });
  journal.reply(session, 'Codex', request, { error: 'Screenshot stopped: URL changed.', audit: { stage: 'wait for page' } });
  const [success, failure] = rows();
  assert.equal(success.retried, true);
  assert.equal(success.result, 'success');
  assert.equal(failure.stage, 'wait for page');
  assert.equal(failure.reason, 'URL changed');
});

test('journal retains the newest 1000 rows across restarts and limits failure details', t => {
  const { file, rows } = fixture(t);
  writeFileSync(file, Array.from({ length: 1000 }, (_, index) => JSON.stringify({ index })).join('\n') + '\n');
  const session = randomUUID();
  const request = startRequest(randomUUID(), 'screenshot', { tabId: 5 });
  createJournal(file).reply(session, 'MCP', request, { error: 'Screenshot failed (attach): debugger already attached.' });
  createJournal(file).reply(session, 'MCP', request, { error: 'Screenshot failed (attach): private-error.' });
  const events = rows();
  assert.equal(events.length, 1000);
  assert.equal(events[0].index, 2);
  assert.equal(events.at(-2).stage, 'attach');
  assert.equal(events.at(-2).reason, 'debugger already attached');
  assert.equal(events.at(-1).reason, 'Unrecognized error');
});
