import { actOnPage } from './content.js';
import { approvedUrl, pathRules, permitted } from './permissions.js';

export const useTabGroups = false;
export const idleDetachMs = 10000;
const maxCaptureHeight = 8000;
const keyDefinitions = {
  Enter: { key: 'Enter', code: 'Enter', keyCode: 13, text: '\r' },
  Escape: { key: 'Escape', code: 'Escape', keyCode: 27 },
  Tab: { key: 'Tab', code: 'Tab', keyCode: 9 },
  Backspace: { key: 'Backspace', code: 'Backspace', keyCode: 8 },
  ArrowUp: { key: 'ArrowUp', code: 'ArrowUp', keyCode: 38 },
  ArrowDown: { key: 'ArrowDown', code: 'ArrowDown', keyCode: 40 },
  ArrowLeft: { key: 'ArrowLeft', code: 'ArrowLeft', keyCode: 37 },
  ArrowRight: { key: 'ArrowRight', code: 'ArrowRight', keyCode: 39 },
};

function screenshotFailure(error) {
  const message = error?.message ?? '';
  if (/another debugger|already attached/i.test(message)) return 'debugger already attached';
  if (/not attached|detached/i.test(message)) return 'debugger disconnected';
  if (/permission|all_urls|activeTab|access denied|disabled/i.test(message)) return 'access denied';
  if (/No (tab|window) with id/i.test(message)) return 'tab or window closed';
  if (/cannot be edited|dragging/i.test(message)) return 'tab unavailable';
  return 'Chrome API error';
}

async function releaseDebugger(target) {
  try {
    await chrome.debugger.detach(target);
    return true;
  } catch (error) {
    if (/not attached|No tab with id/i.test(error.message)) return true;
    try {
      await chrome.debugger.detach(target);
      return false;
    } catch (retryError) {
      if (/not attached|No tab with id/i.test(retryError.message)) return false;
      throw retryError;
    }
  }
}

function urlOrigin(value) {
  try {
    const url = new URL(value);
    return url.origin !== 'null' ? url.origin : '';
  } catch {
    return '';
  }
}

function isSameOrSubdomain(candidateOrigin, pageOrigin) {
  if (!candidateOrigin) return false;
  if (candidateOrigin === pageOrigin) return true;
  let candidateUrl, pageUrl;
  try {
    candidateUrl = new URL(candidateOrigin);
    pageUrl = new URL(pageOrigin);
  } catch {
    return false;
  }
  if (candidateUrl.protocol !== 'https:' || candidateUrl.port || pageUrl.protocol !== 'https:' || pageUrl.port) return false;
  const candidateHost = candidateUrl.hostname.replace(/\.+$/, '');
  const pageHost = pageUrl.hostname.replace(/\.+$/, '');
  return candidateHost.endsWith('.' + pageHost) || pageHost.endsWith('.' + candidateHost);
}

function downloadedFrom(item, origin, client, tabUrls) {
  if (item.byExtensionId) return false;
  const itemOrigin = urlOrigin(item.url);
  const finalOrigin = item.finalUrl ? urlOrigin(item.finalUrl) : '';
  if ((itemOrigin && client.isBlocked(itemOrigin)) || (finalOrigin && client.isBlocked(finalOrigin))) return false;
  if (item.url.startsWith('blob:')) return itemOrigin === origin;
  const refOrigin = item.referrer ? urlOrigin(item.referrer) : '';
  if (refOrigin && client.isBlocked(refOrigin)) return false;
  if (!refOrigin || refOrigin === origin) return true;
  if (!tabUrls.has(item.url) && !tabUrls.has(item.finalUrl)) return false;
  return isSameOrSubdomain(refOrigin, origin) || isSameOrSubdomain(itemOrigin, origin) || isSameOrSubdomain(finalOrigin, origin);
}

function findNodeByAttribute(node, attrName, attrValue, allowedFrames) {
  if (!node || typeof node !== 'object') return;
  const attrs = node.attributes;
  if (Array.isArray(attrs)) {
    for (let index = 0; index + 1 < attrs.length; index += 2) {
      if (attrs[index] === attrName && attrs[index + 1] === attrValue) return node.backendNodeId;
    }
  }
  for (const child of node.children ?? []) {
    const match = findNodeByAttribute(child, attrName, attrValue, allowedFrames);
    if (match !== undefined) return match;
  }
  for (const shadow of node.shadowRoots ?? []) {
    const match = findNodeByAttribute(shadow, attrName, attrValue, allowedFrames);
    if (match !== undefined) return match;
  }
  if (node.contentDocument && allowedFrames?.has(node.frameId)) {
    return findNodeByAttribute(node.contentDocument, attrName, attrValue, allowedFrames);
  }
}

function allowedFrameIds(frameTree, origin) {
  const ids = new Set();
  const root = frameTree?.frame;
  if (!root?.id) return ids;
  if (root.securityOrigin !== undefined && root.securityOrigin !== origin) return ids;
  ids.add(root.id);
  const walk = node => {
    for (const child of node.childFrames ?? []) {
      const frame = child.frame;
      if (!frame || frame.securityOrigin !== origin) continue;
      ids.add(frame.id);
      walk(child);
    }
  };
  walk(frameTree);
  return ids;
}

const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const randomBetween = (min, max) => min + Math.floor(Math.random() * (max - min + 1));

function createQueue() {
  let last = Promise.resolve();
  return task => {
    const result = last.then(task);
    last = result.then(() => undefined, () => undefined);
    return result;
  };
}

function untouchedBlank(tab, destination, fresh = false) {
  return tab.windowId === destination && !tab.pinned && (tab.url === 'about:blank' || (fresh && !tab.url)) &&
    (!tab.pendingUrl || tab.pendingUrl === 'about:blank');
}

function navigationUrl(tab, current = tab.url) {
  if ((!current || current === 'about:blank') && tab.status === 'loading' && tab.pendingUrl) return tab.pendingUrl;
  return current;
}

function metadata(tab, url) {
  return { tabId: tab.id, origin: url.origin, url: url.origin + url.pathname, title: (tab.title || '').slice(0, 300) };
}

export function createWorkspace(clients, decisions) {
  let windowId;
  let creatingWindow;
  let spareTab;
  const withDownloads = createQueue();
  const tabQueues = new Map();
  const attachedTabs = new Map();
  const attachingTabs = new Map();
  const detachingTabs = new Map();
  const cursors = new Map();
  let platformOs;
  const captures = new Map();
  const preparing = new Map();
  const closing = new Set();
  let stopGeneration = 0;

  async function getPlatformOs() {
    if (platformOs) return platformOs;
    try {
      const info = await chrome.runtime.getPlatformInfo?.();
      platformOs = info?.os || 'unknown';
    } catch {
      platformOs = 'unknown';
    }
    return platformOs;
  }

  function queueFor(tabId) {
    let queue = tabQueues.get(tabId);
    if (!queue) {
      queue = createQueue();
      tabQueues.set(tabId, queue);
    }
    return queue;
  }

  function startDetach(tabId) {
    const detaching = releaseDebugger({ tabId }).then(
      ok => ok,
      () => {
        attachedTabs.set(tabId, { timer: undefined });
        return false;
      }
    ).finally(() => {
      if (detachingTabs.get(tabId) === detaching) detachingTabs.delete(tabId);
    });
    detachingTabs.set(tabId, detaching);
    return detaching;
  }

  function detachTab(tabId) {
    const pendingAttach = attachingTabs.get(tabId);
    if (pendingAttach) {
      pendingAttach.cancelled = true;
      return pendingAttach.done.then(() => !attachedTabs.has(tabId));
    }
    const entry = attachedTabs.get(tabId);
    if (!entry) return detachingTabs.get(tabId) ?? Promise.resolve(true);
    clearTimeout(entry.timer);
    attachedTabs.delete(tabId);
    return startDetach(tabId);
  }

  async function attachTab(tabId) {
    while (attachingTabs.has(tabId)) await attachingTabs.get(tabId).done;
    let finishPending;
    const pending = { cancelled: false, done: new Promise(resolve => { finishPending = resolve; }) };
    attachingTabs.set(tabId, pending);
    try {
      while (detachingTabs.has(tabId)) await detachingTabs.get(tabId);
      if (pending.cancelled) throw Error('Tab released');
      const existing = attachedTabs.get(tabId);
      if (existing) {
        clearTimeout(existing.timer);
        existing.timer = undefined;
        return existing;
      }
      await chrome.debugger.attach({ tabId }, '1.3');
      if (pending.cancelled) {
        await startDetach(tabId);
        throw Error('Tab released');
      }
      const entry = { timer: undefined };
      attachedTabs.set(tabId, entry);
      return entry;
    } finally {
      if (attachingTabs.get(tabId) === pending) attachingTabs.delete(tabId);
      finishPending();
    }
  }

  async function finishTabDebugger(tabId, keepAttached, expectedSession) {
    const entry = attachedTabs.get(tabId);
    if (!entry || entry !== expectedSession) return true;
    if (!keepAttached) return detachTab(tabId);
    clearTimeout(entry.timer);
    const timer = setTimeout(() => {
      void queueFor(tabId)(() => {
        if (attachedTabs.get(tabId) === entry && entry.timer === timer) return detachTab(tabId);
      });
    }, idleDetachMs);
    entry.timer = timer;
    return true;
  }

  function withTabDebugger(tabId, task, { current, cancelled, expired, cancelResult = { error: 'Cancelled' } }) {
    let aborted = false;
    let active = false;
    let abortResult;
    const onAbort = async result => {
      if (!aborted) {
        aborted = true;
        abortResult = result;
      }
      if (active) await detachTab(tabId);
      return abortResult;
    };
    const aborts = [cancelled.then(() => onAbort(cancelResult))];
    if (expired) aborts.push(expired.then(onAbort));
    const queued = queueFor(tabId)(async () => {
      if (aborted) return abortResult;
      if (!current()) return { error: 'Tab released.' };
      active = true;
      let session;
      let keep = false;
      try {
        session = await Promise.race([attachTab(tabId), ...aborts]);
        if (aborted) return abortResult;
        if (!current()) return { error: 'Tab released.' };
        const send = (command, options) => chrome.debugger.sendCommand({ tabId }, command, options);
        const result = await Promise.race([task(send, session), ...aborts]);
        if (aborted) return abortResult;
        keep = result && !result.error && current();
        return result;
      } catch (error) {
        if (!aborted) throw error;
        return abortResult;
      } finally {
        active = false;
        if (aborted) await detachTab(tabId);
        else if (session) await finishTabDebugger(tabId, keep, session);
      }
    });
    return Promise.race([queued, ...aborts]);
  }

  async function withFocusEmulation(send, tabId, session, fn) {
    await send('Emulation.setFocusEmulationEnabled', { enabled: true });
    try {
      return await fn();
    } finally {
      if (attachedTabs.get(tabId) === session) {
        try { await send('Emulation.setFocusEmulationEnabled', { enabled: false }); } catch {}
      }
    }
  }

  async function cdpMove(send, tabId, toX, toY, current) {
    const start = cursors.get(tabId) ?? { x: randomBetween(240, 640), y: randomBetween(180, 440) };
    const dx = toX - start.x;
    const dy = toY - start.y;
    const distance = Math.hypot(dx, dy);
    const steps = distance < 40 ? 2 : randomBetween(3, 5);
    const perpScale = Math.min(distance * 0.12, 24) * (Math.random() < 0.5 ? -1 : 1);
    const ctrlX = (start.x + toX) / 2 + (distance ? (-dy / distance) * perpScale : 0);
    const ctrlY = (start.y + toY) / 2 + (distance ? (dx / distance) * perpScale : 0);
    for (let step = 1; step <= steps; step++) {
      if (!current()) return false;
      const t = step / steps;
      const inv = 1 - t;
      const x = step === steps ? toX : Math.round(inv * inv * start.x + 2 * inv * t * ctrlX + t * t * toX);
      const y = step === steps ? toY : Math.round(inv * inv * start.y + 2 * inv * t * ctrlY + t * t * toY);
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'none', buttons: 0 });
      if (step < steps) await pause(randomBetween(12, 26));
    }
    cursors.set(tabId, { x: toX, y: toY });
    return current();
  }

  async function finishActivation(send, tabId, session, current, result, text) {
    if (result?.blocked) return { error: result.blocked };
    if (result?.navigated) {
      const owned = () => current() && attachedTabs.get(tabId) === session;
      try {
        await withRendering(send, owned, () => pause(1000));
      } catch {
        if (!owned()) return { error: 'Tab released.' };
        return { text: text + '. Navigation started. Check the page.' };
      }
      if (!owned()) return { error: 'Tab released.' };
    }
    return { text };
  }

  async function cdpClick(send, tabId, session, plan, current, runScript) {
    const { x, y, token } = plan;
    if (!await cdpMove(send, tabId, x, y, current)) return { error: 'Tab released.' };
    await pause(randomBetween(16, 36));
    if (!current()) return { error: 'Tab released.' };
    const check = await runScript('verifyClick', { token });
    if (!current()) return { error: 'Tab released.' };
    if (check?.error || check?.openUrl) return check;
    if (!check?.ok) return { error: 'Click cancelled' };
    const disarm = () => runScript('disarmSubmitGuard', { token });
    let guarded = check.guarded;
    try {
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
      await pause(randomBetween(42, 95));
      if (!current() || attachedTabs.get(tabId) !== session) return { error: 'Tab released.' };
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1 });
      if (guarded && current()) {
        const disarmResult = await disarm();
        guarded = false;
        return await finishActivation(send, tabId, session, current, disarmResult, 'Clicked');
      }
    } finally {
      if (guarded && current()) {
        try { await disarm(); } catch {}
      }
    }
    return { text: 'Clicked' };
  }

  async function clickTarget(send, tabId, session, prep, current, runScript) {
    return withFocusEmulation(send, tabId, session, () =>
      cdpClick(send, tabId, session, prep, current, runScript)
    );
  }

  async function cdpKey(send, def, modifiers = 0, commands) {
    const base = {
      key: def.key,
      code: def.code,
      windowsVirtualKeyCode: def.keyCode,
      nativeVirtualKeyCode: def.keyCode,
      modifiers,
    };
    const down = { ...base, type: 'rawKeyDown' };
    if (def.text) {
      down.type = 'keyDown';
      down.text = def.text;
      down.unmodifiedText = def.text;
    }
    if (commands) down.commands = commands;
    await send('Input.dispatchKeyEvent', down);
    await pause(randomBetween(24, 58));
    await send('Input.dispatchKeyEvent', { ...base, type: 'keyUp' });
  }

  function stopCleanup() {
    stopGeneration++;
    closing.clear();
    spareTab = undefined;
    for (const tabId of new Set([...attachedTabs.keys(), ...attachingTabs.keys()])) void detachTab(tabId);
  }

  async function createWindow() {
    const generation = stopGeneration;
    const win = await chrome.windows.create({
      url: 'about:blank', focused: false, type: 'normal', width: 1280, height: 800
    });
    if (!Number.isInteger(win?.id) || win.incognito) throw Error('Agent window unavailable');
    windowId = win.id;
    if (generation === stopGeneration) spareTab = win.tabs?.[0];
  }

  async function openTab(client, value, live) {
    if (!live()) return { error: 'Session ended' };
    const url = approvedUrl(client, value);
    if (!url) return { error: 'Site or URL not allowed.' };
    if (!await permitted(client, url.origin, live)) return { error: 'Chrome has not granted access to this site.' };
    const generation = stopGeneration;
    const opening = windowId === undefined;
    if (opening) {
      creatingWindow ??= createWindow().finally(() => { creatingWindow = undefined; });
      await creatingWindow;
    }
    const destination = windowId;
    const allowed = () => live() && !client.isBlocked(url.origin) && destination !== undefined && windowId === destination;
    const spare = spareTab;
    let tab;
    if (spare) {
      const current = opening && allowed() ? spare : await chrome.tabs.get(spare.id);
      if (!allowed()) {
        if (spareTab === spare && generation === stopGeneration && current &&
            current.groupId === spare.groupId && untouchedBlank(current, destination, opening)) {
          spareTab = undefined;
          await chrome.tabs.remove(spare.id);
        }
        return { error: 'Session ended' };
      }
      if (spareTab === spare) {
        spareTab = undefined;
        if (opening || (untouchedBlank(current, destination) && current.groupId === spare.groupId)) tab = current;
      }
    }
    if (!allowed()) return { error: 'Session ended' };
    const reused = !!tab && !opening;
    tab ??= await chrome.tabs.create({ windowId: destination, url: 'about:blank', active: false });
    if (tab.windowId !== destination) return { error: 'Tab released.' };
    const candidate = { group: tab.groupId, loadObserved: tab.status === 'complete' };
    preparing.set(tab.id, candidate);
    let prepared = false;
    try {
      const deadline = performance.now() + 2000;
      while (true) {
        const current = await chrome.tabs.get(tab.id);
        if (preparing.get(tab.id) !== candidate || current.groupId !== candidate.group ||
            !untouchedBlank(current, destination, !reused)) return { error: 'Tab released.' };
        const timedOut = current.status === 'loading' && performance.now() >= deadline;
        if (!allowed() || timedOut) {
          return { error: timedOut ? 'Initial tab is still loading.' : 'Tab released.' };
        }
        if (current.status !== 'loading') break;
        await new Promise(resolve => setTimeout(resolve, 25));
      }
      candidate.loadObserved = true;
      let group = chrome.tabGroups.TAB_GROUP_ID_NONE;
      if (useTabGroups) {
        candidate.group = undefined;
        group = await chrome.tabs.group(client.group === undefined
          ? { tabIds: [tab.id], createProperties: { windowId: destination } }
          : { tabIds: [tab.id], groupId: client.group });
        candidate.group = group;
        if (preparing.get(tab.id) === candidate && allowed() && client.group === undefined) {
          await chrome.tabGroups.update(group, { title: client.label + ' · ' + client.id.slice(0, 4), color: client.color });
        }
      }
      const grouped = await chrome.tabs.get(tab.id);
      const canNavigate = await permitted(client, url.origin, allowed);
      if (preparing.get(tab.id) !== candidate || grouped.groupId !== group ||
          !untouchedBlank(grouped, destination, !reused)) return { error: 'Tab released.' };
      if (!canNavigate || !allowed()) {
        return { error: 'Tab released.' };
      }
      client.group = group;
      prepared = true;
    } finally {
      try {
        if (!prepared && preparing.get(tab.id) === candidate) {
          const latest = await chrome.tabs.get(tab.id);
          if (generation === stopGeneration && preparing.get(tab.id) === candidate && latest &&
              latest.groupId === candidate.group && untouchedBlank(latest, destination, !reused)) await chrome.tabs.remove(tab.id);
        }
      } finally {
        preparing.delete(tab.id);
      }
    }
    client.tabs.set(tab.id, url.origin);
    try {
      await chrome.tabs.update(tab.id, { url: url.href });
    } catch (error) {
      try {
        const latest = await chrome.tabs.get(tab.id);
        if (generation === stopGeneration && client.tabs.has(tab.id) && latest && latest.groupId === client.group &&
            untouchedBlank(latest, destination)) await chrome.tabs.remove(tab.id);
      } finally {
        client.tabs.delete(tab.id);
      }
      throw error;
    }
    if (live()) {
      const opened = { tabId: tab.id, domain: url.hostname };
      if (client.pending.action) client.pending.audit.opened = opened;
      else Object.assign(client.pending.audit, opened);
    }
    return { text: JSON.stringify({ tabId: tab.id, origin: url.origin }) };
  }

  function track(client, tab, changedUrl) {
    if (!client.tabs.has(tab.id)) return;
    const url = approvedUrl(client, navigationUrl(tab, changedUrl));
    if (!url || tab.pinned || tab.windowId !== windowId || tab.groupId !== client.group ||
        (tab.pendingUrl && !approvedUrl(client, tab.pendingUrl))) {
      client.tabs.delete(tab.id);
      void detachTab(tab.id);
      decisions.dismissStale();
      return;
    }
    const previous = client.tabs.get(tab.id);
    client.tabs.set(tab.id, url.origin);
    if (previous !== url.origin) {
      void detachTab(tab.id);
      decisions.dismissStale();
    }
    return url;
  }

  async function listTabs(client, live) {
    const groupId = client.group;
    if (!client.tabs.size || groupId === undefined || windowId === undefined) return { text: '[]' };
    const owned = new Map(client.tabs);
    const tabs = await chrome.tabs.query({ windowId, groupId });
    const byId = new Map(tabs.map(tab => [tab.id, tab]));
    const rows = [];
    for (const [id, origin] of owned) {
      const tab = byId.get(id);
      if (!tab || client.tabs.get(id) !== origin) continue;
      const url = track(client, tab);
      if (!url || !await permitted(client, url.origin, live)) continue;
      rows.push(tab.pendingUrl || tab.status !== 'complete' ? { tabId: id, origin: url.origin, loading: true } : metadata(tab, url));
    }
    return { text: JSON.stringify(rows.filter(row => client.tabs.get(row.tabId) === row.origin)) };
  }

  chrome.debugger.onDetach.addListener(({ tabId }) => {
    const entry = attachedTabs.get(tabId);
    if (entry) {
      clearTimeout(entry.timer);
      attachedTabs.delete(tabId);
    }
    const activeCapture = captures.get(tabId);
    if (activeCapture) {
      activeCapture.detached = true;
      activeCapture.cancel('debugger disconnected');
    }
  });

  async function withRendering(send, current, render, audit) {
    const step = (command, options) => {
      if (!current()) throw Error('Tab released');
      if (audit) audit.stage = command;
      return send(command, options);
    };
    await step('Page.enable');
    await step('Page.startScreencast', { format: 'jpeg', quality: 1, maxWidth: 50, maxHeight: 50 });
    try {
      return await render(step);
    } finally {
      if (current()) {
        try { await send('Page.stopScreencast'); } catch {}
      }
    }
  }

  async function captureTab(send, fullPage, current, audit) {
    return withRendering(send, current, async step => {
      const options = { format: 'jpeg', quality: 85, fromSurface: true, captureBeyondViewport: fullPage };
      if (fullPage) {
        const { cssContentSize: { width, height } } = await step('Page.getLayoutMetrics');
        options.clip = { x: 0, y: 0, width, height: Math.min(height, maxCaptureHeight), scale: 1 };
      }
      return await step('Page.captureScreenshot', options);
    }, audit);
  }

  async function upload(client, tab, origin, live, files, runScript, cancelled) {
    if (!await chrome.extension.isAllowedFileSchemeAccess()) {
      return { error: 'Ask the owner to turn on "Allow access to file URLs" for HawkBrowser in chrome://extensions.' };
    }
    const timeout = AbortSignal.timeout(15000);
    const expired = new Promise(resolve => {
      timeout.onabort = () => resolve({ error: 'Upload timed out. Check the page.' });
    });
    const current = () => !timeout.aborted && live() && client.tabs.get(tab.id) === origin && !client.isBlocked(origin);
    try {
      if (!current()) return { error: 'Tab released.' };
      const prep = await runScript('upload');
      if (!current()) return { error: 'Tab released.' };
      if (!prep || prep.error) return prep ?? { error: 'Page did not respond.' };
      if (prep.openUrl) return { error: 'The target is a link, not a file picker.' };
      if (prep.cdp === 'uploadInput') {
        try {
          if (files.length > 1 && !prep.multiple) return { error: 'This field accepts one file.' };
          return await withTabDebugger(tab.id, async send => {
            const [{ frameTree }, { root }] = await Promise.all([
              send('Page.getFrameTree'),
              send('DOM.getDocument', { depth: -1, pierce: true }),
            ]);
            if (!current()) return { error: 'Tab released.' };
            const allowedFrames = allowedFrameIds(frameTree, origin);
            if (!allowedFrames.size) return { error: 'File input not found.' };
            const backendNodeId = findNodeByAttribute(root, 'data-hawk-upload', prep.token, allowedFrames);
            if (backendNodeId === undefined) return { error: 'File input not found.' };
            await send('DOM.setFileInputFiles', { files, backendNodeId });
            return { text: 'Files attached: ' + files.length + '. Check the page.' };
          }, { current, cancelled, expired, cancelResult: { error: 'Upload cancelled.' } });
        } finally {
          if (client.tabs.get(tab.id) === origin && !client.isBlocked(origin)) {
            await runScript('cleanupUpload', { token: prep.token });
          }
        }
      }
      let onEvent;
      let finishWait;
      const opened = new Promise(resolve => {
        finishWait = resolve;
        onEvent = (source, event, chooser) => {
          if (source.tabId === tab.id && event === 'Page.fileChooserOpened') resolve(chooser);
        };
      });
      chrome.debugger.onEvent.addListener(onEvent);
      try {
        return await withTabDebugger(tab.id, async (send, session) => {
          await send('Page.enable');
          await send('Page.setInterceptFileChooserDialog', { enabled: true });
          try {
            const clicked = await clickTarget(send, tab.id, session, prep, current, runScript);
            if (!clicked || clicked.error) return clicked ?? { error: 'Page did not respond.' };
            if (clicked.openUrl) return { error: 'The target is a link, not a file picker.' };
            const chooser = await Promise.race([opened, pause(5000)]);
            if (!current()) return { error: 'Tab released.' };
            if (!chooser) return { error: 'No file picker opened. Check the page.' };
            const { frameTree } = await send('Page.getFrameTree');
            if (!current()) return { error: 'Tab released.' };
            if (chooser.backendNodeId === undefined || !allowedFrameIds(frameTree, origin).has(chooser.frameId)) {
              return { error: 'This file picker is not supported.' };
            }
            if (files.length > 1 && chooser.mode === 'selectSingle') return { error: 'This field accepts one file.' };
            if (!current()) return { error: 'Tab released.' };
            await send('DOM.setFileInputFiles', { files, backendNodeId: chooser.backendNodeId });
            return { text: 'Files attached: ' + files.length + '. Check the page.' };
          } finally {
            if (attachedTabs.get(tab.id) === session) {
              try { await send('Page.setInterceptFileChooserDialog', { enabled: false }); } catch {}
            }
          }
        }, { current, cancelled, expired, cancelResult: { error: 'Upload cancelled.' } });
      } finally {
        finishWait(null);
        chrome.debugger.onEvent.removeListener(onEvent);
      }
    } catch (error) {
      if (error?.message === 'Tab released') return { error: 'Tab released.' };
      return { error: `Upload failed: ${screenshotFailure(error)}.` };
    } finally {
      timeout.onabort = null;
    }
  }

  async function downloadByUrl(client, urlValue, current, cancelled) {
    const url = approvedUrl(client, urlValue);
    if (!url || !await permitted(client, url.origin, current)) return { error: 'Site or URL not allowed.' };
    const id = await Promise.race([chrome.downloads.download({ url: urlValue }), cancelled, pause(15000)]);
    if (!current()) return { error: 'Tab released.' };
    if (id === undefined) return { error: 'No download started. Check the page. Chrome may be waiting for the owner to allow several downloads from this site.' };
    return { id };
  }

  async function startDownload(client, tab, origin, current, clickCurrent, runScript, cancelled) {
    let onCreated;
    let onDownload;
    const created = new Promise(resolve => {
      const tabUrls = new Set();
      const pending = [];
      onCreated = item => {
        if (!current()) return;
        if (downloadedFrom(item, origin, client, tabUrls)) resolve(item.id);
        else pending.push(item);
      };
      onDownload = (source, event, details) => {
        if (source.tabId !== tab.id || event !== 'Page.downloadWillBegin' || !details.url || !current()) return;
        tabUrls.add(details.url);
        const match = pending.find(item => downloadedFrom(item, origin, client, tabUrls));
        if (match) resolve(match.id);
      };
    });
    chrome.downloads.onCreated.addListener(onCreated);
    chrome.debugger.onEvent.addListener(onDownload);
    try {
      if (!clickCurrent()) return { error: 'Tab released.' };
      const prep = await runScript('download');
      if (!clickCurrent()) return { error: 'Tab released.' };
      if (!prep || prep.error) return prep ?? { error: 'Page did not respond.' };
      if (prep.openUrl) return downloadByUrl(client, prep.openUrl, current, cancelled);
      if (prep.cdp === 'click') {
        let clicked;
        try {
          clicked = await withTabDebugger(
            tab.id,
            async (send, session) => {
              await send('Page.enable');
              const result = await clickTarget(send, tab.id, session, prep, clickCurrent, runScript);
              if (!result || result.error || result.openUrl) return result;
              return { id: await Promise.race([created, cancelled, pause(15000)]) };
            },
            { current: clickCurrent, cancelled }
          );
        } catch (error) {
          if (error?.message === 'Tab released') return { error: 'Tab released.' };
          return { error: `Download failed: ${screenshotFailure(error)}.` };
        }
        if (!clicked || clicked.error) return clicked ?? { error: 'Page did not respond.' };
        if (clicked.openUrl) return downloadByUrl(client, clicked.openUrl, current, cancelled);
        if (current() && clicked.id !== undefined) return clicked;
      } else {
        return { error: 'Page did not respond.' };
      }
      if (!current()) return { error: 'Tab released.' };
      return { error: 'No download started. Check the page. Chrome may be waiting for the owner to allow several downloads from this site.' };
    } finally {
      chrome.debugger.onEvent.removeListener(onDownload);
      chrome.downloads.onCreated.removeListener(onCreated);
    }
  }

  async function download(client, tab, origin, live, runScript, cancelled) {
    const current = () => live() && client.tabs.has(tab.id);
    const clickCurrent = () => live() && client.tabs.get(tab.id) === origin && !client.isBlocked(origin);
    const { id, error } = await withDownloads(() => startDownload(client, tab, origin, current, clickCurrent, runScript, cancelled));
    if (error) return { error };
    const deadline = performance.now() + 15000;
    while (true) {
      const [item] = await chrome.downloads.search({ id });
      if (!current()) return { error: 'Tab released.' };
      if (!item) return { error: 'The download was removed.' };
      const itemOrigin = urlOrigin(item.url);
      const finalOrigin = item.finalUrl ? urlOrigin(item.finalUrl) : '';
      if ((itemOrigin && client.isBlocked(itemOrigin)) || (finalOrigin && client.isBlocked(finalOrigin))) {
        return { error: 'Site or URL not allowed.' };
      }
      if (item.state === 'interrupted') return { error: 'Download failed: ' + item.error };
      if (item.state === 'complete' || performance.now() >= deadline) {
        const held = !['safe', 'accepted'].includes(item.danger);
        return { text: JSON.stringify({
          state: item.state, file: item.filename, bytes: item.bytesReceived, ...(held && { danger: item.danger })
        }) };
      }
      await pause(250);
    }
  }

  async function screenshot(client, tab, origin, live) {
    const failCapture = async result => {
      if (attachedTabs.has(tab.id)) {
        await detachTab(tab.id);
        if (client.pending?.audit) client.pending.audit.detached = !attachedTabs.has(tab.id);
      }
      return result;
    };
    if (!live()) return failCapture({ error: 'Session ended' });
    const audit = client.pending.audit;
    if (tab.pendingUrl || tab.status !== 'complete') {
      const failure = await waitForCapture(client, tab, origin, live);
      if (failure) return failCapture(failure);
    }
    const result = await captureOnce(client, tab, origin, live);
    if (audit.interruption !== 'page loading' || !live() || audit.detached === false) return result;
    const failure = await waitForCapture(client, tab, origin, live);
    if (failure) return failCapture(failure);
    if (!live()) return failCapture({ error: 'Session ended' });
    audit.retried = true;
    return captureOnce(client, tab, origin, live);
  }

  async function waitForCapture(client, tab, origin, live) {
    const audit = client.pending.audit;
    audit.stage = 'wait for page';
    delete audit.interruption;
    let stable = false;
    for (let poll = 0; poll <= 20; poll++) {
      if (!live() || client.tabs.get(tab.id) !== origin || !await permitted(client, origin, live)) {
        return { error: 'Tab access ended.' };
      }
      const latest = await chrome.tabs.get(tab.id);
      if (!live() || !latest || latest.pinned || latest.windowId !== tab.windowId ||
          latest.groupId !== client.group || client.tabs.get(tab.id) !== origin) return { error: 'Tab released.' };
      if (navigationUrl(latest) !== tab.url || (latest.pendingUrl && latest.pendingUrl !== tab.url)) {
        return { error: 'Screenshot stopped: URL changed.' };
      }
      const ready = !latest.pendingUrl && latest.status === 'complete';
      if (ready && stable) return;
      stable = ready;
      if (poll < 20) await pause(250);
    }
    return { error: 'Screenshot stopped: page did not settle.' };
  }

  async function captureOnce(client, tab, origin, live) {
    if (!live()) return { error: 'Session ended' };
    const target = { tabId: tab.id };
    const controller = new AbortController();
    const timeout = AbortSignal.timeout(10000);
    const audit = client.pending.audit;
    audit.stage = 'check tab';
    audit.active = tab.active;
    const cancel = (reason = 'tab changed') => {
      if (captures.get(tab.id) !== state || controller.signal.aborted) return;
      audit.interruption = reason;
      controller.abort();
    };
    timeout.onabort = () => cancel('timeout');
    client.pending.cancelled.then(() => cancel('cancelled'));
    const state = { ...target, url: tab.url, groupId: tab.groupId, cancel, detached: false };
    captures.set(tab.id, state);
    const current = () => !controller.signal.aborted && live() && windowId === tab.windowId &&
      client.tabs.get(tab.id) === origin && !client.isBlocked(origin);
    const interrupted = () => {
      audit.interruption ??= 'tab changed';
      return { error: timeout.aborted ? 'Screenshot timed out.' : `Screenshot stopped: ${audit.interruption}.` };
    };
    const cancelled = new Promise(resolve => { controller.signal.onabort = () => resolve(null); });
    async function ready() {
      if (!current() || !await permitted(client, origin, current)) {
        cancel('access ended');
        return false;
      }
      const [win, latest] = await Promise.all([chrome.windows.get(tab.windowId), chrome.tabs.get(tab.id)]);
      if (!current() || win.incognito || latest?.windowId !== tab.windowId || latest.groupId !== client.group || latest.pinned) return false;
      if (latest.url !== tab.url || (latest.pendingUrl && latest.pendingUrl !== tab.url)) cancel('URL changed');
      else if (latest.pendingUrl || latest.status !== 'complete') cancel('page loading');
      if (!current()) return false;
      return { active: latest.active, focused: win.focused };
    }
    try {
      const initial = await ready();
      if (!initial || !current()) {
        if (attachedTabs.has(tab.id)) {
          await detachTab(tab.id);
          audit.detached = !attachedTabs.has(tab.id);
        }
        return interrupted();
      }
      Object.assign(audit, initial);
      audit.stage = 'attach';
      const session = await attachTab(tab.id);
      audit.detached = false;
      const send = (command, options) => chrome.debugger.sendCommand(target, command, options);
      let keepAttached = false;
      try {
        audit.stage = 'verify tab';
        if (!await Promise.race([ready(), cancelled]) || !current()) return interrupted();
        const result = await Promise.race([
          captureTab(send, audit.fullPage, current, audit),
          cancelled
        ]);
        if (!result || !current()) return interrupted();
        audit.stage = 'verify capture';
        const status = await ready();
        if (!status || !current()) return interrupted();
        if (typeof result.data !== 'string' || !result.data) return { error: 'Screenshot unavailable.' };
        keepAttached = true;
        await finishTabDebugger(tab.id, true, session);
        const detached = !attachedTabs.has(tab.id);
        audit.detached = detached;
        Object.assign(audit, status, { stage: 'complete' });
        return { image: result.data, mimeType: 'image/jpeg',
          diagnostics: { ...status, detached } };
      } finally {
        if (!keepAttached) {
          if (!state.detached) {
            const prior = audit.stage;
            audit.stage = 'detach';
            if (!await detachTab(tab.id)) {
              cancel('detach failed');
              audit.interruption = 'detach failed';
            }
            audit.stage = prior;
          }
          audit.detached = !attachedTabs.has(tab.id);
        }
      }
    } catch (error) {
      if (audit.stage !== 'detach' && controller.signal.aborted) return interrupted();
      const stage = audit.stage.startsWith('Page.') ? 'capture' : audit.stage;
      return { error: `Screenshot failed (${stage}): ${screenshotFailure(error)}.` };
    } finally {
      timeout.onabort = null;
      if (captures.get(tab.id) === state) captures.delete(tab.id);
    }
  }

  async function executeCdpPlan(client, tab, origin, live, plan, runScript, cancelled) {
    const current = () => live() && client.tabs.get(tab.id) === origin && !client.isBlocked(origin);
    try {
      return await withTabDebugger(tab.id, async (send, session) => {
        if (plan.cdp === 'click') {
          return clickTarget(send, tab.id, session, plan, current, runScript);
        }
        if (plan.cdp === 'type') {
          return withFocusEmulation(send, tab.id, session, async () => {
            const focused = await cdpClick(send, tab.id, session, plan, current, runScript);
            if (focused.error || focused.openUrl) return focused.error ? focused : { error: 'Click cancelled' };
            await pause(randomBetween(24, 52));
            if (!current()) return { error: 'Tab released.' };
            const verify = async expected => {
              if (!current()) return { error: 'Tab released.' };
              const args = { token: plan.token };
              if (expected !== undefined) args.expected = expected;
              const result = await runScript('verifyType', args);
              if (!current()) return { error: 'Tab released.' };
              if (!result?.ok) return { error: result?.error ?? 'Target cannot receive focus' };
            };
            if (plan.clear) {
              const isMac = (await getPlatformOs()) === 'mac';
              const selectError = await verify();
              if (selectError) return selectError;
              await cdpKey(send, { key: 'a', code: 'KeyA', keyCode: 65 }, isMac ? 4 : 2, ['selectAll']);
              await pause(randomBetween(18, 36));
            }
            if (plan.text || plan.clear) {
              const editError = await verify();
              if (editError) return editError;
              if (plan.text) await send('Input.insertText', { text: plan.text });
              else await cdpKey(send, keyDefinitions.Backspace);
            }
            return await verify(plan.text) ?? { text: 'Text replaced' };
          });
        }
        if (plan.cdp === 'press') {
          const def = keyDefinitions[plan.key];
          if (!def) return { error: 'Invalid key' };
          let guarded = false;
          return withFocusEmulation(send, tab.id, session, async () => {
            try {
              if (!current()) return { error: 'Tab released.' };
              const verified = await runScript('verifyPress', { token: plan.token });
              if (verified?.error || verified?.openUrl) return verified;
              if (!verified?.ok) return { error: 'Target cannot receive focus' };
              guarded = plan.key === 'Enter';
              if (!current()) return { error: 'Tab released.' };
              await cdpKey(send, def);
              if (guarded && current()) {
                const disarmResult = await runScript('disarmSubmitGuard', { token: plan.token });
                guarded = false;
                return await finishActivation(send, tab.id, session, current, disarmResult, 'Pressed ' + plan.key);
              }
              return { text: 'Pressed ' + plan.key };
            } finally {
              if (guarded && current()) {
                try { await runScript('disarmSubmitGuard', { token: plan.token }); } catch {}
              }
            }
          });
        }
        if (plan.cdp === 'scroll') {
          const wheel = send('Input.dispatchMouseEvent', {
            type: 'mouseWheel', x: plan.x, y: plan.y, deltaX: 0, deltaY: plan.deltaY
          });
          const delivered = await Promise.race([wheel.then(() => true), pause(1500)]);
          if (!delivered) return { error: 'Page did not respond.' };
          await pause(30);
          if (!current()) return { error: 'Tab released.' };
          const finished = await runScript('finishScroll', { token: plan.token });
          return finished ?? { error: 'Page did not respond.' };
        }
        return { error: 'Unsupported command' };
      }, { current, cancelled });
    } catch (error) {
      if (error?.message === 'Tab released') return { error: 'Tab released.' };
      return { error: `Action failed: ${screenshotFailure(error)}.` };
    }
  }

  async function pageCommand(client, name, args, live) {
    const id = args.tabId;
    if (!live() || !client.tabs.has(id)) return { error: 'Not a session tab.' };
    const tab = await chrome.tabs.get(id);
    const url = live() && track(client, tab);
    if (!url) return { error: 'Tab access ended.' };
    if (!await permitted(client, url.origin, live) || client.tabs.get(id) !== url.origin) return { error: 'Tab released.' };
    if (!live()) return { error: 'Session ended' };
    client.pending.audit.domain = url.hostname;
    if (name === 'close_tab') {
      if (tab.pendingUrl) return { error: 'Page is loading.' };
      const reason = await removeSessionTab(client, tab, url.origin, live);
      return reason ? { error: reason } : { text: 'Tab closed' };
    }
    const cancelled = client.pending.cancelled;
    let completed = false;
    cancelled.then(() => {
      if (!completed) void detachTab(id);
    });
    try {
      if (name === 'screenshot') {
        const target = { ...tab, url: navigationUrl(tab) };
        return await queueFor(id)(() => screenshot(client, target, url.origin, live));
      }
      if (tab.pendingUrl) {
        return name === 'wait' ? { pending: true } : { error: 'Page is loading.' };
      }
      client.pending.action = { tabId: id, origin: url.origin };
      const exec = async (cmd, cmdArgs = args) => {
        try {
          return await Promise.race([chrome.scripting.executeScript({
            target: { tabId: id, frameIds: [0] },
            world: 'ISOLATED',
            func: actOnPage,
            args: [cmd, cmdArgs, url.origin, false, pathRules]
          }), cancelled]);
        } catch {
          return [{ result: name === 'wait' ? { pending: true } : { error: 'Page is loading.' } }];
        }
      };
      const runScript = async (cmd, cmdArgs) => (await exec(cmd, cmdArgs))?.[0]?.result;
      if (name === 'upload') return await upload(client, tab, url.origin, live, args.files, runScript, cancelled);
      if (name === 'download') return await download(client, tab, url.origin, live, runScript, cancelled);
      const output = await exec(name, args);
      if (!live() || client.tabs.get(id) !== url.origin) return { error: 'Tab released.' };
      const result = output?.[0]?.result;
      if (name === 'wait' && tab.status !== 'complete' && (!result || result.error === 'Page is loading.')) return { pending: true };
      if (name === 'hidden' || name === 'json') {
        const documentId = output?.[0]?.documentId;
        if (!result?.ready || !documentId) return { error: result?.error ?? 'Read unavailable.' };
        const current = () => live() && client.tabs.get(id) === url.origin && !client.isBlocked(url.origin);
        const decision = await decisions.decide(client, url.origin, name, args, current);
        if (!decision) return { error: 'Read not approved.' };
        if (!decision.current()) return { error: 'Tab released.' };
        if (!decision.allow) {
          await decision.commit();
          return { error: 'Read not approved.' };
        }
        let response;
        try {
          const latest = await chrome.tabs.get(id);
          if (!latest || latest.pendingUrl || latest.url !== tab.url ||
              latest.groupId !== client.group || latest.windowId !== windowId ||
              !await permitted(client, url.origin, decision.current)) return { error: 'Tab released.' };
          if (!await decision.canRead()) return { error: 'Read not approved.' };
          const read = chrome.scripting.executeScript({
            target: { tabId: id, documentIds: [documentId] }, world: 'ISOLATED',
            func: actOnPage, args: [name, args, url.origin, decision.allow, pathRules]
          });
          const checked = await Promise.race([read, cancelled]);
          response = checked?.[0]?.result;
        } catch (error) {
          if (!decision.current() || /No (tab|document|frame) with id|Frame .* was removed|No frame with documentId/i.test(error.message)) {
            return { error: 'Tab released.' };
          }
          throw error;
        }
        if (!decision.current() || !response) return { error: 'Tab released.' };
        if (response.error) return response;
        if (!await decision.commit()) return { error: 'Read not approved.' };
        if (response.sizeError) return { error: response.sizeError };
        return response;
      }
      if ((name === 'click' || name === 'press') && result?.openUrl) return await openTab(client, result.openUrl, live);
      if (result?.cdp) {
        const cdpResult = await executeCdpPlan(client, tab, url.origin, live, result, runScript, cancelled);
        if ((name === 'click' || name === 'press') && cdpResult?.openUrl) return await openTab(client, cdpResult.openUrl, live);
        return cdpResult;
      }
      if (name === 'read' && result?.text) {
        const page = approvedUrl(client, result.url);
        if (!page || page.origin !== url.origin) return { error: 'Tab released.' };
        return { text: JSON.stringify(metadata({ id, title: result.title }, page)) + '\n' + result.text };
      }
      return result ?? { error: 'Page did not respond.' };
    } finally {
      completed = true;
    }
  }

  function removeSessionTab(client, { id, url }, origin, live) {
    const owned = () => live() && client.tabs.get(id) === origin && windowId !== undefined && !client.isBlocked(origin);
    const unchanged = tab => owned() && tab.windowId === windowId && tab.groupId === client.group &&
      !tab.pinned && !tab.pendingUrl && tab.url === url;
    return queueFor(id)(async () => {
      if (!owned()) return 'Tab changed';
      const session = await attachTab(id);
      const current = () => owned() && attachedTabs.get(id) === session;
      let timer;
      try {
        if (!current()) return 'Tab changed';
        const enabled = chrome.debugger.sendCommand({ tabId: id }, 'Page.enable');
        const timeout = new Promise((_, reject) => {
          timer = setTimeout(() => reject(Error('Debugger timed out')), 2000);
        });
        await Promise.race([enabled, timeout]);
        if (!await permitted(client, origin, current)) return 'Access ended';
        const latest = await chrome.tabs.get(id);
        if (!current() || !latest || !unchanged(latest)) return 'Tab changed';
        return await removeAndVerify(client, id, origin, current, unchanged);
      } finally {
        clearTimeout(timer);
        await finishTabDebugger(id, false, session);
      }
    });
  }

  async function removeAndVerify(client, id, origin, current, unchanged) {
    const target = { tabId: id };
    let dialog;
    let accepted = false;
    let failure;
    const onDialog = (source, event, params) => {
      if (source.tabId !== id || source.sessionId) return;
      if (event === 'Page.javascriptDialogOpening') dialog = params;
      if (event === 'Page.javascriptDialogClosed') dialog = undefined;
    };
    chrome.debugger.onEvent.addListener(onDialog);
    try {
      const failed = error => { failure = error; };
      chrome.tabs.remove(id).catch(failed);
      for (let attempt = 0; attempt <= 40; attempt++) {
        const pending = !accepted && dialog?.type === 'beforeunload' ? dialog : undefined;
        if (pending && !await permitted(client, origin, current)) return 'Access ended';
        const tab = await chrome.tabs.get(id).catch(error => {
          if (!/No tab with id/i.test(error.message)) throw error;
        });
        if (!tab) {
          client.tabs.delete(id);
          return;
        }
        if (!unchanged(tab)) return 'Tab changed';
        if (failure) throw failure;
        if (pending && pending === dialog && current()) {
          accepted = true;
          chrome.debugger.sendCommand(target, 'Page.handleJavaScriptDialog', { accept: true }).catch(failed);
        }
        if (attempt < 40) await pause(50);
      }
      throw Error('Tab remained open');
    } finally {
      chrome.debugger.onEvent.removeListener(onDialog);
    }
  }

  async function closeOwnedTab(client, tabId, origin) {
    await detachTab(tabId);
    const owned = () => closing.has(client) && client.tabs.get(tabId) === origin && windowId !== undefined;
    for (let attempt = 0; attempt <= 4; attempt++) {
      if (!await permitted(client, origin, owned)) return 'Access ended';
      const tab = await chrome.tabs.get(tabId);
      if (!owned() || !tab || tab.windowId !== windowId || tab.groupId !== client.group) return 'Tab changed';
      if (tab.pinned) return 'Pinned tab';
      if (!tab.pendingUrl) {
        if (approvedUrl(client, tab.url)?.origin !== origin) return 'Tab changed';
        return removeSessionTab(client, tab, origin, owned);
      }
      if (attempt === 4 || approvedUrl(client, tab.pendingUrl)?.origin !== origin) return 'Navigation pending';
      await pause(250);
    }
  }

  async function closeSession(client, report) {
    closing.add(client);
    try {
      await Promise.all(Array.from(client.tabs, async ([tabId, origin]) => {
        const entry = { tabId, domain: new URL(origin).hostname };
        try {
          const reason = await closeOwnedTab(client, tabId, origin);
          Object.assign(entry, { reason, result: reason ? 'skipped' : 'closed' });
        } catch {
          Object.assign(entry, { result: 'failed', reason: 'Chrome API error' });
        }
        report?.(entry);
      }));
    } finally {
      closing.delete(client);
    }
  }

  function release(tabId) {
    captures.get(tabId)?.cancel();
    void detachTab(tabId);
    cursors.delete(tabId);
    tabQueues.delete(tabId);
    preparing.delete(tabId);
    if (spareTab?.id === tabId) spareTab = undefined;
    for (const client of clients.values()) client.tabs.delete(tabId);
    for (const client of closing) client.tabs.delete(tabId);
    decisions.dismissStale();
  }
  chrome.tabs.onRemoved.addListener(release);
  chrome.tabs.onDetached.addListener(release);
  chrome.tabs.onReplaced.addListener((added, removed) => release(removed));
  chrome.windows.onRemoved.addListener(id => {
    if (id !== windowId) return;
    for (const activeCapture of captures.values()) activeCapture.cancel();
    for (const tabId of new Set([...attachedTabs.keys(), ...attachingTabs.keys()])) void detachTab(tabId);
    cursors.clear();
    tabQueues.clear();
    windowId = undefined;
    spareTab = undefined;
    preparing.clear();
    for (const client of clients.values()) {
      client.tabs.clear();
      client.group = undefined;
    }
    decisions.dismissStale();
  });
  chrome.tabGroups.onRemoved.addListener(group => {
    for (const activeCapture of captures.values()) {
      if (activeCapture.groupId === group.id) activeCapture.cancel();
    }
    for (const client of clients.values()) {
      if (client.group !== group.id) continue;
      for (const tabId of client.tabs.keys()) void detachTab(tabId);
      client.tabs.clear();
      client.group = undefined;
    }
    decisions.dismissStale();
  });
  chrome.tabs.onUpdated.addListener((tabId, change, tab) => {
    const activeCapture = captures.get(tabId);
    if (activeCapture) {
      if (tab.pinned || tab.groupId !== activeCapture.groupId) activeCapture.cancel();
      else if ((change.url && change.url !== activeCapture.url) || (tab.pendingUrl && tab.pendingUrl !== activeCapture.url)) {
        activeCapture.cancel('URL changed');
      } else if (change.status === 'loading' || tab.pendingUrl || change.url) activeCapture.cancel('page loading');
    }
    const candidate = preparing.get(tabId);
    if (candidate) {
      const restarted = change.status === 'loading' && candidate.loadObserved;
      if (restarted || !untouchedBlank(tab, windowId, true) || (change.url && change.url !== 'about:blank') ||
          (candidate.group !== undefined && tab.groupId !== candidate.group)) preparing.delete(tabId);
      else if (change.status) candidate.loadObserved = true;
    }
    if (spareTab?.id === tabId && (tab.pinned || tab.groupId !== spareTab.groupId ||
        (change.url && change.url !== 'about:blank'))) spareTab = undefined;
    for (const client of clients.values()) {
      track(client, tab, change.url);
    }
  });
  return { listTabs, openTab, pageCommand, release, closeSession, stopCleanup };
}
