import { actOnPage } from './content.js';
import { approvedUrl, pathRules, permitted } from './permissions.js';

export const useTabGroups = false;
const maxCaptureHeight = 8000;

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
    if (!/not attached|No tab with id/i.test(error.message)) await chrome.debugger.detach(target);
    return false;
  }
}

function downloadedFrom(item, origin) {
  if (item.byExtensionId) return false;
  const source = item.url.startsWith('blob:') ? item.url : item.referrer;
  return !source || new URL(source).origin === origin;
}

const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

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
  const withDebugger = createQueue();
  const withDownloads = createQueue();
  let capture;
  const preparing = new Map();
  const closing = new Set();
  let stopGeneration = 0;

  function stopCleanup() {
    stopGeneration++;
    closing.clear();
    spareTab = undefined;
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
      decisions.dismissStale();
      return;
    }
    const previous = client.tabs.get(tab.id);
    client.tabs.set(tab.id, url.origin);
    if (previous !== url.origin) decisions.dismissStale();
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
    if (capture && capture.tabId === tabId) {
      capture.detached = true;
      capture.cancel('debugger disconnected');
    }
  });

  async function captureTab(target, fullPage, current, audit) {
    const send = (command, options) => {
      if (!current()) throw Error('Capture cancelled');
      audit.stage = command;
      return chrome.debugger.sendCommand(target, command, options);
    };
    await send('Page.enable');
    await send('Page.startScreencast', { format: 'jpeg', quality: 1, maxWidth: 50, maxHeight: 50 });
    const options = { format: 'jpeg', quality: 85, fromSurface: true, captureBeyondViewport: fullPage };
    if (fullPage) {
      const { cssContentSize: { width, height } } = await send('Page.getLayoutMetrics');
      options.clip = { x: 0, y: 0, width, height: Math.min(height, maxCaptureHeight), scale: 1 };
    }
    return send('Page.captureScreenshot', options);
  }

  async function upload(client, tab, origin, live, files, click, cancelled) {
    if (!await chrome.extension.isAllowedFileSchemeAccess()) {
      return { error: 'Ask the owner to turn on "Allow access to file URLs" for HawkBrowser in chrome://extensions.' };
    }
    const timeout = AbortSignal.timeout(15000);
    const expired = new Promise(resolve => {
      timeout.onabort = () => resolve({ error: 'Upload timed out. Check the page.' });
    });
    const current = () => !timeout.aborted && live() && client.tabs.get(tab.id) === origin && !client.isBlocked(origin);
    if (!current()) return { error: 'Tab released.' };
    const target = { tabId: tab.id };
    const send = (command, options) => chrome.debugger.sendCommand(target, command, options);
    let onEvent;
    const opened = new Promise(resolve => {
      onEvent = (source, event, chooser) => {
        if (source.tabId === tab.id && event === 'Page.fileChooserOpened') resolve(chooser);
      };
    });
    async function attachFiles() {
      await send('Page.enable');
      await send('Page.setInterceptFileChooserDialog', { enabled: true });
      await send('Runtime.evaluate', { expression: '0', userGesture: true });
      const clicked = await click();
      if (!clicked || clicked.error) return clicked ?? { error: 'Page did not respond.' };
      if (clicked.openUrl) return { error: 'The target is a link, not a file picker.' };
      const chooser = await Promise.race([opened, pause(5000)]);
      if (!chooser) return { error: 'No file picker opened. Check the page.' };
      const { frameTree } = await send('Page.getFrameTree');
      if (chooser.backendNodeId === undefined || chooser.frameId !== frameTree.frame.id) {
        return { error: 'This file picker is not supported.' };
      }
      if (files.length > 1 && chooser.mode === 'selectSingle') return { error: 'This field accepts one file.' };
      if (!current()) return { error: 'Tab released.' };
      await send('DOM.setFileInputFiles', { files, backendNodeId: chooser.backendNodeId });
      return { text: 'Files attached: ' + files.length + '. Check the page.' };
    }
    await chrome.debugger.attach(target, '1.3');
    try {
      chrome.debugger.onEvent.addListener(onEvent);
      return await Promise.race([attachFiles(), expired, cancelled]);
    } finally {
      timeout.onabort = null;
      chrome.debugger.onEvent.removeListener(onEvent);
      await releaseDebugger(target);
    }
  }

  async function startDownload(client, origin, current, click, cancelled) {
    let onCreated;
    const created = new Promise(resolve => {
      onCreated = item => { if (current() && downloadedFrom(item, origin)) resolve(item.id); };
    });
    chrome.downloads.onCreated.addListener(onCreated);
    try {
      const clicked = await click();
      if (!clicked || clicked.error) return clicked ?? { error: 'Page did not respond.' };
      if (clicked.openUrl) {
        const url = approvedUrl(client, clicked.openUrl);
        if (!url || !await permitted(client, url.origin, current)) return { error: 'Site or URL not allowed.' };
      }
      const started = clicked.openUrl ? chrome.downloads.download({ url: clicked.openUrl }) : created;
      const id = await Promise.race([started, cancelled, pause(15000)]);
      if (!current()) return { error: 'Tab released.' };
      if (id === undefined) return { error: 'No download started. Check the page. Chrome may be waiting for the owner to allow several downloads from this site.' };
      return { id };
    } finally {
      chrome.downloads.onCreated.removeListener(onCreated);
    }
  }

  async function download(client, tab, origin, live, click, cancelled) {
    const current = () => live() && client.tabs.has(tab.id);
    const { id, error } = await withDownloads(() => startDownload(client, origin, current, click, cancelled));
    if (error) return { error };
    const deadline = performance.now() + 15000;
    while (true) {
      const [item] = await chrome.downloads.search({ id });
      if (!current()) return { error: 'Tab released.' };
      if (!item) return { error: 'The download was removed.' };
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
    if (!live()) return { error: 'Session ended' };
    const audit = client.pending.audit;
    if (tab.pendingUrl || tab.status !== 'complete') {
      const failure = await waitForCapture(client, tab, origin, live);
      if (failure) return failure;
    }
    const result = await captureOnce(client, tab, origin, live);
    if (audit.interruption !== 'page loading' || !live() || audit.detached === false) return result;
    const failure = await waitForCapture(client, tab, origin, live);
    if (failure) return failure;
    if (!live()) return { error: 'Session ended' };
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
      if (capture !== state || controller.signal.aborted) return;
      audit.interruption = reason;
      controller.abort();
    };
    timeout.onabort = () => cancel('timeout');
    client.pending.cancelled.then(() => cancel('cancelled'));
    const state = { ...target, url: tab.url, groupId: tab.groupId, cancel, detached: false };
    capture = state;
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
      if (!initial || !current()) return interrupted();
      Object.assign(audit, initial);
      audit.stage = 'attach';
      await chrome.debugger.attach(target, '1.3');
      audit.detached = false;
      let result;
      try {
        audit.stage = 'verify tab';
        if (!await Promise.race([ready(), cancelled]) || !current()) return interrupted();
        result = await Promise.race([
          captureTab(target, audit.fullPage, current, audit),
          cancelled
        ]);
      } finally {
        if (!state.detached) {
          const prior = audit.stage;
          audit.stage = 'detach';
          if (!await releaseDebugger(target)) {
            cancel('detach failed');
            audit.interruption = 'detach failed';
          }
          audit.stage = prior;
        }
        audit.detached = true;
      }
      if (!result || !current()) return interrupted();
      audit.stage = 'verify capture';
      const status = await ready();
      if (!status || !current()) return interrupted();
      if (typeof result.data !== 'string' || !result.data) return { error: 'Screenshot unavailable.' };
      Object.assign(audit, status, { stage: 'complete' });
      return { image: result.data, mimeType: 'image/jpeg',
        diagnostics: { ...status, detached: true } };
    } catch (error) {
      if (audit.stage !== 'detach' && controller.signal.aborted) return interrupted();
      const stage = audit.stage.startsWith('Page.') ? 'capture' : audit.stage;
      return { error: `Screenshot failed (${stage}): ${screenshotFailure(error)}.` };
    } finally {
      timeout.onabort = null;
      capture = undefined;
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
    if (name === 'screenshot') {
      const target = { ...tab, url: navigationUrl(tab) };
      return withDebugger(() => screenshot(client, target, url.origin, live));
    }
    if (tab.pendingUrl || tab.status !== 'complete') {
      return name === 'wait' ? { pending: true } : { error: 'Page is loading.' };
    }
    const cancelled = client.pending.cancelled;
    const action = { session: client.id, token: crypto.randomUUID() };
    client.pending.action = { token: action.token, tabId: id, origin: url.origin };
    const act = () => Promise.race([chrome.scripting.executeScript({
      target: { tabId: id, frameIds: [0] },
      world: 'ISOLATED',
      func: actOnPage,
      args: [name, args, url.origin, false, pathRules, action]
    }), cancelled]);
    const click = async () => (await act())?.[0]?.result;
    if (name === 'upload') return withDebugger(() => upload(client, tab, url.origin, live, args.files, click, cancelled));
    if (name === 'download') return download(client, tab, url.origin, live, click, cancelled);
    const output = await act();
    if (!live() || client.tabs.get(id) !== url.origin) return { error: 'Tab released.' };
    const result = output?.[0]?.result;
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
        if (!latest || latest.pendingUrl || latest.status !== 'complete' || latest.url !== tab.url ||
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
    if ((name === 'click' || name === 'press') && result?.openUrl) return openTab(client, result.openUrl, live);
    if (name === 'read' && result?.text) {
      const page = approvedUrl(client, result.url);
      if (!page || page.origin !== url.origin) return { error: 'Tab released.' };
      return { text: JSON.stringify(metadata({ id, title: result.title }, page)) + '\n' + result.text };
    }
    return result ?? { error: 'Page did not respond.' };
  }

  function removeSessionTab(client, { id, url }, origin, live) {
    const owned = () => live() && client.tabs.get(id) === origin && windowId !== undefined && !client.isBlocked(origin);
    const unchanged = tab => owned() && tab.windowId === windowId && tab.groupId === client.group &&
      !tab.pinned && !tab.pendingUrl && tab.url === url;
    return withDebugger(async () => {
      if (!owned()) return 'Tab changed';
      const target = { tabId: id };
      await chrome.debugger.attach(target, '1.3');
      let detached = false;
      const onDetach = source => {
        if (source.tabId === id) detached = true;
      };
      chrome.debugger.onDetach.addListener(onDetach);
      const current = () => owned() && !detached;
      let timer;
      try {
        if (!current()) return 'Tab changed';
        const enabled = chrome.debugger.sendCommand(target, 'Page.enable');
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
        chrome.debugger.onDetach.removeListener(onDetach);
        if (!detached) await releaseDebugger(target);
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
    if (capture?.tabId === tabId) capture.cancel();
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
    capture?.cancel();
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
    if (capture?.groupId === group.id) capture.cancel();
    for (const client of clients.values()) {
      if (client.group !== group.id) continue;
      client.tabs.clear();
      client.group = undefined;
    }
    decisions.dismissStale();
  });
  chrome.tabs.onUpdated.addListener((tabId, change, tab) => {
    if (capture?.tabId === tabId) {
      if (tab.pinned || tab.groupId !== capture.groupId) capture.cancel();
      else if ((change.url && change.url !== capture.url) || (tab.pendingUrl && tab.pendingUrl !== capture.url)) {
        capture.cancel('URL changed');
      } else if (change.status === 'loading' || tab.pendingUrl || change.url) capture.cancel('page loading');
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
