import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { EventEmitter, on, once } from 'node:events';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { PassThrough } from 'node:stream';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { receive, send } from '../src/channel.js';
import { maxMessageBytes, maxReplyBytes } from '../extension/protocol.js';

const windows = process.platform === 'win32';

async function startSession(t, ...options) {
  const home = mkdtempSync(windows ? join(tmpdir(), 'hawk-mcp-') : '/tmp/hawk-mcp-');
  const dir = join(home, '.hawkbrowser');
  const endpoint = windows ? '\\\\.\\pipe\\hawkbrowser-' + randomUUID() : join(dir, 'control.sock');
  const events = new EventEmitter();
  const frames = on(events, 'frame', { signal: t.signal });
  const sockets = new Set();
  const bridge = createServer(socket => {
    sockets.add(socket);
    socket.on('close', () => sockets.delete(socket));
    socket.on('error', error => events.emit('error', error));
    receive(socket, frame => events.emit('frame', socket, frame));
  });
  let child;
  t.after(async () => {
    try {
      for (const socket of sockets) socket.destroy();
      bridge.close();
      if (child && child.exitCode === null && child.signalCode === null) {
        const exit = once(child, 'exit', { signal: AbortSignal.timeout(2000) });
        child.kill('SIGKILL');
        await exit;
      }
    } finally {
      rmSync(home, { recursive: true, force: true });
    }
  });
  mkdirSync(dir, { mode: 0o700 });
  bridge.listen(endpoint);
  await once(bridge, 'listening');
  if (windows) writeFileSync(join(dir, 'control.pipe'), endpoint);
  child = spawn(process.execPath, [fileURLToPath(new URL('../src/mcp-server.js', import.meta.url)), ...options], {
    env: windows ? { USERPROFILE: home, SystemRoot: process.env.SystemRoot } : { HOME: home }, stdio: ['pipe', 'pipe', 'inherit'],
  });
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
  let sequence = 0;
  function write(message) {
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', ...message }) + '\n');
  }
  function request(method, params) {
    const id = ++sequence;
    write({ id, method, params });
    return id;
  }
  function call(name, args = {}) {
    return request('tools/call', { name, arguments: args });
  }
  async function result(id, cancelledId) {
    for (;;) {
      const line = await lines.next();
      assert.equal(line.done, false, 'MCP server closed stdout');
      const reply = JSON.parse(line.value);
      assert.equal(reply.jsonrpc, '2.0');
      if (cancelledId !== undefined && reply.id === cancelledId) {
        assert.ok(reply.error || reply.result?.isError);
        continue;
      }
      assert.equal(reply.id, id);
      assert.equal(reply.error, undefined);
      return reply.result;
    }
  }
  const init = await result(request('initialize', {
    protocolVersion: '2025-11-25', capabilities: {}, clientInfo: { name: 'test-client', title: 'Local test', version: '1' },
  }));
  assert.equal(init.protocolVersion, '2025-11-25');
  assert.ok(init.capabilities.tools);
  write({ method: 'notifications/initialized' });
  const early = await result(call('request_access', { domain: 'alpha.test' }));
  assert.equal(early.isError, true);
  assert.match(early.content[0].text, /Call tabs first/);
  const tabs = call('tabs');
  const [socket, first] = (await frames.next()).value;
  assert.match(first.id, /^[\da-f]{8}-[\da-f]{4}-4[\da-f]{3}-[89ab][\da-f]{3}-[\da-f]{12}$/i);
  assert.deepEqual(first, { id: first.id, name: 'tabs', args: {}, label: options[1] ?? 'Local test' });
  send(socket, { id: first.id, response: { text: '[]' } });
  assert.deepEqual((await result(tabs)).content, [{ type: 'text', text: '[]' }]);
  async function nextFrame() {
    const [peer, message] = (await frames.next()).value;
    assert.equal(peer, socket, 'Expected the original session');
    return message;
  }
  return { call, request, result, write, nextFrame, socket };
}

test('MCP exposes the local tools and forwards valid arguments with the agent label', { timeout: 10000 }, async t => {
  const { call, request, result, nextFrame, socket } = await startSession(t, '--agent', 'Fixture');
  const { tools } = await result(request('tools/list', {}));
  assert.deepEqual(tools.map(tool => tool.name).sort(), [
    'click', 'close_tab', 'download', 'find', 'hidden', 'history', 'json', 'open', 'press', 'read', 'request_access', 'screenshot', 'scroll', 'select', 'snapshot', 'tabs', 'type', 'upload', 'wait',
  ]);
  for (const [name, args] of [
    ['request_access', { domain: 'alpha.test' }],
    ['snapshot', { tabId: 1, selector: 'form' }],
    ['find', { tabId: 1, role: 'button', name: 'Save' }],
    ['select', { tabId: 1, selector: 'select', value: 'red' }],
    ['wait', { tabId: 1, text: 'Ready', timeoutMs: 10000 }],
    ['wait', { tabId: 1, selector: '#ready', timeoutMs: 0 }],
    ['scroll', { tabId: 1, direction: 'down', pixels: 300 }],
    ['press', { tabId: 1, selector: 'input', key: 'Enter' }],
    ['press', { tabId: 1, key: 'Escape' }],
    ['press', { tabId: 1, key: 'Tab' }],
    ['press', { tabId: 1, key: 'Backspace' }],
    ['press', { tabId: 1, key: 'ArrowDown' }],
    ['upload', { tabId: 1, selector: 'input', files: [import.meta.filename] }],
    ['download', { tabId: 1, selector: 'a' }],
    ['history', { tabId: 1, direction: 'back' }],
    ['type', { tabId: 1, selector: 'input', text: 'a'.repeat(12000) }],
  ]) {
    const id = call(name, args);
    const frame = await nextFrame();
    assert.deepEqual(frame, { id: frame.id, name, args, label: 'Fixture' });
    send(socket, { id: frame.id, response: { text: name } });
    assert.deepEqual((await result(id)).content, [{ type: 'text', text: name }]);
  }
});

test('MCP returns large screenshots as image content and capture errors as text', { timeout: 10000 }, async t => {
  const { call, result, nextFrame, socket } = await startSession(t);
  const id = call('screenshot', { tabId: 7 });
  const frame = await nextFrame();
  assert.equal(frame.name, 'screenshot');
  assert.deepEqual(frame.args, { tabId: 7 });
  const image = Buffer.alloc(1024 * 1024, 73).toString('base64');
  const diagnostics = { active: false, focused: false, detached: true };
  const response = { image, mimeType: 'image/jpeg', diagnostics };
  assert.throws(() => send(socket, { id: frame.id, response }), /limit/);
  send(socket, { id: frame.id, response }, maxReplyBytes);
  const captured = await result(id);
  assert.deepEqual(captured.content, [{ type: 'image', data: image, mimeType: 'image/jpeg' }]);
  assert.deepEqual(captured._meta['hawk/screenshot'], diagnostics);
  const denied = call('screenshot', { tabId: 8 });
  send(socket, { id: (await nextFrame()).id, response: { error: 'Capture denied' } });
  const failure = await result(denied);
  assert.equal(failure.isError, true);
  assert.deepEqual(failure.content, [{ type: 'text', text: 'Capture denied' }]);
});

test('channel handles split and joined frames and rejects invalid lengths before receiving the body', async () => {
  const messages = [];
  const input = new PassThrough();
  receive(input, message => messages.push(message));
  const body = Buffer.from(JSON.stringify({ text: 'é' }));
  const header = Buffer.alloc(4);
  header.writeUInt32LE(body.length);
  input.write(header.subarray(0, 1));
  input.write(Buffer.concat([header.subarray(1), body.subarray(0, 10)]));
  input.end(Buffer.concat([body.subarray(10), header, body]));
  assert.deepEqual(messages, [{ text: 'é' }, { text: 'é' }]);
  for (const [limit, length] of [[undefined, 0], [undefined, maxMessageBytes + 1], [maxReplyBytes, maxReplyBytes + 1]]) {
    const stream = new PassThrough();
    receive(stream, assert.fail, limit);
    const failed = once(stream, 'error');
    header.writeUInt32LE(length);
    stream.write(header);
    assert.equal(stream.destroyed, true);
    assert.match((await failed)[0].message, /Invalid local channel/);
  }
});

test('MCP cancels only the matching request and ignores stale bridge replies', { timeout: 10000 }, async t => {
  const { call, result, write, nextFrame, socket } = await startSession(t);
  const pending = call('wait', { tabId: 1, text: 'Ready' });
  const action = await nextFrame();
  write({ method: 'notifications/cancelled', params: { requestId: pending + 100 } });
  assert.equal((await result(call('tabs'))).isError, true);
  write({ method: 'notifications/cancelled', params: { requestId: pending } });
  assert.deepEqual(await nextFrame(), { event: 'cancel', id: action.id });
  const next = call('read', { tabId: 1 });
  const read = await nextFrame();
  assert.equal(read.name, 'read');
  assert.notEqual(read.id, action.id);
  send(socket, { id: action.id, response: { text: 'late' } });
  send(socket, { id: read.id, response: { text: 'current' } });
  assert.deepEqual((await result(next, pending)).content, [{ type: 'text', text: 'current' }]);
});

test('MCP rejects invalid arguments and oversized frames without losing the session', { timeout: 10000 }, async t => {
  const { call, result, nextFrame, socket } = await startSession(t);
  for (const [name, args] of [
    ['request_access', {}],
    ['request_access', { domain: 'https://alpha.test' }],
    ['request_access', { domain: 'alpha.test/path' }],
    ['request_access', { domain: 'alpha.test:443' }],
    ['request_access', { domain: '*.alpha.test' }],
    ['request_access', { domain: 'alpha.test', session: 'other' }],
    ['find', { tabId: 1 }],
    ['screenshot', {}],
    ['screenshot', { tabId: -1 }],
    ['screenshot', { tabId: 1, selector: 'body' }],
    ['wait', { tabId: 1 }],
    ['wait', { tabId: 1, text: 'Ready', selector: '#ready' }],
    ['wait', { tabId: 1, text: 'Ready', timeoutMs: 10001 }],
    ['scroll', { tabId: 1, direction: 'down', pixels: 0 }],
    ['press', { tabId: 1, key: 'Enter' }],
    ['history', { tabId: 1, direction: 'up' }],
    ...[
      [],
      Array(11).fill(import.meta.filename),
      [import.meta.dirname],
      [import.meta.filename + '.missing'],
      ['package.json'],
      ['\\\\localhost\\c$\\Windows\\win.ini'],
      ['//localhost/c$/Windows/win.ini'],
    ].map(files => ['upload', { tabId: 1, selector: 'input', files }]),
    ['type', { tabId: 1, selector: 'input', text: 'a'.repeat(12001) }],
    ['json', { tabId: 1, index: 0, path: Array(8).fill('a'.repeat(16384)) }],
  ]) {
    assert.equal((await result(call(name, args))).isError, true, name);
  }
  const multibyte = '界'.repeat(16384);
  const oversized = { tabId: 1, selector: multibyte, role: multibyte, name: multibyte };
  assert.ok(Buffer.byteLength(JSON.stringify(oversized)) > maxMessageBytes);
  const rejected = await result(call('find', oversized));
  assert.equal(rejected.isError, true);
  assert.equal(rejected.content[0].text, 'Message limit reached');
  const next = call('snapshot', { tabId: 1 });
  const frame = await nextFrame();
  assert.equal(frame.name, 'snapshot');
  send(socket, { id: frame.id, response: { text: 'still connected' } });
  assert.deepEqual((await result(next)).content, [{ type: 'text', text: 'still connected' }]);
});
