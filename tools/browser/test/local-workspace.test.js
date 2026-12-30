import test from 'node:test';
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';

function event() {
  const listeners = [];
  return {
    addListener(listener) { listeners.push(listener); },
    emit(...args) { return listeners.map(listener => listener(...args)).at(-1); }
  };
}

async function fixture(t, storage = {}) {
  const grants = new Set();
  const tabs = new Map();
  let nextTabId = 100;
  const groups = new Map();
  const windows = [];
  const replies = new Map();
  const port = {
    onMessage: event(), onDisconnect: event(), disconnect() {},
    postMessage({ id, response }) { replies.set(id, response); }
  };
  const runtime = {
    onStartup: event(), onInstalled: event(), onMessage: event(),
    getURL: file => 'chrome-extension://local/' + file,
    connectNative: () => port
  };
  let now = 10000;
  t.mock.method(Date, 'now', () => now);
  t.mock.method(performance, 'now', () => now);
  const advance = ms => { now += ms; };
  t.mock.method(globalThis, 'setTimeout', (callback, ms) => {
    advance(ms);
    queueMicrotask(callback);
  });
  const permissions = {
    onRemoved: event(),
    async request({ origins }) { grants.add(origins[0]); return true; },
    async getAll() { return { origins: [...grants] }; },
    async contains({ origins }) { return grants.has(origins[0]); },
    async remove({ origins }) {
      for (const origin of origins) grants.delete(origin);
      permissions.onRemoved.emit({ origins });
    }
  };
  const chrome = {
    runtime, permissions,
    storage: { local: {
      async get(key) { return structuredClone(key === null ? storage : { [key]: storage[key] }); },
      async set(data) { Object.assign(storage, structuredClone(data)); },
      async remove(key) { delete storage[key]; }
    } },
    windows: {
      onRemoved: event(),
      async create(options) {
        const win = { id: windows.length + 10, ...options };
        win.tabs = [await chrome.tabs.create({ windowId: win.id, url: options.url, active: true })];
        windows.push(win);
        return win;
      }
    },
    tabs: {
      onRemoved: event(), onUpdated: event(), onReplaced: event(), onDetached: event(),
      async create(options) {
        const tab = { id: nextTabId++, status: 'complete', title: 'Example', ...options };
        tabs.set(tab.id, tab);
        return chrome.tabs.update(tab.id, options);
      },
      async group({ tabIds, groupId = groups.size + 1 }) {
        if (!groups.has(groupId)) groups.set(groupId, {});
        for (const id of tabIds) tabs.get(id).groupId = groupId;
        return groupId;
      },
      async get(id) { return tabs.get(id); },
      async query({ windowId, groupId }) {
        return [...tabs.values()]
          .filter(tab => (windowId === undefined || tab.windowId === windowId) &&
            (groupId === undefined || tab.groupId === groupId))
          .map(tab => ({ ...tab }));
      },
      async update(id, props) {
        const tab = tabs.get(id);
        if (props.active) {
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
      onRemoved: event(),
      async update(id, data) { groups.set(id, data); }
    },
    scripting: {
      async executeScript({ args, target }) {
        const tab = tabs.get(target.tabId);
        if (tab.status !== 'complete' || tab.pendingUrl) return [{ result: { error: 'Page still loading' } }];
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
  const approve = async (session, origin) => {
    await call(session, 'tabs');
    await panel('approve', { session, origin });
  };
  const open = async (session, url) => JSON.parse((await call(session, 'open', { url })).text).tabId;
  await panel('start');
  await port.onMessage.emit({ event: 'ready' });
  return { approve, open, call, chrome, panel, tabs, groups, windows, advance, port };
}

test('concurrent agents share one unfocused window and disjoint groups, detached tabs stay released', async t => {
  const { approve, open, call, chrome, tabs, groups, windows, advance } = await fixture(t);
  await approve('Codex', 'https://alpha.test');
  await approve('Claude', 'https://alpha.test');
  const [a, b] = await Promise.all([open('Codex', 'https://alpha.test'), open('Claude', 'https://alpha.test')]);
  assert.equal(windows.length, 1);
  assert.equal(windows[0].focused, false);
  assert.equal(tabs.get(a).windowId, windows[0].id);
  assert.equal(tabs.get(b).windowId, windows[0].id);
  assert.equal(tabs.size, 2);
  assert.equal([...tabs.values()].filter(tab => tab.active).length, 1);
  assert.equal(windows[0].tabs[0].active, true);
  assert.notEqual(tabs.get(a).groupId, tabs.get(b).groupId);
  assert.equal(groups.size, 2);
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

test('a late blank page completion cannot release a newly opened agent tab', async t => {
  const { approve, open, chrome, call } = await fixture(t);
  await approve('A', 'https://alpha.test');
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

test('tabs excludes personal tabs added to the group and tabs owned by another agent', async t => {
  const { approve, open, call, chrome, tabs } = await fixture(t);
  const origin = 'https://alpha.test';
  await approve('A', origin);
  await approve('B', origin);
  const a = await open('A', origin + '/a');
  const b = await open('B', origin + '/b');
  const { windowId, groupId } = tabs.get(a);
  const personal = await chrome.tabs.create({ windowId, url: origin + '/personal', active: false });
  await chrome.tabs.group({ tabIds: [personal.id], groupId });
  assert.deepEqual(JSON.parse((await call('A', 'tabs')).text).map(row => row.tabId), [a]);
  assert.deepEqual(JSON.parse((await call('B', 'tabs')).text).map(row => row.tabId), [b]);
});

test('tabs still returns the first tab when the second closes during the first permission check', async t => {
  const { approve, open, call, chrome, advance } = await fixture(t);
  await approve('A', 'https://alpha.test');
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
  const { approve, open, call, chrome, advance, panel } = await fixture(t);
  await approve('A', 'https://alpha.test');
  await approve('A', 'https://beta.test');
  await open('A', 'https://alpha.test/first');
  advance(1000);
  const second = await open('A', 'https://beta.test/second');
  const contains = chrome.permissions.contains;
  chrome.permissions.contains = async request => {
    if (request.origins.includes('https://beta.test/*')) {
      await panel('revoke', { session: 'A', origin: 'https://alpha.test' });
    }
    return contains(request);
  };
  assert.deepEqual(JSON.parse((await call('A', 'tabs')).text).map(row => row.tabId), [second]);
});

test('revoking one site preserves the other site and independent sessions', async t => {
  const { approve, open, call, chrome, panel, advance } = await fixture(t);
  await approve('A', 'https://alpha.test');
  await approve('A', 'https://beta.test');
  await approve('B', 'https://beta.test');
  const a = await open('A', 'https://alpha.test');
  const b = await open('B', 'https://beta.test');
  advance(1000);
  const both = await open('A', 'https://beta.test');
  advance(1000);
  await chrome.permissions.remove({ origins: ['https://alpha.test/*'] });
  assert.ok((await call('A', 'read', { tabId: a })).error);
  assert.match((await call('A', 'read', { tabId: both })).text, /\nok$/);
  assert.match((await call('B', 'read', { tabId: b })).text, /\nok$/);
  const blocked = await panel('block', { session: 'A', origin: 'https://beta.test' });
  assert.deepEqual(blocked.sessions.find(session => session.id === 'A').blocked, ['https://beta.test']);
  assert.ok((await call('A', 'read', { tabId: both })).error);
  assert.match((await call('B', 'read', { tabId: b })).text, /\nok$/);
  const unblocked = await panel('unblock', { session: 'A', origin: 'https://beta.test' });
  assert.deepEqual(unblocked.sessions.find(session => session.id === 'A').blocked, []);
  assert.ok((await call('A', 'open', { url: 'https://beta.test' })).error);
});

test('a long action starts a full pause when it finishes', async t => {
  const { approve, open, call, advance } = await fixture(t);
  await approve('A', 'https://alpha.test');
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
  const { approve, call, open, tabs, advance, panel } = await fixture(t);
  const origin = 'https://xn--rsum-bpad.xn--caf-dma';
  await approve('A', origin);
  for (const path of ['/docs/api/tokens', '/docs/api/secrets', '/design-tokens/tokens', '/usage/tokens']) {
    const id = await open('A', 'https://résumé.café' + path);
    assert.equal(tabs.get(id).url, origin + path);
    advance(1000);
  }
  for (const path of ['/settings/tokens', '/settings/%74okens', '/secrets', '/docs/api/tokens/private']) {
    assert.ok((await call('A', 'open', { url: origin + path })).error);
  }
  assert.ok((await call('A', 'open', { url: 'https://sub.résumé.café/docs/api/tokens' })).error);
  await panel('block', { session: 'A', origin });
  assert.ok((await call('A', 'open', { url: 'https://résumé.café/usage/tokens' })).error);
});

test('approved redirects update tab and read metadata without query or fragment, other redirects release the tab', async t => {
  const { approve, open, call, chrome, tabs, advance } = await fixture(t);
  await approve('A', 'https://alpha.test');
  await approve('A', 'https://beta.test');
  await approve('B', 'https://other.test');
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
  const { approve, open, call, tabs, advance } = await fixture(t);
  await approve('A', 'https://alpha.test');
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
  const { approve, open, call, tabs, advance, panel } = await fixture(t);
  await approve('A', 'https://alpha.test');
  await approve('A', 'https://beta.test');
  await approve('B', 'https://alpha.test');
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
  await panel('revoke', { session: 'A', origin: 'https://alpha.test' });
  assert.ok((await call('A', 'close_tab', { tabId: revoked })).error);
  assert.ok(tabs.has(revoked));
});

test('a slow tab never blocks another session or changes the selected tab', { timeout: 3000 }, async t => {
  const { approve, open, call, chrome, tabs, advance } = await fixture(t);
  const site = 'https://alpha.test';
  await approve('A', site);
  await approve('B', site);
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
  const { approve, open, call, chrome, port, advance } = await fixture(t);
  await approve('A', 'https://alpha.test');
  await approve('B', 'https://alpha.test');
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

test('new-window links open only approved destinations in the same session group', async t => {
  const { approve, open, call, chrome, tabs, advance } = await fixture(t);
  await approve('A', 'https://alpha.test');
  await approve('A', 'https://beta.test');
  await approve('B', 'https://other.test');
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
  const { approve, call, port, chrome, windows } = await fixture(t);
  await approve('A', 'https://alpha.test');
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
  assert.deepEqual(details.target, name === 'hidden' ? ['hidden', args.name] : ['json', args.index, args.path ?? []]);
  if (choice === undefined) chrome.windows.onRemoved.emit(popup.id);
  else assert.equal(send('choose'), true);
  const response = await result;
  assert.ok(dismissed);
  return response;
}

test('remember both answers across clients, isolate sites and clear only one site', async t => {
  const storage = {};
  const env = await fixture(t, storage);
  const { approve, open, advance, call, panel } = env;
  const site = 'https://alpha.test';
  await approve('A', site);
  const tabId = await open('A', site);
  advance(1000);
  const args = { tabId, name: 'code' };
  assert.equal((await requestDecision(env, 'A', 'hidden', args, true)).text, 'approved data');
  const other = { tabId, name: 'other' };
  assert.ok((await requestDecision(env, 'A', 'hidden', other, false)).error);
  assert.ok((await call('A', 'hidden', other)).error);
  await approve('B', site);
  const second = await open('B', site);
  advance(1000);
  assert.equal((await call('B', 'hidden', { ...args, tabId: second })).text, 'approved data');
  await approve('B', 'https://beta.test');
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
  await env.approve('A', site);
  await env.approve('B', site);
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
  await env.approve('A', site);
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
  await env.approve('A', 'https://alpha.test');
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
