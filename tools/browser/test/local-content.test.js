import test from 'node:test';
import assert from 'node:assert/strict';
import { actOnPage } from '../extension/content.js';

function page(t) {
  const nodes = [];
  const origin = 'https://alpha.test';
  const previous = new Map();
  for (const key of ['window', 'location', 'document', 'Node', 'NodeFilter', 'getComputedStyle', 'hawkBrowserReadTarget', 'hawkBrowserMaskedFields',
    'HTMLFormElement', 'KeyboardEvent', 'PointerEvent', 'MouseEvent', 'hawkBrowserTargets', 'hawkBrowserPendingActions', 'hawkBrowserSubmitGuards']) {
    previous.set(key, globalThis[key]);
  }
  t.after(() => {
    for (const [key, value] of previous) {
      if (value === undefined) delete globalThis[key];
      else globalThis[key] = value;
    }
  });
  globalThis.window = new EventTarget();
  window.top = window;
  globalThis.location = { origin, href: origin + '/' };
  globalThis.getComputedStyle = node => ({ webkitTextSecurity: node.mask ?? 'none' });
  globalThis.document = {
    body: { innerText: '' },
    querySelectorAll(selector) { return selector === 'iframe' ? [] : nodes; }
  };
  const field = {
    name: 'code', type: 'hidden', isConnected: true,
    matches(selector) { return selector.includes('input[type="' + this.type + '"]'); },
    closest() { return null; },
    checkVisibility() { return false; },
    get value() { throw Error('Unexpected read'); },
    get textContent() { throw Error('Unexpected read'); }
  };
  nodes.push(field);
  const read = (approved = false) => actOnPage('hidden', { name: field.name }, origin, approved);
  const json = (approved = false) => actOnPage('json', { index: 0, path: ['token'] }, origin, approved);
  return { field, nodes, read, json };
}

test('hidden value is accessed only after approval, even for code', async t => {
  const { field, read } = page(t);
  assert.deepEqual(await read(), { ready: true });
  Object.defineProperty(field, 'value', { value: 'fixture' });
  assert.deepEqual(await read(true), { text: 'fixture' });
  assert.ok((await read(true)).error);
});

test('a masked field stays unavailable after reveal', async t => {
  const { field, read } = page(t);
  field.type = 'password';
  assert.ok((await read()).error);
  field.type = 'text';
  assert.ok((await read()).error);
});

test('CSS masking added during approval prevents the read', async t => {
  const { field, read } = page(t);
  Object.defineProperty(field, 'value', { value: 'fixture' });
  assert.deepEqual(await read(), { ready: true });
  field.mask = 'disc';
  assert.ok((await read(true)).error);
});

test('JSON values are not read before consent and names do not determine access', async t => {
  const { field, json } = page(t);
  assert.deepEqual(await json(), { ready: true });
  Object.defineProperty(field, 'textContent', { value: '{"token":"fixture"}' });
  assert.deepEqual(await json(true), { text: '"fixture"' });
});

test('a replacement element cannot inherit the pending read', async t => {
  const { nodes, read } = page(t);
  assert.deepEqual(await read(), { ready: true });
  nodes[0] = Object.create(nodes[0], { value: { value: 'replacement' } });
  assert.ok((await read(true)).error);
});

function actionPage(t, type = 'text') {
  const { field, nodes } = page(t);
  const origin = location.origin;
  const events = [];
  const form = { isConnected: true };
  class Form {
    get action() { return origin; }
    requestSubmit() { events.push('submit'); }
  }
  Object.assign(globalThis, { HTMLFormElement: Form, KeyboardEvent: Event, MouseEvent: Event, PointerEvent: Event });
  Object.assign(window, { innerWidth: 800, innerHeight: 600, outerWidth: 800, outerHeight: 600 });
  Object.assign(field, {
    type, form, caption: 'Quantity',
    matches(selector) { return selector.split(', ').includes('input'); },
    closest(selector) { return selector.startsWith('button, input') ? this : null; },
    getAttribute(attr) { return attr === 'aria-label' ? this.caption : null; },
    hasAttribute() { return false; },
    querySelector() { return null; },
    checkVisibility() { return true; },
    getBoundingClientRect() { return { left: 50, top: 200, right: 150, bottom: 230, width: 100, height: 30 }; },
    contains(node) { return node === this; },
    scrollIntoView() {},
    focus() { document.activeElement = this; },
    dispatchEvent(event) {
      events.push(event.type);
      if (event.type === this.renameOn) this.caption = 'Different action';
      return true;
    }
  });
  Object.assign(document.body, {
    isConnected: true, checkVisibility: () => true, closest: () => null,
    matches: () => false, querySelectorAll: () => [field]
  });
  document.elementFromPoint = () => field;
  const submitter = {
    type: 'submit', form, hasAttribute: () => false, matches: () => false,
    click() { events.push('button click'); }
  };
  async function run(command = 'press') {
    const snapshot = await actOnPage('snapshot', {}, origin);
    const [{ selector }] = JSON.parse(snapshot.text);
    return actOnPage(command, { selector, key: 'Enter' }, origin);
  }
  return { field, nodes, submitter, events, run };
}

test('scroll moves the document directly and reports the actual distance at both edges', async t => {
  page(t);
  Object.assign(window, { innerWidth: 800, innerHeight: 600 });
  document.elementFromPoint = () => document.scrollingElement;
  document.scrollingElement = {
    isConnected: true, scrollHeight: 900, clientHeight: 600, scrollTop: 0,
    scrollBy({ top }) { this.scrollTop = Math.max(0, Math.min(300, this.scrollTop + top)); }
  };
  const scroll = async direction => JSON.parse((await actOnPage('scroll', { direction }, location.origin)).text);
  assert.deepEqual(await scroll('down'), { top: 300, delta: 300 });
  assert.deepEqual(await scroll('down'), { top: 300, delta: 0 });
  assert.deepEqual(await scroll('up'), { top: 0, delta: -300 });
});

test('press cancels when focus moves to another editable field before dispatch', async t => {
  const { field, run } = actionPage(t);
  const plan = await run();
  document.activeElement = Object.create(field);
  assert.ok((await actOnPage('verifyPress', { token: plan.token }, location.origin)).error);
});

test('Enter validates form origin and focuses input without bypassing checks', async t => {
  const { nodes, field, submitter, run } = actionPage(t);
  nodes.push(submitter);
  const plan = await run();
  assert.equal(plan.cdp, 'press');
  assert.equal(plan.key, 'Enter');
  assert.ok(plan.token);
  assert.deepEqual(await actOnPage('verifyPress', { token: plan.token }, location.origin), { ok: true });
  assert.deepEqual(await actOnPage('disarmSubmitGuard', { token: plan.token }, location.origin), { ok: true, blocked: false });
  assert.equal(document.activeElement, field);
  submitter.hasAttribute = attr => attr === 'formaction';
  submitter.formAction = 'https://evil.test/steal';
  assert.match((await run()).error, /External form destination/);
});

test('press supports extended keys with or without selector and protects masked active fields', async t => {
  const { field } = actionPage(t);
  document.activeElement = document.body;
  for (const key of ['Escape', 'Tab', 'Backspace', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight']) {
    const plan = await actOnPage('press', { key }, location.origin);
    assert.equal(plan.cdp, 'press');
    assert.equal(plan.key, key);
    assert.deepEqual(await actOnPage('verifyPress', { token: plan.token }, location.origin), { ok: true });
  }
  assert.ok((await actOnPage('press', { key: 'Enter' }, location.origin)).error);
  field.mask = 'disc';
  document.activeElement = field;
  assert.ok((await actOnPage('press', { key: 'Tab' }, location.origin)).error);
});

test('verifyClick stops activation if hover renames target, swaps href or covers it', async t => {
  const { field, run } = actionPage(t);
  const okPrep = await run('click');
  assert.equal(okPrep.cdp, 'click');
  assert.deepEqual(await actOnPage('verifyClick', { token: okPrep.token }, location.origin), { ok: true, guarded: true });
  assert.deepEqual(await actOnPage('disarmSubmitGuard', { token: okPrep.token }, location.origin), { ok: true, blocked: false });
  const coveredPrep = await run('click');
  document.elementFromPoint = () => document.body;
  assert.equal((await actOnPage('verifyClick', { token: coveredPrep.token }, location.origin)).error, 'Click cancelled');
  document.elementFromPoint = () => field;
  const renamedPrep = await run('click');
  field.caption = 'Different action';
  assert.match((await actOnPage('verifyClick', { token: renamedPrep.token }, location.origin)).error, /Target changed/);
  const swappedPrep = await run('click');
  field.href = location.href + 'next';
  assert.match((await actOnPage('verifyClick', { token: swappedPrep.token }, location.origin)).error, /Target changed/);
});

function linkPage(t, href) {
  const client = actionPage(t);
  const { field } = client;
  document.baseURI = location.href;
  document.querySelector = () => null;
  field.href = href;
  field.matches = selector => selector.split(', ').includes('a[href]');
  field.closest = selector => selector === 'a[href]' ? field : null;
  field.getAttribute = attr => ({ href: field.href, 'aria-label': field.caption })[attr] ?? null;
  return client;
}

for (const [href, expected] of [
  ['https://alpha.test/report.pdf', { openUrl: 'https://alpha.test/report.pdf' }],
  ['blob:https://alpha.test/1', { cdp: 'click' }],
  ['data:text/plain,hi', { cdp: 'click' }],
]) {
  test('only download accepts a download link to ' + href, async t => {
    const { field, run } = linkPage(t, href);
    field.hasAttribute = attr => attr === 'download';
    assert.ok((await run('click')).error);
    const result = await run('download');
    if (expected.openUrl) assert.deepEqual(result, expected);
    else assert.equal(result.cdp, 'click');
  });
}

test('a verified link reports navigation within the same document without exposing the URL', async t => {
  const { run } = linkPage(t, 'https://alpha.test/content');
  const { token } = await run('click');
  const origin = location.origin;
  assert.ok((await actOnPage('verifyClick', { token }, origin)).guarded);
  location.href = origin + '/content';
  assert.deepEqual(await actOnPage('disarmSubmitGuard', { token }, origin), { ok: true, blocked: false, navigated: true });
});

test('a link with the same caption and a new destination is stopped by verifyClick', async t => {
  const { field, run } = linkPage(t, 'https://alpha.test/first');
  const prep = await run('click');
  assert.equal(prep.cdp, 'click');
  field.href = location.href + 'second';
  assert.match((await actOnPage('verifyClick', { token: prep.token }, location.origin)).error, /Target changed/);
});

test('click reveals a target clipped by an inner panel', async t => {
  const { field, run } = actionPage(t);
  let clipped = true;
  field.scrollIntoView = () => { clipped = false; };
  document.elementFromPoint = () => clipped ? document.body : field;
  const prep = await run('click');
  assert.equal(prep.cdp, 'click');
  assert.ok(prep.x >= 50 && prep.x <= 150 && prep.y >= 200 && prep.y <= 230);
});

test('click still refuses an overlay after scrolling', async t => {
  const { run } = actionPage(t);
  document.elementFromPoint = () => document.body;
  assert.equal((await run('click')).error, 'Click cancelled');
});

test('snapshot and click work inside open Shadow DOM and same-origin iframes and skip cross-origin iframes', async t => {
  const { field } = actionPage(t);
  const shadowBtn = Object.assign(Object.create(field), {
    caption: 'Shadow Save',
    matches: selector => selector.split(', ').includes('button'),
    closest: () => null,
    getBoundingClientRect: () => ({ left: 10, top: 20, right: 90, bottom: 50, width: 80, height: 30 }),
    contains(node) { return node === this; },
  });
  const shadowRoot = {
    host: null,
    querySelectorAll: selector => selector === '*' || shadowBtn.matches(selector) ? [shadowBtn] : [],
    elementFromPoint: () => shadowBtn,
  };
  const shadowHost = {
    isConnected: true,
    parentElement: document.body,
    shadowRoot,
  };
  shadowRoot.host = shadowHost;
  shadowBtn.getRootNode = () => shadowRoot;
  const frameBtn = Object.assign(Object.create(field), {
    caption: 'Frame Submit',
    matches: selector => selector.split(', ').includes('button'),
    closest: () => null,
    getBoundingClientRect: () => ({ left: 15, top: 25, right: 95, bottom: 55, width: 80, height: 30 }),
    contains(node) { return node === this; },
  });
  const frameHits = [];
  const innerDoc = {
    location: { origin: location.origin, href: location.origin + '/frame' },
    defaultView: { innerWidth: 300, innerHeight: 200, getComputedStyle: globalThis.getComputedStyle },
    elementFromPoint: (x, y) => {
      frameHits.push({ x, y });
      return x >= 15 && x <= 95 && y >= 25 && y <= 55 ? frameBtn : null;
    },
    body: {
      isConnected: true,
      querySelectorAll: selector => selector === '*' || frameBtn.matches(selector) ? [frameBtn] : [],
    },
  };
  frameBtn.ownerDocument = innerDoc;
  frameBtn.parentElement = innerDoc.body;
  frameBtn.getRootNode = () => innerDoc;
  const sameOriginFrame = {
    localName: 'iframe', isConnected: true, parentElement: document.body, src: location.origin + '/frame', clientLeft: 2, clientTop: 2,
    checkVisibility: () => true, closest: () => null,
    getBoundingClientRect: () => ({ left: 100, top: 100, right: 400, bottom: 300, width: 300, height: 200 }),
    contentDocument: innerDoc, contentWindow: innerDoc.defaultView,
  };
  const crossOriginFrame = {
    localName: 'iframe', isConnected: true, src: 'https://other.test/embed',
    checkVisibility: () => true, closest: () => null,
    getBoundingClientRect: () => ({ left: 0, top: 0, right: 100, bottom: 100, width: 100, height: 100 }),
    get contentDocument() { throw Error('SecurityError'); },
  };
  document.body.querySelectorAll = selector => selector === '*' ? [shadowHost, sameOriginFrame, crossOriginFrame] : [];
  const snap = JSON.parse((await actOnPage('snapshot', {}, location.origin)).text);
  assert.deepEqual(snap.map(item => item.name), ['Shadow Save', 'Frame Submit']);
  document.elementFromPoint = () => shadowHost;
  const shadowClick = await actOnPage('click', { selector: snap[0].selector }, location.origin);
  assert.equal(shadowClick.cdp, 'click');
  assert.ok(shadowClick.x >= 10 && shadowClick.x <= 90 && shadowClick.y >= 20 && shadowClick.y <= 50);
  document.elementFromPoint = () => sameOriginFrame;
  const frameClick = await actOnPage('click', { selector: snap[1].selector }, location.origin);
  assert.equal(frameClick.cdp, 'click');
  assert.ok(frameClick.x >= 117 && frameClick.x <= 197 && frameClick.y >= 127 && frameClick.y <= 157);
  assert.ok(frameHits.length > 0 && frameHits.every(({ x, y }) => x >= 15 && x <= 95 && y >= 25 && y <= 55));
});

test('SPA sibling insertion does not trigger false Target changed', async t => {
  const { field } = actionPage(t);
  const sibling = {};
  const parent = { children: [field] };
  field.parentElement = parent;
  const [{ selector }] = JSON.parse((await actOnPage('snapshot', {}, location.origin)).text);
  parent.children = [sibling, field];
  const prep = await actOnPage('click', { selector }, location.origin);
  assert.equal(prep.cdp, 'click');
});

for (const gap of ['', ' ']) {
  test('inline markup preserves ' + (gap ? 'a word boundary' : 'a single word'), async t => {
    const { field } = actionPage(t);
    field.matches = selector => selector.split(', ').includes('button');
    field.getAttribute = () => null;
    const span = Object.create(field);
    span.parentElement = field;
    globalThis.Node = { ELEMENT_NODE: 1 };
    globalThis.NodeFilter = { SHOW_ELEMENT: 1, SHOW_TEXT: 4 };
    globalThis.getComputedStyle = node => ({ display: node === span ? 'inline' : 'block' });
    document.title = 'Page';
    document.createTreeWalker = () => {
      const nodes = [
        { nodeValue: 'Down' + gap, parentElement: field },
        { nodeType: 1, localName: 'span' },
        { nodeValue: 'load', parentElement: span }
      ];
      return { nextNode: () => nodes.shift() };
    };
    const name = 'Down' + gap + 'load';
    const call = (command, args = {}) => actOnPage(command, args, location.origin);
    assert.ok((await call('read')).text.split('\n').includes(name));
    assert.equal(JSON.parse((await call('snapshot')).text)[0].name, name);
    assert.equal(JSON.parse((await call('find', { name })).text).length, 1);
    assert.equal((await call('wait', { text: name })).text, 'Found');
    assert.equal((await call('wait', { text: gap ? 'Download' : 'Down load' })).pending, true);
  });
}

test('select excludes options in a hidden group until the group is shown', async t => {
  const { field, events } = actionPage(t);
  const group = { display: 'none' };
  globalThis.getComputedStyle = node => ({ display: node.display ?? 'block', visibility: 'visible' });
  field.matches = selector => selector.split(', ').includes('select');
  Object.defineProperty(field, 'value', { value: 'blue' });
  field.selectedIndex = 0;
  field.options = ['Blue', 'Red'].map((label, index) => ({
    index, label, value: label.toLowerCase(), selected: index === 0,
    closest: selector => selector === 'optgroup' && index === 1 ? group : null,
    matches: () => false
  }));
  const snapshot = async () => JSON.parse((await actOnPage('snapshot', {}, location.origin)).text)[0];
  const { selector, state } = await snapshot();
  assert.deepEqual(state.options.map(option => option.name), ['Blue']);
  const select = () => actOnPage('select', { selector, value: 'red' }, location.origin);
  assert.ok((await select()).error);
  assert.equal(field.selectedIndex, 0);
  assert.deepEqual(events, []);
  group.display = 'block';
  assert.deepEqual((await snapshot()).state.options.map(option => option.name), ['Blue', 'Red']);
  assert.equal((await select()).text, 'Selected');
  assert.equal(field.selectedIndex, 1);
  assert.deepEqual(events, ['input', 'change']);
});

test('upload tags a hidden file field for CDP attachment without clicking it', async t => {
  const { field } = actionPage(t, 'file');
  const attrs = new Map();
  Object.assign(field, {
    matches: selector => selector === 'input[type="file"]',
    closest: () => null,
    checkVisibility: () => false,
    setAttribute: (k, v) => attrs.set(k, v),
    removeAttribute: k => attrs.delete(k),
  });
  const prep = await actOnPage('upload', { selector: '#file' }, location.origin);
  assert.equal(prep.cdp, 'uploadInput');
  assert.equal(prep.multiple, false);
  assert.equal(attrs.get('data-hawk-upload'), prep.token);
  await actOnPage('cleanupUpload', { token: prep.token }, location.origin);
  assert.equal(attrs.has('data-hawk-upload'), false);
  assert.ok((await actOnPage('click', { selector: '#file' }, location.origin)).error);
});

test('history moves only when this site has a page in that direction', async t => {
  actionPage(t);
  const moves = [];
  const move = direction => () => {
    moves.push(direction);
    return { committed: Promise.resolve(), finished: Promise.reject(Error('Aborted')) };
  };
  globalThis.navigation = { canGoBack: true, canGoForward: false, back: move('back'), forward: move('forward') };
  t.after(() => { delete globalThis.navigation; });
  assert.ok((await actOnPage('history', { direction: 'back' }, location.origin)).text);
  assert.ok((await actOnPage('history', { direction: 'forward' }, location.origin)).error);
  assert.deepEqual(moves, ['back']);
});
