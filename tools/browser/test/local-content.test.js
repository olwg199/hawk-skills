import test from 'node:test';
import assert from 'node:assert/strict';
import { actOnPage } from '../extension/content.js';

function page(t) {
  const nodes = [];
  const origin = 'https://alpha.test';
  const previous = new Map();
  for (const key of ['window', 'location', 'document', 'Node', 'NodeFilter', 'getComputedStyle', 'hawkBrowserReadTarget', 'hawkBrowserMaskedFields',
    'HTMLFormElement', 'KeyboardEvent', 'PointerEvent', 'MouseEvent', 'hawkBrowserTargets', 'hawkBrowserCursor']) {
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

test('Enter activates the submit button without bypassing its cancellation', async t => {
  const { nodes, submitter, events, run } = actionPage(t);
  nodes.push(submitter);
  assert.equal((await run()).text, 'Pressed Enter');
  assert.equal(events.includes('button click'), true);
  assert.equal(events.includes('submit'), false);
});

test('Enter does not submit two text fields without a button', async t => {
  const { nodes, field, events, run } = actionPage(t);
  nodes.push(Object.create(field));
  assert.equal((await run()).text, 'Pressed Enter');
  assert.equal(events.includes('submit'), false);
});

test('Enter still submits a single text field without a button', async t => {
  const { events, run } = actionPage(t);
  assert.equal((await run()).text, 'Pressed Enter');
  assert.equal(events.at(-1), 'submit');
});

for (const type of ['range', 'color']) {
  test('Enter on ' + type + ' does not submit the form', async t => {
    const { events, run } = actionPage(t, type);
    assert.equal((await run()).text, 'Pressed Enter');
    assert.equal(events.includes('submit'), false);
  });
}

for (const event of ['keydown', 'mouseover', 'mouseup']) {
  test('a changed target on ' + event + ' stops activation', async t => {
    const { field, events, run } = actionPage(t);
    field.renameOn = event;
    const result = await run(event === 'keydown' ? 'press' : 'click');
    assert.match(result.error, /Target changed/);
    assert.equal(events.includes('click') || events.includes('submit'), false);
    if (event === 'mouseover') assert.equal(events.includes('pointerdown'), false);
  });
}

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

for (const [href, result] of [
  ['https://alpha.test/report.pdf', { openUrl: 'https://alpha.test/report.pdf' }],
  ['blob:https://alpha.test/1', { text: 'Clicked' }],
  ['data:text/plain,hi', { text: 'Clicked' }],
]) {
  test('only download accepts a download link to ' + href, async t => {
    const { field, events, run } = linkPage(t, href);
    field.hasAttribute = attr => attr === 'download';
    assert.ok((await run('click')).error);
    assert.equal(events.includes('click'), false);
    assert.deepEqual(await run('download'), result);
    assert.equal(events.includes('click'), !result.openUrl);
  });
}

test('a link with the same caption and a new destination is not clicked', async t => {
  const { field, events, run } = linkPage(t, 'https://alpha.test/first');
  const dispatch = field.dispatchEvent.bind(field);
  field.dispatchEvent = event => {
    if (event.type === 'mouseover') field.href = location.href + 'second';
    return dispatch(event);
  };
  assert.match((await run('click')).error, /Target changed/);
  assert.equal(events.includes('pointerdown'), false);
  assert.equal(events.includes('click'), false);
});

test('click reveals a target clipped by an inner panel', async t => {
  const { field, events, run } = actionPage(t);
  let clipped = true;
  field.scrollIntoView = () => { clipped = false; };
  document.elementFromPoint = () => clipped ? document.body : field;
  assert.equal((await run('click')).text, 'Clicked');
  assert.equal(events.at(-1), 'click');
});

test('click still refuses an overlay after scrolling', async t => {
  const { events, run } = actionPage(t);
  document.elementFromPoint = () => document.body;
  assert.equal((await run('click')).error, 'Click cancelled');
  assert.equal(events.includes('click'), false);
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

test('upload opens a hidden file field directly', async t => {
  const { field } = actionPage(t, 'file');
  let clicks = 0;
  Object.assign(field, {
    matches: selector => selector === 'input[type="file"]',
    closest: () => null,
    checkVisibility: () => false,
    click() { clicks++; }
  });
  assert.deepEqual(await actOnPage('upload', { selector: '#file' }, location.origin), { text: 'Clicked' });
  assert.equal(clicks, 1);
  assert.ok((await actOnPage('click', { selector: '#file' }, location.origin)).error);
  assert.equal(clicks, 1);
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
