import { actOnPage } from './content.js';
import { approvedUrl, pathRules, permitted } from './permissions.js';

export const useTabGroups = false;

function screenshotFailure(error) {
  const message = error?.message ?? '';
  if (/another debugger|already attached/i.test(message)) return 'debugger already attached';
  if (/not attached|detached/i.test(message)) return 'debugger disconnected';
  if (/permission|all_urls|activeTab|access denied|disabled/i.test(message)) return 'access denied';
  if (/No (tab|window) with id/i.test(message)) return 'tab or window closed';
  if (/cannot be edited|dragging/i.test(message)) return 'tab unavailable';
  return 'Chrome API error';
}

function untouchedBlank(tab, destination, fresh = false) {
  return tab.windowId === destination && !tab.pinned && (tab.url === 'about:blank' || (fresh && !tab.url)) &&
    (!tab.pendingUrl || tab.pendingUrl === 'about:blank');
}

function metadata(tab, url) {
  return { tabId: tab.id, origin: url.origin, url: url.origin + url.pathname, title: (tab.title || '').slice(0, 300) };
}

export function createWorkspace(clients, decisions) {
  let windowId;
  let creatingWindow;
  let spareTab;
  let captures = Promise.resolve();
  let capture;
  const preparing = new Map();

  async function createWindow() {
    const win = await chrome.windows.create({
      url: 'about:blank', focused: false, type: 'normal', width: 1280, height: 800
    });
    if (!Number.isInteger(win?.id) || win.incognito) throw Error('Agent window unavailable');
    windowId = win.id;
    spareTab = win.tabs?.[0];
  }

  async function openTab(client, value, live) {
    if (!live()) return { error: 'Session ended' };
    const url = approvedUrl(client, value);
    if (!url) return { error: 'Site or URL not allowed.' };
    if (!await permitted(client, url.origin, live)) return { error: 'Chrome has not granted access to this site.' };
    const opening = windowId === undefined;
    if (opening) {
      creatingWindow ??= createWindow().finally(() => { creatingWindow = undefined; });
      await creatingWindow;
    }
    const destination = windowId;
    const allowed = () => live() && !client.isBlocked(url.origin) && destination !== undefined && windowId === destination;
    if (!allowed()) return { error: 'Session ended' };
    const spare = spareTab;
    let tab;
    if (spare) {
      const current = opening ? spare : await chrome.tabs.get(spare.id);
      if (!allowed()) return { error: 'Session ended' };
      if (spareTab === spare) {
        spareTab = undefined;
        if (opening || (untouchedBlank(current, destination) && current.groupId === spare.groupId)) tab = current;
      }
    }
    const reused = !!tab && !opening;
    tab ??= await chrome.tabs.create({ windowId: destination, url: 'about:blank', active: false });
    if (!allowed() || tab.windowId !== destination) {
      if (tab.windowId === windowId) spareTab = tab;
      return { error: 'Tab released.' };
    }
    const candidate = { group: tab.groupId, loadObserved: tab.status === 'complete' };
    preparing.set(tab.id, candidate);
    try {
      const deadline = performance.now() + 2000;
      while (true) {
        const current = await chrome.tabs.get(tab.id);
        if (preparing.get(tab.id) !== candidate || current.groupId !== candidate.group ||
            !untouchedBlank(current, destination, !reused)) return { error: 'Tab released.' };
        const timedOut = current.status === 'loading' && performance.now() >= deadline;
        if (!allowed() || timedOut) {
          if (windowId === destination && untouchedBlank(current, destination)) spareTab = current;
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
        if (windowId === destination && untouchedBlank(grouped, destination)) spareTab = grouped;
        return { error: 'Tab released.' };
      }
      client.group = group;
    } finally {
      preparing.delete(tab.id);
    }
    client.tabs.set(tab.id, url.origin);
    try {
      await chrome.tabs.update(tab.id, { url: url.href });
    } catch (error) {
      client.tabs.delete(tab.id);
      throw error;
    }
    return { text: JSON.stringify({ tabId: tab.id, origin: url.origin }) };
  }

  function track(client, tab, changedUrl) {
    if (!client.tabs.has(tab.id)) return;
    const current = changedUrl ?? tab.url;
    const initial = (!current || current === 'about:blank') && tab.status === 'loading' && tab.pendingUrl;
    const url = approvedUrl(client, initial || current);
    if (!url || tab.windowId !== windowId || tab.groupId !== client.group ||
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

  chrome.windows.onFocusChanged.addListener(id => {
    if (capture?.windowId === id) capture.cancel();
  });
  chrome.tabs.onActivated.addListener(({ windowId }) => {
    if (capture?.windowId === windowId) capture.cancel();
  });
  chrome.debugger.onDetach.addListener(({ tabId }) => {
    if (capture && capture.tabId === tabId) {
      capture.detached = true;
      capture.cancel();
    }
  });

  async function screenshot(client, tab, origin, live) {
    if (!live()) return { error: 'Session ended' };
    const target = { tabId: tab.id };
    const controller = new AbortController();
    const timeout = AbortSignal.timeout(10000);
    const cancel = () => controller.abort();
    timeout.onabort = cancel;
    client.pending.cancelled.then(cancel);
    const state = { ...target, groupId: tab.groupId, windowId: tab.windowId, cancel, detached: false };
    capture = state;
    const current = () => !controller.signal.aborted && live() && windowId === tab.windowId &&
      client.tabs.get(tab.id) === origin && !client.isBlocked(origin);
    const interrupted = () => ({ error: timeout.aborted ? 'Screenshot timed out.' : 'Screenshot cancelled. Check the tab.' });
    const cancelled = new Promise(resolve => { controller.signal.onabort = () => resolve(null); });
    async function ready() {
      if (!current() || !await permitted(client, origin, current)) return false;
      const [win, latest] = await Promise.all([chrome.windows.get(tab.windowId), chrome.tabs.get(tab.id)]);
      return current() && win.focused === false && !win.incognito && win.state !== 'minimized' &&
        latest?.windowId === tab.windowId && latest.groupId === client.group && latest.active === tab.active &&
        latest.url === tab.url && !latest.pendingUrl && latest.status === 'complete';
    }
    let stage = 'check tab';
    try {
      if (!await ready() || !current()) return interrupted();
      stage = 'attach';
      await chrome.debugger.attach(target, '1.3');
      let result;
      try {
        stage = 'verify tab';
        if (!await Promise.race([ready(), cancelled]) || !current()) return interrupted();
        stage = 'capture';
        result = await Promise.race([
          chrome.debugger.sendCommand(target, 'Page.captureScreenshot', {
            format: 'jpeg', quality: 85, fromSurface: true, captureBeyondViewport: false
          }),
          cancelled
        ]);
      } finally {
        if (!state.detached) {
          const prior = stage;
          stage = 'detach';
          try {
            await chrome.debugger.detach(target);
          } catch (error) {
            if (!state.detached && !/not attached|No tab with id/i.test(error.message)) {
              await chrome.debugger.detach(target);
            }
            cancel();
          }
          stage = prior;
        }
      }
      stage = 'verify capture';
      if (!result || !await ready() || !current()) return interrupted();
      if (typeof result.data !== 'string' || !result.data) return { error: 'Screenshot unavailable.' };
      return { image: result.data, mimeType: 'image/jpeg',
        diagnostics: { active: tab.active, focused: false, detached: true } };
    } catch (error) {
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
    if (name === 'close_tab') {
      const latest = await chrome.tabs.get(id);
      if (!live() || !latest || track(client, latest)?.origin !== url.origin) return { error: 'Tab released.' };
      if (tab.pendingUrl || latest.pendingUrl || latest.url !== tab.url) return { error: 'Page is loading.' };
      await chrome.tabs.remove(id);
      client.tabs.delete(id);
      return { text: 'Tab closed' };
    }
    if (tab.pendingUrl || tab.status !== 'complete') {
      return name === 'wait' ? { pending: true } : { error: 'Page is loading.' };
    }
    if (name === 'screenshot') {
      const result = captures.then(() => screenshot(client, tab, url.origin, live));
      captures = result.then(() => undefined, () => undefined);
      return result;
    }
    const cancelled = client.pending.cancelled;
    const action = { session: client.id, token: crypto.randomUUID() };
    client.pending.action = { token: action.token, tabId: id, origin: url.origin };
    const script = chrome.scripting.executeScript({
      target: { tabId: id, frameIds: [0] },
      world: 'ISOLATED',
      func: actOnPage,
      args: [name, args, url.origin, false, pathRules, action]
    });
    const output = await Promise.race([script, cancelled]);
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

  function release(tabId) {
    if (capture?.tabId === tabId) capture.cancel();
    preparing.delete(tabId);
    if (spareTab?.id === tabId) spareTab = undefined;
    for (const client of clients.values()) client.tabs.delete(tabId);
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
    if (capture?.tabId === tabId && (change.url || change.status === 'loading' || tab.pendingUrl ||
        tab.groupId !== capture.groupId)) capture.cancel();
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
  return { listTabs, openTab, pageCommand, release };
}
