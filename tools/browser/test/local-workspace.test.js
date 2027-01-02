import test from 'node:test';
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setImmediate as nextTurn } from 'node:timers/promises';
import { idleDetachMs, useTabGroups } from '../extension/workspace.js';
import { createJournal, startRequest } from '../src/journal.js';

function eventJournal(t) {
  const dir = mkdtempSync(join(tmpdir(), 'hawk-workspace-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const path = join(dir, 'events.jsonl');
  return { journal: createJournal(path), rows: () => readFileSync(path, 'utf8').trim().split('\n').map(JSON.parse) };
}

function event() {
  const listeners = [];
  return {
    addListener(listener) { listeners.push(listener); },
    removeListener(listener) { listeners.splice(listeners.indexOf(listener), 1); },
    emit(...args) { return listeners.map(listener => listener(...args)).at(-1); }
  };
}

async function fixture(t, storage = {}, manualClock = false, grants = new Set(['https://*/*'])) {
  const tabs = new Map();
  let nextTabId = 100;
  const groups = new Map();
  const windows = [];
  const replies = new Map();
  const createPort = () => ({
    onMessage: event(), onDisconnect: event(), disconnect() {},
    postMessage({ id, response }) { replies.set(id, response); }
  });
  let port;
  const runtime = {
    onStartup: event(), onInstalled: event(), onMessage: event(),
    getURL: file => 'chrome-extension://local/' + file,
    getPlatformInfo: async () => ({ os: 'mac' }),
    connectNative: () => (port = createPort())
  };
  let now = 10000;
  t.mock.method(Date, 'now', () => now);
  t.mock.method(performance, 'now', () => now);
  const advance = ms => { now += ms; };
  if (manualClock) t.mock.timers.enable({ apis: ['setTimeout'] });
  else {
    const timers = new Map();
    let nextTimer = 1;
    t.mock.method(globalThis, 'setTimeout', (callback, ms) => {
      const id = nextTimer++;
      timers.set(id, callback);
      if (ms === idleDetachMs) return id;
      advance(ms);
      queueMicrotask(() => {
        if (timers.delete(id)) callback();
      });
      return id;
    });
    t.mock.method(globalThis, 'clearTimeout', id => { timers.delete(id); });
  }
  const permissions = {
    onRemoved: event(),
    async request({ origins }) { grants.add(origins[0]); return true; },
    async getAll() { return { origins: [...grants] }; },
    async contains({ origins }) { return grants.has('https://*/*') || grants.has(origins[0]); },
    async remove({ origins }) {
      for (const origin of origins) grants.delete(origin);
      permissions.onRemoved.emit({ origins });
    }
  };
  const downloads = new Map();
  const chrome = {
    runtime, permissions,
    extension: { async isAllowedFileSchemeAccess() { return true; } },
    downloads: {
      onCreated: event(),
      async search({ id }) { return downloads.has(id) ? [downloads.get(id)] : []; },
      async download({ url }) {
        const item = { id: 900, url, byExtensionId: 'local', state: 'complete', danger: 'safe', filename: 'C:\\Downloads\\linked', bytesReceived: 9 };
        downloads.set(item.id, item);
        return item.id;
      }
    },
    debugger: {
      onDetach: event(),
      onEvent: event(),
      attached: new Set(),
      async attach({ tabId }) {
        if (this.attached.has(tabId)) throw Error('Another debugger is already attached');
        this.attached.add(tabId);
      },
      async detach({ tabId }) {
        if (!this.attached.delete(tabId)) throw Error('Debugger is not attached');
      },
      async sendCommand({ tabId }, command, params) {
        assert.ok(this.attached.has(tabId));
        if (command === 'Page.getFrameTree') return { frameTree: { frame: { id: 'main' } } };
        if (command !== 'Page.captureScreenshot') return {};
        assert.equal(params.format, 'jpeg');
        assert.equal(params.fromSurface, true);
        assert.equal(params.captureBeyondViewport, false);
        return { data: 'AAAA' };
      }
    },
    storage: { local: {
      async get(key) { return structuredClone(key === null ? storage : { [key]: storage[key] }); },
      async set(data) { Object.assign(storage, structuredClone(data)); },
      async remove(key) { delete storage[key]; }
    } },
    windows: {
      onRemoved: event(), onFocusChanged: event(),
      async get(id) { return windows.find(win => win.id === id); },
      async create(options) {
        const win = { id: windows.length + 10, ...options };
        win.tabs = [await chrome.tabs.create({ windowId: win.id, url: options.url, active: true })];
        windows.push(win);
        return win;
      }
    },
    tabs: {
      onRemoved: event(), onUpdated: event(), onReplaced: event(), onDetached: event(), onActivated: event(),
      async create(options) {
        const tab = { id: nextTabId++, groupId: -1, status: 'complete', title: 'Example', ...options };
        tabs.set(tab.id, tab);
        return chrome.tabs.update(tab.id, options);
      },
      async group({ tabIds, groupId = groups.size + 1 }) {
        if (!groups.has(groupId)) groups.set(groupId, {});
        for (const id of tabIds) tabs.get(id).groupId = groupId;
        return groupId;
      },
      async get(id) { return tabs.get(id); },
      async query({ windowId, groupId, active }) {
        return [...tabs.values()]
          .filter(tab => (active === undefined || active === tab.active) && (windowId === undefined || tab.windowId === windowId) &&
            (groupId === undefined || tab.groupId === groupId))
          .map(tab => ({ ...tab }));
      },
      async update(id, props) {
        const tab = tabs.get(id);
        if (props.active) {
          chrome.tabs.onActivated.emit({ windowId: tab.windowId, tabId: id });
          for (const other of tabs.values()) if (other.windowId === tab.windowId) other.active = false;
        }
        return Object.assign(tab, props);
      },
      async remove(id) {
        tabs.delete(id);
        chrome.tabs.onRemoved.emit(id);
      }
    },
    tabGroups: {
      TAB_GROUP_ID_NONE: -1,
      onRemoved: event(),
      async update(id, data) { groups.set(id, data); }
    },
    scripting: {
      async executeScript({ args, target }) {
        const tab = tabs.get(target.tabId);
        if (tab.status !== 'complete' || tab.pendingUrl) return [{ result: { error: 'Page is loading.' } }];
        if (new URL(tab.url).origin !== args[2]) return [{ result: { error: 'Wrong site' } }];
        if (['hidden', 'json'].includes(args[0])) {
          if (!args[3]) return [{ documentId: 'original', result: { ready: true } }];
          if (target.documentIds?.[0] !== 'original') return [];
          return [{ result: { text: 'approved data' } }];
        }
        if (args[0] === 'click') advance(1800);
        if (args[0] === 'snapshot') return [{ result: { text: '[]' } }];
        if (args[0] === 'wait') return [{ result: { text: 'Found' } }];
        if (args[0] === 'read') return [{ result: { text: 'ok', url: tab.url, title: tab.title } }];
        return [{ result: { text: 'ok' } }];
      }
    }
  };
  globalThis.chrome = chrome;
  t.after(() => { delete globalThis.chrome; });
  await import('../extension/background.js?fixture=' + randomUUID());
  const panel = (action, data = {}) => new Promise(resolve =>
    runtime.onMessage.emit({ action, ...data }, { url: runtime.getURL('popup.html') }, resolve));
  const call = async (session, name, args = {}, id = randomUUID()) => {
    await port.onMessage.emit({ session, label: session, name, args, id });
    return replies.get(id);
  };
  const open = async (session, url) => JSON.parse((await call(session, 'open', { url })).text).tabId;
  if (manualClock) runtime.onStartup.emit();
  else await panel('start');
  assert.equal((await panel('refresh')).status, 'Connecting');
  await port.onMessage.emit({ event: 'ready' });
  return { open, call, chrome, panel, tabs, groups, windows, downloads, advance, get port() { return port; } };
}

test('cleanup after an error bypasses the action delay and verifies ownership', async t => {
  const { open, call, tabs } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  assert.ok((await call('A', 'click', { tabId, selector: 'button' })).error);
  assert.ok((await call('B', 'close_tab', { tabId })).error);
  assert.ok(tabs.has(tabId));
  assert.equal((await call('A', 'close_tab', { tabId })).text, 'Tab closed');
  assert.equal(tabs.has(tabId), false);
  assert.equal((await call('A', 'tabs')).text, '[]');
});

for (const action of ['close_tab', 'leave']) {
  test(action + ' accepts only the owned beforeunload and waits for removal', async t => {
    const { chrome, call, open, tabs, port } = await fixture(t);
    const tabId = await open('A', 'https://alpha.test');
    const other = await open('B', 'https://beta.test');
    const remove = chrome.tabs.remove;
    const get = chrome.tabs.get;
    chrome.tabs.get = async id => {
      if (!tabs.has(id)) throw Error('No tab with id: ' + id + '.');
      return get(id);
    };
    const accepted = [];
    let enabled = false;
    chrome.debugger.sendCommand = async ({ tabId: id }, command, params) => {
      if (command === 'Page.enable') enabled = true;
      if (command === 'Page.handleJavaScriptDialog' && params.accept) {
        accepted.push(id);
        setTimeout(() => remove(id), 50);
      }
    };
    chrome.tabs.remove = async id => {
      if (!enabled) return;
      const dialog = 'Page.javascriptDialogOpening';
      chrome.debugger.onEvent.emit({ tabId: other }, dialog, { type: 'beforeunload' });
      chrome.debugger.onEvent.emit({ tabId: id }, dialog, { type: 'beforeunload' });
      return new Promise(() => {});
    };
    if (action === 'leave') {
      let report;
      port.postMessage = message => { report = message; };
      await port.onMessage.emit({ event: 'leave', session: 'A' });
      assert.equal(report.result, 'closed');
    } else {
      assert.equal((await call('A', action, { tabId })).text, 'Tab closed');
    }
    assert.deepEqual(accepted, [tabId]);
    assert.equal(tabs.has(tabId), false);
    assert.ok(tabs.has(other));
    assert.equal(chrome.debugger.attached.size, 0);
  });
}

test('take back during cleanup revokes permission to accept beforeunload', async t => {
  const { chrome, open, tabs, port, panel } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  let report;
  port.postMessage = message => { report = message; };
  const remove = chrome.tabs.remove;
  chrome.debugger.sendCommand = async (_, command, params) => {
    if (command === 'Page.handleJavaScriptDialog' && params.accept) await remove(tabId);
  };
  chrome.tabs.remove = async () => {
    chrome.debugger.onEvent.emit({ tabId }, 'Page.javascriptDialogOpening', { type: 'beforeunload' });
    await panel('release', { tabId });
  };
  await port.onMessage.emit({ event: 'leave', session: 'A' });
  assert.ok(tabs.has(tabId));
  assert.equal(report.result, 'skipped');
  assert.equal(chrome.debugger.attached.size, 0);
});

test('an unexpected lookup error does not prove removal', async t => {
  const { chrome, call, open, tabs } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  const get = chrome.tabs.get;
  chrome.tabs.remove = async () => {
    chrome.tabs.get = async () => { throw Error('Chrome unavailable'); };
  };
  assert.ok((await call('A', 'close_tab', { tabId })).error);
  chrome.tabs.get = get;
  assert.ok(tabs.has(tabId));
  assert.deepEqual(JSON.parse((await call('A', 'tabs')).text).map(tab => tab.tabId), [tabId]);
});

test('an unresponsive debugger prevents removal and is detached', { timeout: 2000 }, async t => {
  const { chrome, call, open, tabs } = await fixture(t, {}, true);
  const tabId = await open('A', 'https://alpha.test');
  chrome.debugger.sendCommand = () => new Promise(() => {});
  const pending = call('A', 'close_tab', { tabId });
  await nextTurn();
  t.mock.timers.tick(3000);
  assert.ok((await pending).error);
  assert.ok(tabs.has(tabId));
  assert.equal(chrome.debugger.attached.size, 0);
});

test('an ignored removal keeps the tab available for retry and fails cleanup', async t => {
  const { chrome, call, open, tabs, port } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  chrome.tabs.remove = async () => {};
  assert.ok((await call('A', 'close_tab', { tabId })).error);
  assert.deepEqual(JSON.parse((await call('A', 'tabs')).text).map(tab => tab.tabId), [tabId]);
  let report;
  port.postMessage = message => { report = message; };
  await port.onMessage.emit({ event: 'leave', session: 'A' });
  assert.equal(report.result, 'failed');
  assert.ok(tabs.has(tabId));
  assert.equal(chrome.debugger.attached.size, 0);
});

for (const change of ['release', 'pin', 'navigate', 'confirm', 'another tab', 'child target', 'dialog dismissal']) {
  test('does not accept a dialog after ' + change, async t => {
    const { chrome, call, open, tabs, panel } = await fixture(t);
    const tabId = await open('A', 'https://alpha.test');
    let accepted = false;
    chrome.debugger.sendCommand = async (_, command, params) => {
      if (command === 'Page.handleJavaScriptDialog') accepted = params.accept;
    };
    chrome.tabs.remove = async () => {
      const type = change === 'confirm' ? 'confirm' : 'beforeunload';
      const source = { tabId: change === 'another tab' ? tabId + 1 : tabId };
      if (change === 'child target') source.sessionId = 'child';
      chrome.debugger.onEvent.emit(source, 'Page.javascriptDialogOpening', { type });
      if (change === 'dialog dismissal') chrome.debugger.onEvent.emit(source, 'Page.javascriptDialogClosed', {});
      if (change === 'release') await panel('release', { tabId });
      if (change === 'pin') tabs.get(tabId).pinned = true;
      if (change === 'navigate') tabs.get(tabId).url += '/next';
    };
    assert.ok((await call('A', 'close_tab', { tabId })).error);
    assert.equal(accepted, false);
    assert.ok(tabs.has(tabId));
    assert.equal(chrome.debugger.attached.size, 0);
  });
}

test('leaving closes only owned stable tabs and reports individual failures', async t => {
  const { open, advance, tabs, panel, port, chrome } = await fixture(t);
  const ids = [];
  for (const path of ['failed', 'done', 'released', 'pinned', 'pending', 'moved', 'changed']) {
    ids.push(await open('A', 'https://alpha.test/' + path));
    advance(1000);
  }
  const [failed, done, released, pinned, pending, moved, changed] = ids;
  const other = await open('B', 'https://alpha.test');
  await panel('release', { tabId: released });
  tabs.get(pinned).pinned = true;
  tabs.get(pending).pendingUrl = 'https://beta.test';
  tabs.get(moved).windowId++;
  tabs.get(changed).url = 'https://beta.test';
  const remove = chrome.tabs.remove;
  chrome.tabs.remove = id => {
    if (id === failed) throw Error('Tab unavailable');
    return remove(id);
  };
  const results = new Map();
  port.postMessage = message => results.set(message.tabId, message.result);
  await port.onMessage.emit({ event: 'leave', session: 'A' });
  assert.equal(tabs.has(done), false);
  assert.equal(results.get(done), 'closed');
  assert.equal(results.get(failed), 'failed');
  for (const id of [pinned, pending, moved, changed]) assert.equal(results.get(id), 'skipped');
  for (const id of [failed, released, pinned, pending, moved, changed, other]) assert.ok(tabs.has(id));
});

test('screenshots target only the session tab without activating it or focusing the window', async t => {
  const { chrome, windows, tabs, call, open } = await fixture(t);
  const first = await open('A', 'https://alpha.test');
  const second = await open('B', 'https://beta.test');
  const image = 'AAAA'.repeat(50000);
  const commands = [];
  chrome.tabs.onActivated.addListener(event => commands.push(event));
  const send = chrome.debugger.sendCommand.bind(chrome.debugger);
  chrome.debugger.sendCommand = async (target, command, params) => {
    const reply = await send(target, command, params);
    assert.ok(chrome.debugger.attached.has(target.tabId));
    return target.tabId === second ? { data: image } : reply;
  };
  const [b, a] = await Promise.all([call('B', 'screenshot', { tabId: second }), call('A', 'screenshot', { tabId: first })]);
  assert.equal(b.error, undefined);
  assert.equal(b.image?.length, image.length);
  assert.equal(b.mimeType, 'image/jpeg');
  assert.deepEqual(b.diagnostics, { active: false, focused: false, detached: false });
  assert.deepEqual(b.audit, { domain: 'beta.test', stage: 'complete', fullPage: false, ...b.diagnostics });
  assert.equal(a.image, 'AAAA');
  assert.deepEqual(commands, []);
  assert.ok(tabs.get(first).active);
  assert.equal(windows[0].focused, false);
  assert.equal(chrome.debugger.attached.has(first), true);
  assert.equal(chrome.debugger.attached.has(second), true);
});

test('a reload discards the old frame and retries once after the same page settles', async t => {
  const { open, call, chrome, tabs } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  const tab = tabs.get(tabId);
  const send = chrome.debugger.sendCommand;
  chrome.debugger.sendCommand = async () => {
    chrome.debugger.sendCommand = send;
    tab.status = 'loading';
    chrome.tabs.onUpdated.emit(tabId, { status: 'loading' }, tab);
    queueMicrotask(() => { tab.status = 'complete'; });
    return { data: 'stale' };
  };
  const reply = await call('A', 'screenshot', { tabId });
  assert.equal(reply.image, 'AAAA');
  assert.equal(reply.audit.retried, true);
  assert.equal(reply.audit.detached, false);
  assert.equal(chrome.debugger.attached.has(tabId), true);
});

for (const reloads of [1, 2]) {
  test('initial navigation followed by ' + reloads + ' reloads allows exactly one screenshot retry', async t => {
    const { open, call, chrome, tabs, advance } = await fixture(t);
    const url = 'https://alpha.test/slow';
    const tabId = await open('A', url);
    advance(1000);
    const tab = tabs.get(tabId);
    Object.assign(tab, { url: 'about:blank', pendingUrl: url, status: 'loading' });
    const start = performance.now();
    const get = chrome.tabs.get;
    chrome.tabs.get = async id => {
      if (tab.pendingUrl && performance.now() > start) {
        delete tab.pendingUrl;
        Object.assign(tab, { url, status: 'complete' });
      }
      return get(id);
    };
    let frames = 0;
    const send = chrome.debugger.sendCommand.bind(chrome.debugger);
    chrome.debugger.sendCommand = async (target, command, params) => {
      if (command !== 'Page.captureScreenshot') return send(target, command, params);
      frames++;
      if (frames > reloads) return { data: 'AAAA' };
      tab.status = 'loading';
      chrome.tabs.onUpdated.emit(tabId, { status: 'loading' }, tab);
      queueMicrotask(() => { tab.status = 'complete'; });
      return { data: 'stale' };
    };
    const reply = await call('A', 'screenshot', { tabId });
    assert.equal(frames, 2);
    assert.equal(reply.audit.retried, true);
    if (reloads === 1) {
      assert.equal(reply.image, 'AAAA');
      assert.equal(chrome.debugger.attached.has(tabId), true);
    } else {
      assert.equal(reply.image, undefined);
      assert.match(reply.error, /page loading/);
      assert.equal(chrome.debugger.attached.size, 0);
    }
  });
}

for (const outcome of ['complete', 'redirect', 'revoked', 'timeout']) {
  test('waiting for an initially loading screenshot target: ' + outcome, async t => {
    const { open, call, chrome, tabs, advance } = await fixture(t);
    const tabId = await open('A', 'https://alpha.test/a');
    advance(1000);
    const tab = tabs.get(tabId);
    tab.status = 'loading';
    const get = chrome.tabs.get;
    const start = performance.now();
    chrome.tabs.get = async id => {
      if (performance.now() > start && outcome !== 'timeout') {
        tab.status = 'complete';
        if (outcome === 'redirect') tab.url = 'https://alpha.test/b';
        if (outcome === 'revoked') chrome.permissions.contains = async () => false;
      }
      return get(id);
    };
    const reply = await call('A', 'screenshot', { tabId });
    if (outcome === 'complete') {
      assert.equal(reply.image, 'AAAA');
      assert.ok(performance.now() - start >= 500);
      assert.equal(chrome.debugger.attached.has(tabId), true);
    } else {
      assert.equal(reply.image, undefined);
      assert.match(reply.error, { redirect: /URL changed/, revoked: /access ended/, timeout: /did not settle/ }[outcome]);
      assert.equal(chrome.debugger.attached.size, 0);
    }
  });
}

test('a timed out capture detaches before the next screenshot', { timeout: 2000 }, async t => {
  const { chrome, call, open } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  const controller = new AbortController();
  const timeout = t.mock.method(AbortSignal, 'timeout', () => controller.signal);
  const send = chrome.debugger.sendCommand;
  chrome.debugger.sendCommand = () => {
    controller.abort();
    return new Promise(() => {});
  };
  const failure = await call('A', 'screenshot', { tabId });
  assert.match(failure.error, /timed out/);
  assert.equal(failure.audit.stage, 'Page.enable');
  assert.equal(failure.audit.interruption, 'timeout');
  assert.equal(failure.audit.detached, true);
  assert.equal(chrome.debugger.attached.size, 0);
  chrome.debugger.sendCommand = send;
  timeout.mock.restore();
  assert.equal((await call('A', 'screenshot', { tabId })).image, 'AAAA');
  assert.equal(chrome.debugger.attached.has(tabId), true);
});

test('failed attach leaves an existing debugger alone', async t => {
  const { chrome, call, open } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  chrome.debugger.attached.add(tabId);
  assert.match((await call('A', 'screenshot', { tabId })).error, /already attached/);
  assert.ok(chrome.debugger.attached.has(tabId));
});

test('a transient detach error during an interrupted capture triggers cleanup and discards the screenshot', async t => {
  const { chrome, tabs, call, open } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  const send = chrome.debugger.sendCommand.bind(chrome.debugger);
  chrome.debugger.sendCommand = async (target, command, params) => {
    if (command === 'Page.captureScreenshot') {
      tabs.get(tabId).pendingUrl = 'https://gamma.test';
    }
    return send(target, command, params);
  };
  const detach = chrome.debugger.detach;
  chrome.debugger.detach = async target => {
    chrome.debugger.detach = detach;
    throw Error('Unavailable');
  };
  assert.ok((await call('A', 'screenshot', { tabId })).error);
  assert.equal(chrome.debugger.attached.size, 0);
});

for (const scenario of ['focused', 'minimized', 'focus change', 'tab switch']) {
  test('screenshot keeps its target during ' + scenario, async t => {
    const { chrome, windows, call, open } = await fixture(t);
    const tabId = await open('A', 'https://alpha.test');
    const other = await open('B', 'https://beta.test');
    const win = windows[0];
    win.focused = scenario === 'focused';
    if (scenario === 'minimized') win.state = 'minimized';
    const get = chrome.tabs.get.bind(chrome.tabs);
    chrome.tabs.get = async id => ({ ...await get(id) });
    const send = chrome.debugger.sendCommand.bind(chrome.debugger);
    chrome.debugger.sendCommand = async (target, command, params) => {
      assert.equal(target.tabId, tabId);
      if (command === 'Page.captureScreenshot') {
        if (scenario === 'focus change') {
          win.focused = true;
          chrome.windows.onFocusChanged.emit(win.id);
        }
        if (scenario === 'tab switch') await chrome.tabs.update(other, { active: true });
      }
      return send(target, command, params);
    };
    const result = await call('A', 'screenshot', { tabId });
    assert.equal(result.image, 'AAAA');
    assert.deepEqual(result.diagnostics, { active: scenario !== 'tab switch', focused: win.focused, detached: false });
    assert.equal(chrome.debugger.attached.has(tabId), true);
  });
}

test('screenshots refuse a foreign tab, an incognito window and a revoked grant before attach', async t => {
  const { chrome, windows, call, open } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  let attached = false;
  chrome.debugger.attach = async () => { attached = true; };
  assert.ok((await call('B', 'screenshot', { tabId })).error);
  windows[0].incognito = true;
  assert.ok((await call('A', 'screenshot', { tabId })).error);
  windows[0].incognito = false;
  chrome.permissions.onRemoved.emit({ origins: ['https://*/*'] });
  assert.ok((await call('A', 'screenshot', { tabId })).error);
  assert.equal(attached, false);
});

for (const interruption of ['release', 'capture error', 'navigation', 'pending URL',
  'cancel', 'stop', 'block', 'disconnect', 'detach']) {
  test('screenshot discarded and debugger detached after ' + interruption, { timeout: 2000 }, async t => {
    const { chrome, tabs, call, open, panel, port } = await fixture(t);
    const first = await open('A', 'https://alpha.test');
    const tabId = await open('B', 'https://beta.test');
    let started = false;
    const send = chrome.debugger.sendCommand;
    chrome.debugger.sendCommand = async () => {
      started = true;
      if (interruption === 'release') await panel('release', { tabId });
      if (interruption === 'capture error') throw Error('Access denied: https://beta.test/private');
      if (interruption === 'pending URL') {
        tabs.get(tabId).pendingUrl = 'https://gamma.test';
        return { data: 'AAAA' };
      }
      if (interruption === 'navigation') chrome.tabs.onUpdated.emit(tabId, { status: 'loading' }, tabs.get(tabId));
      if (interruption === 'block') await panel('block', { origin: 'https://beta.test' });
      if (interruption === 'stop') await panel('stop');
      if (interruption === 'cancel') port.onMessage.emit({ session: 'B', event: 'cancel', id: 'shot' });
      if (interruption === 'disconnect') {
        chrome.debugger.sendCommand = send;
        port.onDisconnect.emit();
      }
      if (interruption === 'detach') {
        chrome.debugger.attached.delete(tabId);
        chrome.debugger.onDetach.emit({ tabId }, 'canceled_by_user');
      }
      return new Promise(() => {});
    };
    const reply = await call('B', 'screenshot', { tabId }, 'shot');
    if (interruption === 'disconnect') await nextTurn();
    assert.ok(started);
    assert.equal(chrome.debugger.attached.size, 0);
    if (['stop', 'cancel', 'disconnect'].includes(interruption)) assert.equal(reply, undefined);
    else assert.ok(reply.error);
    if (interruption === 'navigation') {
      assert.equal(reply.audit.retried, true);
      assert.match(reply.error, /page loading/);
    }
    if (interruption === 'detach') assert.match(reply.error, /debugger disconnected/);
    if (interruption === 'capture error') {
      assert.match(reply.error, /capture.*access denied/);
      assert.doesNotMatch(reply.error, /beta|private/);
    }
    assert.equal(reply?.image, undefined);
    if (interruption === 'disconnect') assert.equal(tabs.has(first), false);
    else assert.ok(tabs.get(first).active);
  });
}

test('a full-page screenshot covers the page down to the height cap', async t => {
  const { chrome, call, open } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  let height = 3000;
  let clip;
  chrome.debugger.sendCommand = async (target, command, params) => {
    if (command === 'Page.getLayoutMetrics') return { cssContentSize: { width: 1200, height } };
    if (command === 'Page.captureScreenshot') ({ clip } = params);
    return { data: 'AAAA' };
  };
  assert.equal((await call('A', 'screenshot', { tabId, fullPage: true })).image, 'AAAA');
  assert.deepEqual(clip, { x: 0, y: 0, width: 1200, height: 3000, scale: 1 });
  height = 50000;
  await call('A', 'screenshot', { tabId, fullPage: true });
  assert.equal(clip.height, 8000);
  await call('A', 'screenshot', { tabId });
  assert.equal(clip, undefined);
});

async function clickFixture(t, onClick) {
  const client = await fixture(t);
  const { chrome } = client;
  const tabId = await client.open('A', 'https://alpha.test');
  client.advance(2000);
  chrome.scripting.executeScript = async ({ args }) => {
    if (args[0] === 'verifyClick') return [{ result: { ok: true } }];
    if (args[0] === 'cleanupUpload') return [{ result: { ok: true } }];
    const custom = await onClick(client, tabId, args[0]);
    if (custom !== undefined) return [{ result: custom }];
    return [{ result: { cdp: 'click', x: 80, y: 120, token: 'tok' } }];
  };
  const attached = [];
  const cdpCalls = [];
  const send = chrome.debugger.sendCommand.bind(chrome.debugger);
  chrome.debugger.sendCommand = async (target, command, params) => {
    cdpCalls.push({ command, params });
    if (command === 'DOM.setFileInputFiles') attached.push(params);
    return send(target, command, params);
  };
  return { ...client, tabId, attached, cdpCalls };
}

function uploadFixture(t, chooser) {
  return clickFixture(t, ({ chrome }, tabId) => {
    const prev = chrome.debugger.sendCommand;
    chrome.debugger.sendCommand = async (target, command, params) => {
      const reply = await prev(target, command, params);
      if (command === 'Input.dispatchMouseEvent' && params.type === 'mouseReleased') {
        assert.ok(chrome.debugger.attached.has(tabId));
        if (chooser) chrome.debugger.onEvent.emit({ tabId }, 'Page.fileChooserOpened', { frameId: 'main', backendNodeId: 7, ...chooser });
      }
      return reply;
    };
  });
}

test('upload attaches every file to the picker opened by CDP click without Runtime.evaluate', async t => {
  const { chrome, call, tabId, attached, cdpCalls } = await uploadFixture(t, { mode: 'selectMultiple' });
  const files = ['C:\\media\\one.mp4', 'C:\\media\\two.mp4'];
  const reply = await call('A', 'upload', { tabId, selector: '#pick', files });
  assert.match(reply.text, /attached: 2/);
  assert.deepEqual(attached, [{ files, backendNodeId: 7 }]);
  assert.equal(cdpCalls.some(entry => entry.command.startsWith('Runtime.')), false);
  assert.equal(chrome.debugger.attached.has(tabId), true);
});

test('upload attaches files directly to a hidden input via DOM.getDocument piercing Shadow DOM', async t => {
  const { chrome, call, tabId, attached, cdpCalls } = await clickFixture(t, (client, id, cmd) => {
    if (cmd === 'upload') return { cdp: 'uploadInput', token: 'tok-file', multiple: true };
  });
  const prev = chrome.debugger.sendCommand;
  chrome.debugger.sendCommand = async (target, command, params) => {
    if (command === 'DOM.getDocument') {
      return {
        root: {
          shadowRoots: [{
            children: [{ backendNodeId: 42, attributes: ['type', 'file', 'data-hawk-upload', 'tok-file'] }]
          }]
        }
      };
    }
    return prev(target, command, params);
  };
  const files = ['C:\\media\\one.mp4', 'C:\\media\\two.mp4'];
  const reply = await call('A', 'upload', { tabId, selector: 'input[type="file"]', files });
  assert.match(reply.text, /attached: 2/);
  assert.deepEqual(attached, [{ files, backendNodeId: 42 }]);
  assert.equal(cdpCalls.some(entry => entry.command.startsWith('Runtime.')), false);
  assert.equal(chrome.debugger.attached.has(tabId), true);
});

for (const [reason, chooser, files] of [
  ['two files for a single-file field', { mode: 'selectSingle' }, ['C:\\a', 'C:\\b']],
  ['no picker', undefined, ['C:\\a']],
  ['a picker without a file field', { mode: 'selectSingle', backendNodeId: undefined }, ['C:\\a']],
  ['a picker in an embedded cross-origin frame', { mode: 'selectSingle', frameId: 'embedded' }, ['C:\\a']],
]) {
  test('upload attaches nothing for ' + reason, async t => {
    const { chrome, call, tabId, attached } = await uploadFixture(t, chooser);
    assert.ok((await call('A', 'upload', { tabId, selector: '#pick', files })).error);
    assert.deepEqual(attached, []);
    assert.equal(chrome.debugger.attached.size, 0);
  });
}

test('upload accepts a picker inside a same-origin iframe', async t => {
  const { chrome, call, tabId, attached } = await uploadFixture(t, { mode: 'selectSingle', frameId: 'child-same' });
  const prev = chrome.debugger.sendCommand;
  chrome.debugger.sendCommand = async (target, command, params) => {
    if (command === 'Page.getFrameTree') {
      return {
        frameTree: {
          frame: { id: 'main', securityOrigin: 'https://alpha.test' },
          childFrames: [{ frame: { id: 'child-same', securityOrigin: 'https://alpha.test' } }],
        }
      };
    }
    return prev(target, command, params);
  };
  const reply = await call('A', 'upload', { tabId, selector: '#pick', files: ['C:\\a'] });
  assert.match(reply.text, /attached: 1/);
  assert.deepEqual(attached, [{ files: ['C:\\a'], backendNodeId: 7 }]);
});

test('upload attaches nothing after the owner takes the tab back', async t => {
  const { chrome, call, tabId, attached } = await clickFixture(t, ({ chrome, panel }, id) => {
    const prev = chrome.debugger.sendCommand;
    chrome.debugger.sendCommand = async (target, command, params) => {
      const reply = await prev(target, command, params);
      if (command === 'Input.dispatchMouseEvent' && params.type === 'mouseReleased') {
        await panel('release', { tabId: id });
        chrome.debugger.onEvent.emit({ tabId: id }, 'Page.fileChooserOpened', { frameId: 'main', backendNodeId: 7, mode: 'selectSingle' });
      }
      return reply;
    };
  });
  assert.match((await call('A', 'upload', { tabId, selector: '#pick', files: ['C:\\a'] })).error, /released/);
  assert.deepEqual(attached, []);
  assert.equal(chrome.debugger.attached.size, 0);
});

test('upload without file access names the Chrome setting and does not click', async t => {
  let clicked = false;
  const { chrome, call, tabId } = await clickFixture(t, () => { clicked = true; });
  chrome.extension.isAllowedFileSchemeAccess = async () => false;
  assert.match((await call('A', 'upload', { tabId, selector: '#pick', files: ['C:\\a'] })).error, /Allow access to file URLs/);
  assert.equal(clicked, false);
});

const finished = { url: 'blob:https://alpha.test/1', referrer: '', state: 'complete', danger: 'safe', filename: 'C:\\Downloads\\stats.csv', bytesReceived: 3 };

test('download waits for the file from this site and ignores other downloads', async t => {
  const { call, tabId } = await clickFixture(t, ({ chrome, downloads }) => {
    downloads.set(1, { ...finished, filename: 'C:\\Downloads\\personal.pdf' });
    downloads.set(2, { ...finished, state: 'in_progress' });
    chrome.downloads.onCreated.emit({ id: 1, url: 'https://cdn.alpha.test/personal.pdf', referrer: 'https://beta.test/' });
    chrome.downloads.onCreated.emit({ id: 2, url: finished.url, referrer: '' });
    chrome.downloads.search = async ({ id }) => {
      const item = downloads.get(id);
      downloads.set(id, { ...item, state: 'complete' });
      return [item];
    };
  });
  const reply = await call('A', 'download', { tabId, selector: '#csv' });
  assert.deepEqual(JSON.parse(reply.text), { state: 'complete', file: finished.filename, bytes: 3 });
});

test('download reports a failed file and a file held by Chrome', async t => {
  let item = { ...finished, state: 'interrupted', error: 'NETWORK_FAILED' };
  const { call, tabId, advance } = await clickFixture(t, ({ chrome, downloads }) => {
    downloads.set(1, item);
    chrome.downloads.onCreated.emit({ id: 1, ...item });
  });
  assert.match((await call('A', 'download', { tabId, selector: '#csv' })).error, /NETWORK_FAILED/);
  item = { ...finished, danger: 'uncommon' };
  advance(2000);
  assert.equal(JSON.parse((await call('A', 'download', { tabId, selector: '#csv' })).text).danger, 'uncommon');
});

test('download reports when nothing starts', async t => {
  const { call, tabId } = await clickFixture(t, () => {});
  assert.match((await call('A', 'download', { tabId, selector: '#csv' })).error, /No download started/);
});

test('download saves a link to another site unless the owner blocked it', async t => {
  const { call, panel, tabId, advance } = await clickFixture(t, () => ({ openUrl: 'https://files.test/report.pdf' }));
  assert.equal(JSON.parse((await call('A', 'download', { tabId, selector: 'a' })).text).file, 'C:\\Downloads\\linked');
  await panel('block', { origin: 'https://files.test' });
  advance(2000);
  assert.match((await call('A', 'download', { tabId, selector: 'a' })).error, /not allowed/);
});

test('download matches subdomain and CDN redirects while rejecting blocked origins', async t => {
  let nextDownload = { id: 10, url: 'https://cdn.other.net/export.csv', referrer: 'https://alpha.test/', filename: 'C:\\Downloads\\cdn.csv' };
  const { call, panel, tabId, advance, chrome } = await clickFixture(t, ({ chrome, downloads }) => {
    downloads.set(nextDownload.id, { ...finished, ...nextDownload });
    chrome.downloads.onCreated.emit({ ...nextDownload });
  });
  const send = chrome.debugger.sendCommand.bind(chrome.debugger);
  chrome.debugger.sendCommand = async (target, command, params) => {
    const result = await send(target, command, params);
    if (command === 'Input.dispatchMouseEvent' && params.type === 'mouseReleased') {
      chrome.debugger.onEvent.emit(target, 'Page.downloadWillBegin', { url: nextDownload.url });
    }
    return result;
  };
  assert.equal(JSON.parse((await call('A', 'download', { tabId, selector: '#csv' })).text).file, 'C:\\Downloads\\cdn.csv');
  nextDownload = { id: 11, url: 'https://cdn.alpha.test/sub.csv', referrer: 'https://other.net/', filename: 'C:\\Downloads\\sub.csv' };
  advance(2000);
  assert.equal(JSON.parse((await call('A', 'download', { tabId, selector: '#csv' })).text).file, 'C:\\Downloads\\sub.csv');
  await panel('block', { origin: 'https://cdn.alpha.test' });
  advance(2000);
  assert.match((await call('A', 'download', { tabId, selector: '#csv' })).error, /No download started/);
});

test('same-document navigation gets a short rendering window without activating the tab or clicking twice', async t => {
  const { chrome, open, call, advance, tabs } = await fixture(t);
  const first = await open('A', 'https://alpha.test');
  advance(1000);
  const tabId = await open('A', 'https://alpha.test/dashboard');
  let navigated = true;
  chrome.scripting.executeScript = async ({ args }) => {
    if (args[0] === 'verifyClick') return [{ result: { ok: true, guarded: true } }];
    if (args[0] === 'disarmSubmitGuard') return [{ result: { ok: true, navigated } }];
    return [{ result: { cdp: 'click', x: 20, y: 40, token: 'link' } }];
  };
  let started;
  let durations = [];
  let clicks = 0;
  const send = chrome.debugger.sendCommand.bind(chrome.debugger);
  chrome.debugger.sendCommand = async (target, command, params) => {
    if (params?.type === 'mouseReleased') clicks++;
    if (command === 'Page.startScreencast') started = performance.now();
    if (command === 'Page.stopScreencast') {
      durations.push(performance.now() - started);
      started = undefined;
    }
    return send(target, command, params);
  };
  for (const changed of [true, false]) {
    navigated = changed;
    advance(1000);
    assert.equal((await call('A', 'click', { tabId, selector: 'a' })).text, 'Clicked');
    assert.equal(started, undefined);
    assert.equal(durations.length, 1);
    assert.ok(durations[0] > 0 && durations[0] < idleDetachMs);
    assert.ok(tabs.get(first).active);
    assert.equal(tabs.get(tabId).active, false);
  }
  assert.equal(clicks, 2);
});

test('a stalled wheel event releases the debugger before the request deadline', async t => {
  const { chrome, open, call, advance } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  advance(1000);
  chrome.scripting.executeScript = async () => [{ result: { cdp: 'scroll', x: 40, y: 60, deltaY: 100, token: 's' } }];
  const send = chrome.debugger.sendCommand.bind(chrome.debugger);
  chrome.debugger.sendCommand = (target, command, params) =>
    params?.type === 'mouseWheel' ? new Promise(() => {}) : send(target, command, params);
  const start = performance.now();
  const result = await call('A', 'scroll', { tabId, direction: 'down', pixels: 100 });
  assert.match(result.error, /Page did not respond/);
  assert.ok(performance.now() - start < 30000);
  assert.equal(chrome.debugger.attached.has(tabId), false);
});

test('CDP actions use OS selectAll modifiers, avoid Runtime.enable and auto-detach after 10 seconds idle', async t => {
  for (const [os, expectedModifier] of [['mac', 4], ['win', 2]]) {
    await t.test(os, async child => {
      const client = await fixture(child, {}, true);
      const { chrome, open, call, advance } = client;
      chrome.runtime.getPlatformInfo = async () => ({ os });
      const tabId = await open('A', 'https://alpha.test');
      advance(1000);
      const calls = [];
      const prev = chrome.debugger.sendCommand.bind(chrome.debugger);
      chrome.debugger.sendCommand = async (target, command, params) => {
        calls.push({ command, params });
        return prev(target, command, params);
      };
      chrome.scripting.executeScript = async ({ args }) => {
        if (['verifyClick', 'verifyType', 'verifyPress'].includes(args[0])) return [{ result: { ok: true } }];
        if (args[0] === 'finishScroll') return [{ result: { text: JSON.stringify({ top: 300, delta: 300 }) } }];
        if (args[0] === 'type') return [{ result: { cdp: 'type', x: 80, y: 120, text: args[1].text, clear: true, token: 't1' } }];
        if (args[0] === 'press') return [{ result: { cdp: 'press', key: args[1].key, token: 'p1' } }];
        if (args[0] === 'scroll') return [{ result: { cdp: 'scroll', x: 400, y: 300, deltaY: 300, before: 0, token: 's1' } }];
        return [{ result: { text: 'ok' } }];
      };
      const tickUntil = async promise => {
        let done = false;
        promise.finally(() => { done = true; });
        for (let step = 0; step < 40 && !done; step++) {
          child.mock.timers.tick(50);
          await nextTurn();
        }
        return promise;
      };
      assert.equal((await tickUntil(call('A', 'type', { tabId, selector: '#q', text: 'hello' }))).text, 'Text replaced');
      assert.equal(chrome.debugger.attached.has(tabId), true);
      const selectAll = calls.find(entry => entry.command === 'Input.dispatchKeyEvent' && entry.params.commands?.includes('selectAll'));
      assert.equal(selectAll?.params.modifiers, expectedModifier);
      assert.ok(calls.some(entry => entry.command === 'Input.insertText' && entry.params.text === 'hello'));
      assert.equal(calls.some(entry => /^(?:Runtime|Debugger|Network|Console)\./.test(entry.command)), false);
      advance(1000);
      assert.equal((await tickUntil(call('A', 'press', { tabId, key: 'Tab' }))).text, 'Pressed Tab');
      assert.ok(calls.some(entry => entry.command === 'Input.dispatchKeyEvent' && entry.params.type === 'rawKeyDown' && entry.params.key === 'Tab' && entry.params.windowsVirtualKeyCode === 9));
      assert.ok(calls.some(entry => entry.command === 'Input.dispatchKeyEvent' && entry.params.type === 'keyUp' && entry.params.key === 'Tab'));
      advance(1000);
      assert.equal(JSON.parse((await tickUntil(call('A', 'scroll', { tabId, direction: 'down', pixels: 300 }))).text).delta, 300);
      assert.ok(calls.some(entry => entry.command === 'Input.dispatchMouseEvent' && entry.params.type === 'mouseWheel' && entry.params.x === 400 && entry.params.y === 300 && entry.params.deltaY === 300));
      child.mock.timers.tick(idleDetachMs - 1);
      await nextTurn();
      assert.equal(chrome.debugger.attached.has(tabId), true);
      child.mock.timers.tick(1);
      await nextTurn();
      assert.equal(chrome.debugger.attached.has(tabId), false);
    });
  }
});

test('reconnection journals each offline cleanup once with its original session and time', async t => {
  const client = await fixture(t, {}, true);
  const { journal, rows } = eventJournal(t);
  const session = randomUUID();
  const closed = await client.open(session, 'https://alpha.test');
  client.advance(1000);
  const skipped = await client.open(session, 'https://beta.test');
  client.tabs.get(skipped).pendingUrl = 'https://other.test';
  const time = new Date(Date.now()).toISOString();
  client.port.onDisconnect.emit();
  await nextTurn();
  assert.equal(client.tabs.has(closed), false);
  assert.equal(client.tabs.has(skipped), true);
  const reconnect = async () => {
    client.advance(1000);
    t.mock.timers.tick(1000);
    client.port.postMessage = message => {
      if (message.event === 'cleanup') journal.cleanup(message);
    };
    await client.port.onMessage.emit({ event: 'ready' });
  };
  await reconnect();
  const delivered = rows();
  assert.deepEqual([...delivered].sort((a, b) => a.tabId - b.tabId), [
    { time, session, tool: 'cleanup', tabId: closed, domain: 'alpha.test', result: 'closed' },
    { time, session, tool: 'cleanup', tabId: skipped, domain: 'beta.test', result: 'skipped', reason: 'Navigation pending' }
  ]);
  client.port.onDisconnect.emit();
  await reconnect();
  assert.deepEqual(rows(), delivered);
});

test('reconnecting keeps approved sites but discards previous sessions', async t => {
  const client = await fixture(t, {}, true);
  const { panel, call, chrome, port } = client;
  assert.equal((await panel('refresh')).status, 'Connected');
  assert.equal((await call('A', 'tabs')).text, '[]');
  port.onDisconnect.emit();
  const disconnected = await panel('refresh');
  assert.equal(disconnected.retrying, true);
  assert.deepEqual(disconnected.sessions, []);
  t.mock.timers.tick(1000);
  await client.port.onMessage.emit({ event: 'ready' });
  assert.equal((await panel('refresh')).status, 'Connected');
  assert.deepEqual((await chrome.permissions.getAll()).origins, ['https://*/*']);
  assert.equal((await call('B', 'tabs')).text, '[]');
  assert.ok(await client.open('B', 'https://alpha.test'));
  port.onDisconnect.emit();
  assert.equal((await panel('refresh')).status, 'Connected');
});

test('extension reload reconnects after Stop all without duplicating a live connection', async t => {
  const client = await fixture(t, {}, true);
  const { chrome, panel, port } = client;
  await panel('stop');
  chrome.runtime.onInstalled.emit({ reason: 'update' });
  assert.equal((await panel('refresh')).status, 'Connecting');
  assert.notEqual(client.port, port);
  await client.port.onMessage.emit({ event: 'ready' });
  await client.call('A', 'tabs');
  chrome.runtime.onStartup.emit();
  chrome.runtime.onInstalled.emit({ reason: 'update' });
  const state = await panel('refresh');
  assert.equal(state.status, 'Connected');
  assert.deepEqual(state.sessions.map(session => session.id), ['A']);
});

test('Stop all cancels retries until profile startup, extension reload or manual Start', async t => {
  const client = await fixture(t, {}, true);
  const { chrome, panel } = client;
  chrome.runtime.lastError = { message: 'Host unavailable' };
  client.port.onDisconnect.emit();
  delete chrome.runtime.lastError;
  assert.equal((await panel('refresh')).status, 'Host unavailable');
  await panel('stop');
  t.mock.timers.tick(60000);
  assert.equal((await panel('refresh')).status, 'Off');
  assert.equal((await panel('refresh')).retrying, false);
  chrome.runtime.onStartup.emit();
  await client.port.onMessage.emit({ event: 'ready' });
  assert.equal((await panel('refresh')).status, 'Connected');
  await panel('stop');
  client.port.onDisconnect.emit();
  t.mock.timers.tick(60000);
  assert.equal((await panel('refresh')).status, 'Off');
  assert.equal((await panel('start')).status, 'Connecting');
  await client.port.onMessage.emit({ event: 'ready' });
  assert.equal((await panel('refresh')).status, 'Connected');
});

test('failed launches back off up to 20 seconds and a successful connection resets the delay', async t => {
  const client = await fixture(t, {}, true);
  const { panel } = client;
  for (const delay of [1000, 2000, 4000, 8000, 16000, 20000, 20000]) {
    client.port.onDisconnect.emit();
    t.mock.timers.tick(delay - 1);
    assert.equal((await panel('refresh')).retrying, true);
    t.mock.timers.tick(1);
    assert.equal((await panel('refresh')).status, 'Connecting');
  }
  await client.port.onMessage.emit({ event: 'ready' });
  client.port.onDisconnect.emit();
  t.mock.timers.tick(1000);
  assert.equal((await panel('refresh')).status, 'Connecting');
});

test('concurrent agents share one unfocused window with optional groups, detached tabs stay released', async t => {
  const { open, call, chrome, tabs, groups, windows, advance } = await fixture(t);
  const [a, b] = await Promise.all([open('Codex', 'https://alpha.test'), open('Claude', 'https://alpha.test')]);
  assert.equal(windows.length, 1);
  assert.equal(windows[0].focused, false);
  assert.equal(tabs.get(a).windowId, windows[0].id);
  assert.equal(tabs.get(b).windowId, windows[0].id);
  assert.equal(tabs.size, 2);
  assert.equal([...tabs.values()].filter(tab => tab.active).length, 1);
  assert.equal(windows[0].tabs[0].active, true);
  assert.equal(groups.size, useTabGroups ? 2 : 0);
  if (useTabGroups) assert.notEqual(tabs.get(a).groupId, tabs.get(b).groupId);
  else assert.deepEqual([tabs.get(a).groupId, tabs.get(b).groupId], [-1, -1]);
  advance(1000);
  assert.ok((await call('Claude', 'read', { tabId: a })).error);
  const second = await open('Codex', 'https://alpha.test/path');
  assert.equal(tabs.get(second).groupId, tabs.get(a).groupId);
  assert.equal(tabs.get(second).active, false);
  await chrome.tabs.update(b, { active: true });
  assert.match((await call('Codex', 'read', { tabId: a })).text, /\nok$/);
  assert.equal(tabs.get(b).active, true);
  assert.equal(tabs.get(a).active, false);
  assert.equal(tabs.get(second).active, false);
  assert.equal(windows[0].focused, false);
  chrome.tabs.onDetached.emit(a);
  advance(1000);
  assert.ok((await call('Codex', 'read', { tabId: a })).error);
  assert.match((await call('Codex', 'read', { tabId: second })).text, /\nok$/);
});

test('a blank tab that times out during preparation is closed', async t => {
  const { call, chrome, tabs } = await fixture(t);
  const get = chrome.tabs.get;
  chrome.tabs.get = async id => ({ ...await get(id), status: 'loading' });
  assert.match((await call('A', 'open', { url: 'https://alpha.test' })).error, /still loading/);
  assert.equal(tabs.size, 0);
});

test('a rejected navigation cleans up only an unchanged blank tab', async t => {
  const { call, chrome, tabs, advance } = await fixture(t);
  const update = chrome.tabs.update;
  chrome.tabs.update = async (id, props) => {
    if (props.url === 'about:blank') return update(id, props);
    if (props.url.endsWith('/changed')) tabs.get(id).url = 'https://owner.test/';
    throw Error('Navigation failed');
  };
  assert.ok((await call('A', 'open', { url: 'https://alpha.test' })).error);
  assert.equal(tabs.size, 0);
  advance(1000);
  assert.ok((await call('A', 'open', { url: 'https://alpha.test/changed' })).error);
  assert.deepEqual([...tabs.values()].map(tab => tab.url), ['https://owner.test/']);
});

test('a late blank page completion cannot release a newly opened agent tab', async t => {
  const { open, chrome, call } = await fixture(t);
  const { get, update } = chrome.tabs;
  const started = performance.now();
  chrome.tabs.get = async id => {
    const tab = await get(id);
    return performance.now() === started ? { ...tab, status: 'loading' } : tab;
  };
  chrome.tabs.update = async (id, props) => {
    if (props.url?.startsWith('https:') && performance.now() === started) {
      const blank = { ...await get(id), status: 'complete', url: undefined };
      chrome.tabs.onUpdated.emit(id, { status: 'complete' }, blank);
    }
    return update(id, props);
  };
  const id = await open('A', 'https://alpha.test/');
  assert.deepEqual(JSON.parse((await call('A', 'tabs')).text).map(row => row.tabId), [id]);
});

test('tabs excludes personal tabs in the same window and tabs owned by another agent', async t => {
  const { open, call, chrome, tabs } = await fixture(t);
  const origin = 'https://alpha.test';
  const a = await open('A', origin + '/a');
  const b = await open('B', origin + '/b');
  const { windowId, groupId } = tabs.get(a);
  const personal = await chrome.tabs.create({ windowId, url: origin + '/personal', active: false });
  if (useTabGroups) await chrome.tabs.group({ tabIds: [personal.id], groupId });
  assert.deepEqual(JSON.parse((await call('A', 'tabs')).text).map(row => row.tabId), [a]);
  assert.deepEqual(JSON.parse((await call('B', 'tabs')).text).map(row => row.tabId), [b]);
  assert.ok((await call('A', 'screenshot', { tabId: personal.id })).error);
  assert.ok((await call('A', 'close_tab', { tabId: personal.id })).error);
  assert.ok(tabs.has(personal.id));
});

test('moving a tab into a different group permanently releases it', async t => {
  const { open, call, chrome, tabs } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  const tab = tabs.get(tabId);
  const original = tab.groupId;
  await chrome.tabs.group({ tabIds: [tabId] });
  chrome.tabs.onUpdated.emit(tabId, { groupId: tab.groupId }, tab);
  tab.groupId = original;
  chrome.tabs.onUpdated.emit(tabId, { groupId: original }, tab);
  assert.equal((await call('A', 'tabs')).text, '[]');
  assert.ok((await call('A', 'read', { tabId })).error);
});

test('tabs still returns the first tab when the second closes during the first permission check', async t => {
  const { open, call, chrome, advance } = await fixture(t);
  const first = await open('A', 'https://alpha.test/first');
  advance(1000);
  const second = await open('A', 'https://alpha.test/second');
  const contains = chrome.permissions.contains;
  chrome.permissions.contains = async request => {
    chrome.permissions.contains = contains;
    await chrome.tabs.remove(second);
    return contains(request);
  };
  const result = await call('A', 'tabs');
  assert.equal(result.error, undefined);
  assert.deepEqual(JSON.parse(result.text).map(row => row.tabId), [first]);
});

test('tabs omits a previously checked site revoked while checking another site', async t => {
  const { open, call, chrome, advance, panel } = await fixture(t);
  await open('A', 'https://alpha.test/first');
  advance(1000);
  const second = await open('A', 'https://beta.test/second');
  const contains = chrome.permissions.contains;
  chrome.permissions.contains = async request => {
    if (request.origins.includes('https://beta.test/*')) {
      await panel('block', { origin: 'https://alpha.test' });
    }
    return contains(request);
  };
  assert.deepEqual(JSON.parse((await call('A', 'tabs')).text).map(row => row.tabId), [second]);
});

test('revoking one site preserves other sites and blocking releases tabs across agents', async t => {
  const { open, call, chrome, panel, advance } = await fixture(t);
  const a = await open('A', 'https://alpha.test');
  const b = await open('B', 'https://beta.test');
  advance(1000);
  const both = await open('A', 'https://beta.test');
  advance(1000);
  await chrome.permissions.remove({ origins: ['https://alpha.test/*'] });
  assert.ok((await call('A', 'read', { tabId: a })).error);
  assert.match((await call('A', 'read', { tabId: both })).text, /\nok$/);
  assert.match((await call('B', 'read', { tabId: b })).text, /\nok$/);
  const blocked = await panel('block', { origin: 'https://beta.test' });
  assert.deepEqual(blocked.blocked, ['https://beta.test']);
  assert.ok((await call('A', 'read', { tabId: both })).error);
  assert.ok((await call('B', 'read', { tabId: b })).error);
  const unblocked = await panel('unblock', { origin: 'https://beta.test' });
  assert.deepEqual(unblocked.blocked, []);
  assert.ok(await open('A', 'https://beta.test'));
});

test('a long action starts a full pause when it finishes', async t => {
  const { open, call, advance } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  advance(1000);
  assert.equal((await call('A', 'click', { tabId, selector: 'button' })).text, 'ok');
  const finished = Date.now();
  advance(999);
  assert.ok((await call('A', 'click', { tabId, selector: 'button' })).error);
  assert.match((await call('A', 'read', { tabId })).text, /\nok$/);
  assert.equal(Date.now() - finished, 1000);
  assert.equal((await call('A', 'click', { tabId, selector: 'button' })).text, 'ok');
  const next = Date.now();
  advance(250);
  assert.equal((await call('A', 'wait', { tabId, text: 'ok' })).text, 'Found');
  assert.equal(Date.now() - next, 1000);
});

test('IDN permissions allow public reference paths and still reject credential pages', async t => {
  const { call, open, tabs, advance, panel } = await fixture(t);
  const origin = 'https://xn--rsum-bpad.xn--caf-dma';
  for (const path of ['/docs/api/tokens', '/docs/api/secrets', '/design-tokens/tokens', '/usage/tokens']) {
    const id = await open('A', 'https://résumé.café' + path);
    assert.equal(tabs.get(id).url, origin + path);
    advance(1000);
  }
  for (const path of ['/settings/tokens', '/settings/%74okens', '/secrets', '/docs/api/tokens/private']) {
    assert.ok((await call('A', 'open', { url: origin + path })).error);
  }
  await panel('block', { origin });
  assert.ok((await call('A', 'open', { url: 'https://sub.résumé.café/docs/api/tokens' })).error);
  assert.ok((await call('A', 'open', { url: 'https://résumé.café/usage/tokens' })).error);
});

test('approved redirects update tab and read metadata without query or fragment, other redirects release the tab', async t => {
  const { open, call, chrome, tabs, advance, panel } = await fixture(t);
  await panel('block', { origin: 'https://other.test' });
  assert.ok((await call('A', 'open', { url: 'https://other.test' })).error);
  const tabId = await open('A', 'https://alpha.test');
  advance(1000);
  const tab = tabs.get(tabId);
  tab.url = 'https://beta.test/news?q=example#item';
  tab.title = 'News';
  await chrome.tabs.onUpdated.emit(tabId, { url: tab.url }, tab);
  const [entry] = JSON.parse((await call('A', 'tabs')).text);
  assert.equal(entry.tabId, tabId);
  assert.equal(entry.url, 'https://beta.test/news');
  assert.equal(entry.title, 'News');
  const [metadata, body] = (await call('A', 'read', { tabId })).text.split('\n');
  assert.equal(JSON.parse(metadata).url, entry.url);
  assert.equal(JSON.parse(metadata).title, entry.title);
  assert.equal(body, 'ok');
  assert.deepEqual(JSON.parse((await call('A', 'snapshot', { tabId })).text), []);
  tab.url = 'https://other.test/';
  await chrome.tabs.onUpdated.emit(tabId, { url: tab.url }, tab);
  tab.url = 'https://alpha.test/';
  await chrome.tabs.onUpdated.emit(tabId, { url: tab.url }, tab);
  assert.ok((await call('A', 'read', { tabId })).error);
  assert.deepEqual(JSON.parse((await call('A', 'tabs')).text), []);
});

test('wait retries a loading tab until it finishes or the timeout elapses', async t => {
  const { open, call, tabs, advance } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test');
  advance(1000);
  const tab = tabs.get(tabId);
  const start = Date.now();
  Object.defineProperty(tab, 'status', { get: () => Date.now() < start + 500 ? 'loading' : 'complete' });
  const wait = timeoutMs => call('A', 'wait', { tabId, text: 'ok', timeoutMs });
  assert.ok((await wait(0)).error);
  assert.equal(Date.now(), start);
  assert.ok((await wait(350)).error);
  assert.equal(Date.now() - start, 350);
  assert.equal((await wait(1000)).text, 'Found');
});

test('close after a wait timeout requires ownership, current access and no pending navigation', async t => {
  const { open, call, tabs, advance, panel } = await fixture(t);
  const tabId = await open('A', 'https://alpha.test/slow');
  advance(1000);
  const tab = tabs.get(tabId);
  tab.status = 'loading';
  const wait = await call('A', 'wait', { tabId, text: 'Ready', timeoutMs: 350 });
  assert.match(wait.error, /timed out/i);
  assert.ok((await call('B', 'close_tab', { tabId })).error);
  assert.ok(tabs.has(tabId));

  tab.pendingUrl = 'https://beta.test/next';
  assert.ok((await call('A', 'close_tab', { tabId })).error);
  assert.ok(tabs.has(tabId));
  delete tab.pendingUrl;
  assert.equal((await call('A', 'close_tab', { tabId })).error, undefined);
  assert.equal(tabs.has(tabId), false);

  const revoked = await open('A', 'https://alpha.test/another');
  advance(1000);
  tabs.get(revoked).status = 'loading';
  await panel('block', { origin: 'https://alpha.test' });
  assert.ok((await call('A', 'close_tab', { tabId: revoked })).error);
  assert.ok(tabs.has(revoked));
});

test('a slow tab never blocks another session or changes the selected tab', { timeout: 3000 }, async t => {
  const { open, call, chrome, tabs, advance } = await fixture(t);
  const site = 'https://alpha.test';
  const a = await open('A', site + '/a');
  const b = await open('B', site + '/b');
  advance(1000);
  const started = Promise.withResolvers();
  const release = Promise.withResolvers();
  const execute = chrome.scripting.executeScript;
  chrome.scripting.executeScript = async request => {
    if (request.target.tabId === a) {
      started.resolve();
      await release.promise;
    }
    return execute(request);
  };
  const first = call('A', 'read', { tabId: a });
  await started.promise;
  try {
    assert.equal((await call('B', 'wait', { tabId: b, text: 'ok', timeoutMs: 0 })).text, 'Found');
    assert.match((await call('B', 'read', { tabId: b })).text, /\nok$/);
    assert.equal((await call('B', 'click', { tabId: b, selector: 'button' })).text, 'ok');
    assert.equal(tabs.get(a).active, true);
    assert.equal(tabs.get(b).active, false);
  } finally {
    release.resolve();
  }
  assert.match((await first).text, /\nok$/);
});

test('cancelling a running script lets another agent read before the late reply', { timeout: 3000 }, async t => {
  const { open, call, chrome, port, advance } = await fixture(t);
  const a = await open('A', 'https://alpha.test/a');
  const b = await open('B', 'https://alpha.test/b');
  advance(1000);
  const started = Promise.withResolvers();
  const late = Promise.withResolvers();
  const execute = chrome.scripting.executeScript;
  chrome.scripting.executeScript = request => {
    if (request.target.tabId !== a) return execute(request);
    started.resolve();
    return late.promise;
  };
  const first = call('A', 'read', { tabId: a }, 'slow');
  await started.promise;
  const second = call('B', 'read', { tabId: b });
  await port.onMessage.emit({ session: 'A', event: 'cancel', id: 'slow' });
  try {
    const response = await second;
    assert.equal(JSON.parse(response.text.split('\n')[0]).tabId, b);
    assert.match(response.text, /\nok$/);
  } finally {
    late.resolve([{ result: { text: 'late reply' } }]);
  }
  assert.equal(await first, undefined);
  assert.match((await call('B', 'read', { tabId: b })).text, /\nok$/);
});

for (const name of ['click', 'press']) {
  test(name + ' journals the source after a redirect and the new tab separately', async t => {
    const { open, call, chrome, tabs, advance } = await fixture(t);
    const { journal, rows } = eventJournal(t);
    const session = randomUUID();
    const tabId = await open(session, 'https://initial.test');
    advance(1000);
    const args = { tabId, selector: 'a' };
    if (name === 'press') args.key = 'Enter';
    const id = randomUUID();
    const request = startRequest(id, name, args);
    const destination = 'https://beta.test/details?token=private-query';
    chrome.scripting.executeScript = async () => [{ result: { openUrl: destination } }];
    tabs.get(tabId).url = 'https://alpha.test/source';
    const response = await call(session, name, args, id);
    const child = JSON.parse(response.text).tabId;
    assert.notEqual(child, tabId);
    assert.equal(tabs.get(child).url, destination);
    journal.reply(session, 'Codex', request, response);
    const [row] = rows();
    assert.equal(row.tool, name);
    assert.equal(row.tabId, tabId);
    assert.equal(row.domain, 'alpha.test');
    assert.deepEqual(row.opened, { tabId: child, domain: 'beta.test' });
    assert.doesNotMatch(JSON.stringify(row), /private-query|details|source/);
  });
}

test('new-window links open only approved destinations in the same session', async t => {
  const { open, call, chrome, tabs, advance, panel } = await fixture(t);
  await panel('block', { origin: 'https://other.test' });
  const tabId = await open('A', 'https://alpha.test');
  const click = async openUrl => {
    advance(1000);
    chrome.scripting.executeScript = async () => [{ result: { openUrl } }];
    return call('A', 'click', { tabId, selector: 'a' });
  };
  assert.ok((await click('https://other.test/')).error);
  assert.equal(tabs.size, 1);
  const { text } = await click('https://beta.test/details');
  const child = tabs.get(JSON.parse(text).tabId);
  assert.notEqual(child.id, tabId);
  assert.equal(child.url, 'https://beta.test/details');
  assert.equal(child.groupId, tabs.get(tabId).groupId);
  assert.equal(child.windowId, tabs.get(tabId).windowId);
  assert.equal(child.active, false);
  assert.equal(tabs.get(tabId).active, true);
  assert.ok(JSON.parse((await call('A', 'tabs')).text).some(entry => entry.tabId === child.id));
});

test('cancel while permission is pending prevents dispatch and retains the session', async t => {
  const { call, port, chrome, windows } = await fixture(t);
  const permissionStarted = Promise.withResolvers();
  const gate = Promise.withResolvers();
  chrome.permissions.contains = () => {
    permissionStarted.resolve();
    return gate.promise;
  };
  const pending = call('A', 'open', { url: 'https://alpha.test' }, 'pending');
  await permissionStarted.promise;
  await port.onMessage.emit({ session: 'A', event: 'cancel', id: 'pending' });
  gate.resolve(true);
  assert.equal(await pending, undefined);
  assert.equal(windows.length, 0);
  assert.equal((await call('A', 'tabs')).text, '[]');
});

async function requestDecision(env, session, name, args, choice, origin = 'https://alpha.test') {
  const { call, windows, chrome } = env;
  const result = call(session, name, args);
  await new Promise(resolve => setImmediate(resolve));
  const popup = windows.at(-1);
  assert.equal(popup.type, 'popup');
  const send = (action, url = popup.url) => {
    let response;
    chrome.runtime.onMessage.emit({ action, allow: choice }, { url }, data => { response = data; });
    return response;
  };
  assert.equal(send('choose', 'https://alpha.test'), undefined);
  const details = send('details');
  let dismissed = false;
  chrome.runtime.onMessage.emit({ action: 'dismiss' }, { url: popup.url }, () => { dismissed = true; });
  assert.equal(details.label, session);
  assert.equal(details.origin, origin);
  if (name === 'request_access') {
    assert.deepEqual(details.target, ['site']);
    if (choice) await chrome.permissions.request({ origins: [origin + '/*'] });
  } else {
    assert.deepEqual(details.target, name === 'hidden' ? ['hidden', args.name] : ['json', args.index, args.path ?? []]);
  }
  if (choice === undefined) chrome.windows.onRemoved.emit(popup.id);
  else assert.equal(send('choose'), true);
  const response = await result;
  assert.ok(dismissed);
  return response;
}

test('one request allows every agent without sharing tabs or repeating prompts', { timeout: 3000 }, async t => {
  const env = await fixture(t, {}, false, new Set());
  const args = { domain: 'alpha.test' };
  assert.equal((await env.call('A', 'tabs')).text, '[]');
  assert.ok((await env.call('A', 'open', { url: 'https://alpha.test' })).error);
  assert.ok((await requestDecision(env, 'A', 'request_access', args, true)).text);
  env.advance(1000);
  const count = env.windows.length;
  assert.ok((await env.call('B', 'request_access', args)).text);
  assert.equal(env.windows.length, count);
  const a = await env.open('A', 'https://alpha.test');
  const b = await env.open('B', 'https://alpha.test');
  assert.notEqual(a, b);
  assert.deepEqual(JSON.parse((await env.call('B', 'tabs')).text).map(row => row.tabId), [b]);
  env.advance(1000);
  assert.ok((await env.call('B', 'read', { tabId: a })).error);
  await env.port.onMessage.emit({ event: 'leave', session: 'A' });
  assert.ok(await env.open('C', 'https://alpha.test'));
  await env.panel('block', { origin: 'https://alpha.test' });
  assert.equal((await env.call('B', 'tabs')).text, '[]');
  assert.equal((await env.call('C', 'tabs')).text, '[]');
  assert.ok(env.tabs.has(b));
});

test('the popup groups tabs by agent and keeps connected agents without tabs', async t => {
  const { call, panel, open, port } = await fixture(t);
  await call('A', 'tabs');
  await call('B', 'tabs');
  const first = await open('A', 'https://alpha.test/first?view=short');
  const second = await open('B', 'https://beta.test/second');
  const rows = state => state.sessions.map(({ label, tabs }) => [label, tabs]);
  assert.deepEqual(rows(await panel('refresh')), [
    ['A', [{ id: first, host: 'alpha.test' }]],
    ['B', [{ id: second, host: 'beta.test' }]]
  ]);
  assert.deepEqual(rows(await panel('release', { tabId: first })), [
    ['A', []], ['B', [{ id: second, host: 'beta.test' }]]
  ]);
  await port.onMessage.emit({ event: 'leave', session: 'B' });
  assert.deepEqual(rows(await panel('refresh')), [['A', []]]);
});

test('a parent block covers only that domain and its descendants across sessions', async t => {
  const env = await fixture(t);
  const a = await env.open('A', 'https://example.org');
  const b = await env.open('B', 'https://one.two.example.org');
  const c = await env.open('C', 'https://otherexample.org');
  env.advance(1000);
  const blocked = await env.panel('block', { origin: 'https://example.org' });
  assert.deepEqual(blocked.sessions.flatMap(session => session.tabs), [{ id: c, host: 'otherexample.org' }]);
  assert.equal((await env.call('A', 'tabs')).text, '[]');
  assert.equal((await env.call('B', 'tabs')).text, '[]');
  assert.ok(env.tabs.has(a) && env.tabs.has(b));
  assert.match((await env.call('C', 'read', { tabId: c })).text, /\nok$/);
  for (const url of ['https://example.org', 'https://two.example.org', 'https://ONE.TWO.EXAMPLE.ORG.']) {
    assert.ok((await env.call('D', 'open', { url })).error);
  }
  assert.match((await env.call('B', 'request_access', { domain: 'one.example.org' })).error, /blocked/);
  await env.panel('block', { origin: 'https://two.example.org' });
  await env.panel('unblock', { origin: 'https://example.org' });
  assert.ok((await env.call('A', 'open', { url: 'https://one.two.example.org' })).error);
  assert.ok(await env.open('B', 'https://example.org'));
  assert.ok((await env.call('A', 'read', { tabId: a })).error);
});

test('default HTTPS access and global blocks survive a new worker', { timeout: 3000 }, async t => {
  const storage = {};
  const grants = new Set(['https://*/*']);
  await t.test('set up access', async child => {
    const env = await fixture(child, storage, false, grants);
    assert.ok(await env.open('A', 'https://old.test'));
    await env.panel('block', { origin: 'https://beta.test' });
    await env.panel('stop');
  });
  await t.test('restore after restart', async child => {
    const env = await fixture(child, storage, false, grants);
    assert.ok(await env.open('B', 'https://alpha.test'));
    const before = env.windows.length;
    assert.deepEqual((await env.panel('refresh')).blocked, ['https://beta.test']);
    assert.match((await env.call('B', 'request_access', { domain: 'beta.test' })).error, /blocked/);
    assert.equal(env.windows.length, before);
    await env.panel('unblock', { origin: 'https://beta.test' });
    assert.match((await env.call('C', 'request_access', { domain: 'beta.test' })).text, /Already allowed/);
    assert.equal(env.windows.length, before);
    assert.ok(await env.open('C', 'https://beta.test'));
  });
});

test('denial, dismissal and missing Chrome permission leave a site unavailable', { timeout: 3000 }, async t => {
  const env = await fixture(t, {}, false, new Set());
  const args = { domain: 'alpha.test' };
  for (const choice of [false, undefined]) {
    assert.ok((await requestDecision(env, 'A', 'request_access', args, choice)).error);
  }
  assert.deepEqual((await env.panel('refresh')).blocked, []);
  assert.ok((await env.call('B', 'open', { url: 'https://alpha.test' })).error);
});

test('blocking a pending site request prevents a late approval', { timeout: 3000 }, async t => {
  const env = await fixture(t, {}, false, new Set());
  const args = { domain: 'alpha.test' };
  const pending = env.call('A', 'request_access', args);
  await new Promise(resolve => setImmediate(resolve));
  const dialog = env.windows.at(-1);
  assert.equal(dialog.type, 'popup');
  assert.match((await env.call('B', 'request_access', args)).error, /pending/);
  await env.panel('block', { origin: 'https://alpha.test' });
  assert.deepEqual((await env.panel('refresh')).blocked, ['https://alpha.test']);
  assert.ok((await pending).error);
  env.chrome.runtime.onMessage.emit({ action: 'choose', allow: true }, { url: dialog.url }, assert.fail);
  assert.match((await env.call('B', 'request_access', args)).error, /blocked/);
  assert.ok((await env.call('B', 'open', { url: 'https://alpha.test' })).error);
});

test('remember both answers across clients, isolate sites and clear only one site', async t => {
  const storage = {};
  const env = await fixture(t, storage);
  const { open, advance, call, panel } = env;
  const site = 'https://alpha.test';
  const tabId = await open('A', site);
  advance(1000);
  const args = { tabId, name: 'code' };
  assert.equal((await requestDecision(env, 'A', 'hidden', args, true)).text, 'approved data');
  const other = { tabId, name: 'other' };
  assert.ok((await requestDecision(env, 'A', 'hidden', other, false)).error);
  assert.ok((await call('A', 'hidden', other)).error);
  const second = await open('B', site);
  advance(1000);
  assert.equal((await call('B', 'hidden', { ...args, tabId: second })).text, 'approved data');
  const beta = await open('B', 'https://beta.test');
  advance(1000);
  assert.equal((await requestDecision(env, 'B', 'hidden', { ...args, tabId: beta }, false, 'https://beta.test')).error, 'Read not approved.');
  assert.deepEqual((await panel('sites', { reset: site })).sites, ['https://beta.test']);
  assert.ok((await requestDecision(env, 'A', 'hidden', args, false)).error);
  assert.ok(!JSON.stringify(storage).includes('approved data'));
});

test('parallel decisions on one site persist independently without switching tabs', async t => {
  const env = await fixture(t);
  const site = 'https://alpha.test';
  const a = await env.open('A', site);
  const b = await env.open('B', site);
  env.advance(1000);
  const requests = [a, b].map((tabId, index) => env.call(index ? 'B' : 'A', 'hidden', { tabId, name: 'field' + index }));
  await new Promise(resolve => setImmediate(resolve));
  const dialogs = env.windows.filter(win => win.type === 'popup');
  assert.equal(dialogs.length, 2);
  for (const dialog of dialogs) {
    env.chrome.runtime.onMessage.emit({ action: 'choose', allow: true }, { url: dialog.url }, () => {});
  }
  for (const reply of await Promise.all(requests)) assert.equal(reply.text, 'approved data');
  assert.equal(env.tabs.get(a).active, true);
  assert.equal(env.tabs.get(b).active, false);
  for (const name of ['field0', 'field1']) {
    assert.equal((await env.call('B', 'hidden', { tabId: b, name })).text, 'approved data');
  }
  assert.equal(env.tabs.get(a).active, true);
});

test('a read during site reset cannot reuse the old permission', { timeout: 3000 }, async t => {
  const env = await fixture(t);
  const site = 'https://alpha.test';
  const tabId = await env.open('A', site);
  env.advance(1000);
  const args = { tabId, name: 'code' };
  assert.equal((await requestDecision(env, 'A', 'hidden', args, true)).text, 'approved data');
  const started = Promise.withResolvers();
  const release = Promise.withResolvers();
  const storage = env.chrome.storage.local;
  const remove = storage.remove;
  storage.remove = async key => {
    started.resolve();
    await release.promise;
    return remove(key);
  };
  const reset = env.panel('sites', { reset: site });
  await started.promise;
  const count = env.windows.length;
  const read = env.call('A', 'hidden', args);
  await new Promise(resolve => setImmediate(resolve));
  release.resolve();
  await reset;
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(env.windows.length, count + 1);
  env.chrome.windows.onRemoved.emit(env.windows.at(-1).id);
  assert.equal((await read).error, 'Read not approved.');
});

test('JSON approval is exact, closing the prompt saves nothing', async t => {
  const env = await fixture(t);
  const tabId = await env.open('A', 'https://alpha.test');
  env.advance(1000);
  const args = { tabId, index: 0, path: ['code'] };
  assert.ok((await requestDecision(env, 'A', 'json', args)).error);
  assert.deepEqual((await env.panel('sites')).sites, []);
  assert.equal((await requestDecision(env, 'A', 'json', args, true)).text, 'approved data');
  assert.equal((await env.call('A', 'json', args)).text, 'approved data');
  assert.ok((await requestDecision(env, 'A', 'json', { tabId, index: 0, path: ['other'] }, false)).error);
  assert.ok((await env.call('A', 'json', { tabId, index: 0 })).error);
  assert.ok((await env.call('A', 'json', { tabId, index: 0, path: ['other', 'nested'] })).error);
});
