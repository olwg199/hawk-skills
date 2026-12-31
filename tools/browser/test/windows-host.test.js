import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createConnection, createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { installWindowsHost } from '../scripts/windows-host.mjs';
import { receive, send } from '../src/channel.js';

const options = { skip: process.platform !== 'win32', timeout: 20000 };
const root = fileURLToPath(new URL('..', import.meta.url));
const id = 'a'.repeat(32);
const origin = 'chrome-extension://' + id + '/';

function temporaryHome(t) {
  const home = mkdtempSync(join(tmpdir(), 'hawk host '));
  t.after(() => rmSync(home, { recursive: true, force: true, maxRetries: 5 }));
  return home;
}

function reader(stream) {
  const messages = [];
  const waiting = [];
  receive(stream, message => waiting.length ? waiting.shift()(message) : messages.push(message));
  return () => messages.length ? messages.shift() : new Promise(resolve => waiting.push(resolve));
}

function startHost(t, home, command = process.execPath, args = [join(root, 'src/bridge.js'), origin, '--parent-window=0'], extra = {}) {
  const child = spawn(command, args, {
    env: { ...process.env, USERPROFILE: home }, stdio: ['pipe', 'pipe', 'inherit'], ...extra,
  });
  t.after(() => child.stdin.end());
  return { child, next: reader(child.stdout) };
}

async function stop({ child }) {
  const exit = once(child, 'exit');
  child.stdin.end();
  assert.deepEqual(await exit, [0, null]);
}

const pipeFile = home => join(home, '.hawkbrowser', 'control.pipe');

async function exchange(t, home, host) {
  const socket = createConnection(readFileSync(pipeFile(home), 'utf8'));
  t.after(() => socket.destroy());
  await once(socket, 'connect');
  const reply = reader(socket);
  const request = randomUUID();
  send(socket, { id: request, name: 'tabs', args: {}, label: 'Test' });
  const { session, ...forwarded } = await host.next();
  assert.deepEqual(forwarded, { id: request, name: 'tabs', args: {}, label: 'Test' });
  send(host.child.stdin, { session, id: request, response: { text: '[]' } });
  assert.deepEqual(await reply(), { id: request, response: { text: '[]' } });
}

test('the host relays messages, keeps a second host out and removes its pipe record on exit', options, async t => {
  const home = temporaryHome(t);
  const host = startHost(t, home);
  assert.deepEqual(await host.next(), { event: 'ready' });
  const recorded = readFileSync(pipeFile(home), 'utf8');
  const second = startHost(t, home);
  assert.deepEqual(await once(second.child, 'exit'), [1, null]);
  assert.equal(readFileSync(pipeFile(home), 'utf8'), recorded);
  assert.equal((await host.next()).event, 'leave');
  await exchange(t, home, host);
  await stop(host);
  assert.equal(existsSync(pipeFile(home)), false);
});

test('the host replaces a record left by a crash or damaged on disk', options, async t => {
  for (const left of ['\\\\.\\pipe\\hawkbrowser-' + randomUUID(), 'damaged']) {
    const home = temporaryHome(t);
    mkdirSync(join(home, '.hawkbrowser'));
    writeFileSync(pipeFile(home), left);
    const host = startHost(t, home);
    assert.deepEqual(await host.next(), { event: 'ready' });
    assert.notEqual(readFileSync(pipeFile(home), 'utf8'), left);
    await exchange(t, home, host);
    await stop(host);
  }
});

test('a client without a valid pipe record asks to start the extension and never connects elsewhere', options, async t => {
  const home = temporaryHome(t);
  const foreign = '\\\\.\\pipe\\other-' + randomUUID();
  let connections = 0;
  const server = createServer(socket => { connections++; socket.destroy(); });
  t.after(() => server.close());
  server.listen(foreign);
  await once(server, 'listening');
  const script = 'import { request } from ' + JSON.stringify(new URL('../src/rpc.js', import.meta.url).href) +
    "; console.log(JSON.stringify(await request('tabs', {})));";
  mkdirSync(join(home, '.hawkbrowser'));
  for (const record of [undefined, foreign]) {
    if (record) writeFileSync(pipeFile(home), record);
    const client = spawn(process.execPath, ['--input-type=module', '-e', script], {
      env: { ...process.env, USERPROFILE: home }, stdio: ['ignore', 'pipe', 'inherit'],
    });
    const [output] = await once(client.stdout, 'data');
    assert.deepEqual(JSON.parse(output), { error: 'Start the local extension first.' });
    await once(client, 'exit');
  }
  assert.equal(connections, 0);
});

const reg = (...args) =>
  spawnSync(join(process.env.SystemRoot, 'System32', 'reg.exe'), args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });

function temporaryInstall(t) {
  const runtime = temporaryHome(t);
  const key = 'HKCU\\Software\\HawkBrowserTest-' + randomUUID();
  t.after(() => reg('delete', key, '/f'));
  return { id, runtime, key, node: process.execPath };
}

const launcherOf = install => join(install.runtime, 'native-host.cmd');
const manifestOf = install => join(install.runtime, 'local.hawkbrowser.json');

test('registration points Chrome to a launcher that starts the host and can be repeated', options, async t => {
  const install = temporaryInstall(t);
  for (const folder of ['src', 'extension']) cpSync(join(root, folder), join(install.runtime, folder), { recursive: true });
  cpSync(join(root, 'package.json'), join(install.runtime, 'package.json'));
  installWindowsHost(install);
  installWindowsHost(install);
  assert.ok(reg('query', install.key, '/ve').stdout.includes(manifestOf(install)));
  const manifest = JSON.parse(readFileSync(manifestOf(install), 'utf8'));
  assert.deepEqual(manifest, {
    name: 'local.hawkbrowser', description: 'HawkBrowser', path: launcherOf(install), type: 'stdio', allowed_origins: [origin],
  });
  const home = temporaryHome(t);
  const host = startHost(t, home, 'cmd.exe', ['/d', '/s', '/c', `""${manifest.path}" ${origin} --parent-window=0"`],
    { windowsVerbatimArguments: true });
  assert.deepEqual(await host.next(), { event: 'ready' });
  await exchange(t, home, host);
  await stop(host);
});

test('registration leaves a different registry value alone and creates no files', options, t => {
  const install = temporaryInstall(t);
  reg('add', install.key, '/ve', '/t', 'REG_SZ', '/d', 'C:\\other.json', '/f');
  assert.throws(() => installWindowsHost(install), /registry value differs/);
  assert.ok(reg('query', install.key, '/ve').stdout.includes('C:\\other.json'));
  assert.equal(existsSync(launcherOf(install)), false);
  assert.equal(existsSync(manifestOf(install)), false);
});

test('registration leaves a different file alone and registers nothing', options, t => {
  const install = temporaryInstall(t);
  writeFileSync(manifestOf(install), 'other');
  assert.throws(() => installWindowsHost(install), /file differs/);
  assert.equal(readFileSync(manifestOf(install), 'utf8'), 'other');
  assert.equal(existsSync(launcherOf(install)), false);
  assert.equal(reg('query', install.key).status, 1);
});

test('a failed registry write removes the created files', options, t => {
  const install = { ...temporaryInstall(t), key: 'HKXX\\Software\\HawkBrowserTest' };
  assert.throws(() => installWindowsHost(install), /Could not write the registry key/);
  assert.equal(existsSync(launcherOf(install)), false);
  assert.equal(existsSync(manifestOf(install)), false);
});

test('registration rejects a Node.js path that the launcher cannot store', options, t => {
  const install = temporaryInstall(t);
  assert.throws(() => installWindowsHost({ ...install, node: 'C:\\Инструменты\\node.exe' }), /ASCII/);
  assert.equal(existsSync(launcherOf(install)), false);
});
