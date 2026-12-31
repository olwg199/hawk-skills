import { pathRules } from './permissions.js';

export async function actOnPage(command, args = {}, expectedOrigin, approved = false, rules = pathRules, action) {
  const jsonScripts = 'script[type="application/json"], script[type="application/ld+json"]';
  const limit = (value) => String(value).slice(0, 12000);
  const fail = (message) => ({ error: limit(message) });
  const actionCurrent = async () => !action ||
    (await chrome.runtime.sendMessage({ action: 'checkAction', ...action })) === true;
  const resume = async ms => {
    if (!document.hidden) await new Promise(resolve => setTimeout(resolve, ms));
    return actionCurrent();
  };
  const visible = (element, requireBox = true) => {
    if (!element || !element.isConnected || element.closest('[hidden], [inert], [aria-hidden="true"]')) return false;
    if (!element.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) return false;
    if (!requireBox) return true;
    const rect = element.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };
  const privateField = 'input[type="hidden"], input[type="password"], input[type="file"]';
  const normalize = (value) => (value || '').replace(/\s+/g, ' ').trim();
  const labelledBy = element => normalize(element.getAttribute('aria-labelledby')).split(' ')
    .filter(Boolean).map(id => document.getElementById(id)).filter(Boolean);
  const maskedFields = globalThis.hawkBrowserMaskedFields ??= new WeakSet();
  const masked = element => {
    if (maskedFields.has(element)) return true;
    const privateInput = element.matches('input[type="password"], input[type="file"]');
    const security = getComputedStyle(element).webkitTextSecurity;
    if (!privateInput && (!security || security === 'none')) return false;
    if (privateInput || element.matches('input, textarea, select, [contenteditable]:not([contenteditable="false"])')) {
      maskedFields.add(element);
    }
    return true;
  };
  const sensitive = element => element.matches(privateField) || masked(element);
  const protectedTarget = element => {
    for (let node = element; node; node = node.parentElement) {
      if (sensitive(node) || (node.matches('label') && node.control && sensitive(node.control))) return true;
    }
    return false;
  };
  function* visibleParts(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let block;
    let pendingSpace = false;
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (node.nodeType === Node.ELEMENT_NODE) {
        if (node.localName === 'br' && visible(node, false)) block = null;
        continue;
      }
      const parent = node.parentElement;
      if (!parent || parent.closest('script, style, template, noscript, textarea, select, option, svg')) continue;
      const raw = node.nodeValue;
      if (!raw || !visible(parent, parent !== document.body) || protectedTarget(parent)) continue;
      const part = normalize(raw);
      if (!part) {
        pendingSpace = true;
        continue;
      }
      let container = parent;
      while (container.parentElement && ['inline', 'contents'].includes(getComputedStyle(container).display)) {
        container = container.parentElement;
      }
      let separator = '';
      if (block !== container) separator = '\n';
      else if (pendingSpace || /^\s/.test(raw)) separator = ' ';
      yield { part, separator };
      pendingSpace = /\s$/.test(raw);
      block = container;
    }
  }
  const visibleText = (root, max) => {
    if (!max) return '';
    let text = '';
    for (const { part, separator } of visibleParts(root)) {
      if (text) text += separator;
      text += part;
      if (text.length >= max) break;
    }
    return text.slice(0, max);
  };
  const containsVisibleText = (root, needle) => {
    let buffer = '';
    for (const { part, separator } of visibleParts(root)) {
      if (buffer && separator) buffer += ' ';
      buffer += part;
      if (buffer.length < needle.length * 2) continue;
      if (buffer.includes(needle)) return true;
      buffer = buffer.slice(-needle.length);
    }
    return buffer.includes(needle);
  };
  const accessibleName = (element) => {
    const labelText = (labels) => labels.filter(label => visible(label)).map(label => visibleText(label, 12000)).join(' ');
    const referenced = labelledBy(element);
    const image = element.querySelector('img[alt]');
    return normalize(labelText(referenced)) || normalize(element.getAttribute('aria-label')) ||
      normalize(labelText(Array.from(element.labels || []))) || normalize(element.getAttribute('alt')) ||
      (element.matches('input[type="submit"], input[type="reset"], input[type="button"]') ? normalize(element.value) : '') ||
      (element.isContentEditable ? '' : normalize(visibleText(element, 12000))) || (visible(image) ? normalize(image.alt) : '') || normalize(element.getAttribute('placeholder')) ||
      normalize(element.getAttribute('aria-placeholder')) || normalize(element.getAttribute('title'));
  };
  const explicitRole = element => {
    const role = normalize(element.getAttribute('role')).toLowerCase().split(' ')[0];
    return ['button', 'link', 'checkbox', 'radio', 'switch', 'tab', 'textbox', 'searchbox', 'combobox', 'listbox',
      'menuitem', 'menuitemcheckbox', 'menuitemradio', 'option', 'slider', 'spinbutton', 'treeitem', 'scrollbar'].includes(role) ? role : '';
  };
  const roleOf = (element) => {
    const role = explicitRole(element);
    if (role) return role;
    if (!element.matches('a[href], button, input, select, textarea, summary') && !element.isContentEditable) return '';
    if (element.matches('a[href]')) return 'link';
    if (element.matches('select')) return element.multiple || element.size > 1 ? 'listbox' : 'combobox';
    if (element.matches('input')) {
      if (['radio', 'checkbox'].includes(element.type)) return element.type;
      if (element.type === 'search') return 'searchbox';
      if (element.type === 'number') return 'spinbutton';
      if (element.type === 'range') return 'slider';
      if (!['submit', 'button', 'reset', 'image'].includes(element.type)) return 'textbox';
    }
    return element.matches('textarea') || element.isContentEditable ? 'textbox' : 'button';
  };
  const visibleOption = option => {
    if (option.closest('[hidden], [inert], [aria-hidden="true"]')) return false;
    const group = option.closest('optgroup');
    if (group && getComputedStyle(group).display === 'none') return false;
    const style = getComputedStyle(option);
    return style.display !== 'none' && style.visibility === 'visible';
  };
  const editorText = (element) => {
    const contents = element.querySelector('[data-contents="true"]');
    if (!contents || !contents.children.length || contents.textContent !== element.textContent) return;
    const lines = [];
    for (const block of contents.children) {
      if (!block.matches('[data-block="true"]') || !visible(block) || protectedTarget(block)) return;
      const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
      let line = '';
      let breaks = 0;
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        if (node.nodeType === Node.ELEMENT_NODE) {
          if (node.localName === 'br') breaks++;
          else if (!node.matches('div, span, a') || protectedTarget(node)) return;
        } else {
          if (!visible(node.parentElement) || protectedTarget(node.parentElement)) return;
          line += node.nodeValue;
        }
      }
      if (breaks > 1 || (breaks && line)) return;
      lines.push(line);
    }
    const text = lines.join('\n');
    if (text.length <= 2400 && lines.join('') === contents.textContent) return text;
  };
  const stateOf = (element) => {
    const state = {};
    if (element.matches(':disabled, [aria-disabled="true"]')) state.disabled = true;
    if (element.matches('textarea, select, input:not([type="checkbox"], [type="radio"], [type="button"], [type="submit"], [type="reset"], [type="image"])')) {
      state.value = element.value.slice(0, 1000);
    } else if (element.isContentEditable) {
      state.value = visibleText(element, 1000);
      if (command === 'snapshot' && location.origin === 'https://x.com' && element.matches('[role="textbox"]')) {
        state.editorText = editorText(element);
      }
    }
    if (element.required) state.required = true;
    if (element.readOnly) state.readonly = true;
    if (element.matches('input[type="checkbox"], input[type="radio"]')) state.checked = element.indeterminate ? 'mixed' : element.checked;
    if (element.matches('summary')) state.expanded = element.parentElement?.open;
    if (element.matches('select')) {
      state.options = Array.from(element.options)
        .filter(visibleOption)
        .slice(0, 40)
        .map(option => ({ name: normalize(option.label).slice(0, 120), selected: option.selected, disabled: option.matches(':disabled') }));
    }
    for (const key of ['checked', 'pressed', 'expanded', 'selected', 'current', 'required', 'readonly']) {
      const value = element.getAttribute('aria-' + key);
      if (value === 'true' || value === 'false') state[key] = value === 'true';
      if (['mixed', 'page', 'step', 'location', 'date', 'time'].includes(value)) state[key] = value;
    }
    return state;
  };
  const credential = new RegExp(rules.credential, 'i');
  const referencePath = new RegExp(rules.reference, 'i');
  const publicEnd = new RegExp(rules.publicEnd, 'i');
  const restricted = path => credential.test(referencePath.test(path) ? path.replace(publicEnd, '') : path);
  const linkFor = element => {
    if (!element.matches('a[href]')) return;
    let url, path;
    try {
      url = new URL(element.href);
      path = decodeURIComponent(url.pathname);
    } catch { return; }
    if (url.protocol !== 'https:' || url.username || url.password) return;
    if (restricted(path)) return;
    const publicPath = referencePath.test(path);
    const filtered = publicPath ? path.replace(/\/(?:tokens|secrets|sessions|password)\/?$/i, '') : path;
    if (/password|secret|token(?!s\b)|credential|api.?key|signature|session|[a-z0-9_]{40,}/i.test(filtered)) return;
    return url.origin + url.pathname;
  };
  const positionOf = element => {
    const path = [];
    for (let node = element; node.parentElement; node = node.parentElement) {
      path.push(Array.prototype.indexOf.call(node.parentElement.children, node));
    }
    return path.join('.');
  };
  const matchesTarget = (target, element, known = {}) =>
    target.position === (known.position ?? positionOf(element)) &&
    target.role === (known.role ?? roleOf(element)) &&
    target.name === (known.name ?? accessibleName(element)) &&
    target.href === element.href;
  const changed = 'Target changed. Read the page again.';

  try {
    if (window !== window.top || typeof expectedOrigin !== 'string' || location.origin !== expectedOrigin) {
      return fail('Origin or frame mismatch');
    }
    if (!args || typeof args !== 'object' || Array.isArray(args)) return fail('Invalid arguments');
    const challenge = /\bverify (?:that )?you(?:'re| are)(?: a)? human\b|\bare you (?:a )?human\b|checking your browser|complete the security check|verify your (?:identity|humanity)\b|verify (?:that )?you(?:'re| are) not a robot\b/i;
    if (challenge.test(normalize(document.body?.innerText).slice(0, 1200)) ||
        [...document.querySelectorAll('iframe')].some(frame => {
          if (!visible(frame) || !/captcha|challenges\.cloudflare\.com/i.test(frame.src)) return false;
          const url = new URL(frame.src);
          const badge = frame.closest('.grecaptcha-badge') && /\/recaptcha\/(?:api2|enterprise)\/anchor$/.test(url.pathname) &&
            url.searchParams.get('size') === 'invisible';
          return !badge;
        })) {
      return fail('Manual verification required');
    }
    for (const field of document.querySelectorAll('input, textarea')) masked(field);
    if (command === 'hidden' || command === 'json') {
      if (command === 'json' && (!Number.isSafeInteger(args.index) || args.index < 0 ||
          (args.path !== undefined && (!Array.isArray(args.path) || args.path.some(key => typeof key !== 'string'))))) {
        return fail('Invalid JSON index or path');
      }
      const target = command === 'hidden'
        ? [...document.querySelectorAll('input, textarea, select')].filter(node => node.name === args.name)
        : [document.querySelectorAll(jsonScripts)[args.index]];
      const field = target[0];
      if (target.length !== 1 || !field) return fail('Select one unique field or JSON block');
      if (command === 'hidden' && (!args.name || (field.type !== 'hidden' && visible(field)) || masked(field) ||
          (field.parentElement && protectedTarget(field.parentElement)))) return fail('Hidden field unavailable');
      if (!approved) {
        globalThis.hawkBrowserReadTarget = { field: new WeakRef(field), url: location.href };
        return { ready: true };
      }
      const previous = globalThis.hawkBrowserReadTarget;
      delete globalThis.hawkBrowserReadTarget;
      if (previous?.field.deref() !== field || previous.url !== location.href) return fail(changed);
      const readResult = (text, sizeError) => text.length <= 12000 ? { text } : { sizeError };
      if (command === 'hidden') {
        return readResult(field.value, 'Field exceeds size limit');
      }
      const source = field.textContent;
      if (source.length > 1048576) return fail('JSON exceeds size limit');
      let value;
      try {
        value = JSON.parse(source);
      } catch {
        return fail('Invalid JSON');
      }
      for (const key of args.path || []) {
        if (value === null || typeof value !== 'object' || !Object.hasOwn(value, key)) return fail('JSON path not found');
        value = value[key];
      }
      let unsafeNumber = false;
      const text = JSON.stringify(value, (key, item) => {
        if (typeof item === 'number' && (!Number.isFinite(item) ||
            (Number.isInteger(item) && !Number.isSafeInteger(item)))) unsafeNumber = true;
        return item;
      });
      if (unsafeNumber) return fail('JSON contains a number outside the safe range. Select a smaller JSON path.');
      return readResult(text, 'Select a smaller JSON path');
    }
    if (args.selector !== undefined && (typeof args.selector !== 'string' || !args.selector.trim())) return fail('Invalid selector');
    const registry = globalThis.hawkBrowserTargets ??= {
      targets: new Map(), selectors: new WeakMap(), next: 0, prefix: '@' + crypto.randomUUID().slice(0, 8) + '-'
    };
    const byReference = args.selector?.startsWith('@');
    const reference = byReference ? registry.targets.get(args.selector) : undefined;
    const resolved = reference?.ref.deref();
    const targetCurrent = () => {
      if (!byReference) return true;
      if (resolved?.isConnected && matchesTarget(reference, resolved)) return true;
      registry.targets.delete(args.selector);
      return false;
    };
    if (!targetCurrent()) return fail(changed);
    if (command === 'wait') {
      const timeout = args.timeoutMs === undefined ? 5000 : args.timeoutMs;
      if (!Number.isSafeInteger(timeout) || timeout < 0 || timeout > 10000 ||
          (args.selector === undefined) === (args.text === undefined) ||
          (args.text !== undefined && (typeof args.text !== 'string' || !normalize(args.text) || args.text.length > 12000))) {
        return fail('Invalid wait arguments');
      }
      if (args.selector !== undefined) {
        for (const target of resolved ? [resolved] : document.querySelectorAll(args.selector)) {
          if (visible(target) && !protectedTarget(target)) return { text: 'Found' };
        }
      } else if (document.body && containsVisibleText(document.body, normalize(args.text))) {
        return { text: 'Found' };
      }
      return { pending: true };
    }
    if (['read', 'snapshot', 'find'].includes(command)) {
      if (command === 'find' && ((args.role === undefined && args.name === undefined) ||
          [args.role, args.name].some(value => value !== undefined && (typeof value !== 'string' || !normalize(value))))) {
        return fail('Provide a role or name');
      }
      const root = args.selector === undefined ? document.body : resolved || document.querySelector(args.selector);
      if (!visible(root, root !== document.body)) return fail('Visible element not found');
      const roleFilter = command === 'find' ? normalize(args.role).toLowerCase() : '';
      const nameFilter = command === 'find' ? normalize(args.name).toLowerCase() : '';
      const controls = [];
      const query = 'a[href], button, input, select, textarea, summary, [role], [contenteditable]:not([contenteditable="false"])';
      const candidates = root.querySelectorAll(query);
      const structured = command !== 'read';
      const controlsLimit = structured ? 11998 : 5280;
      let used = 0;
      for (let index = root.matches(query) ? -1 : 0; index < candidates.length; index++) {
        const element = index === -1 ? root : candidates[index];
        if (!visible(element) || protectedTarget(element)) continue;
        const role = roleOf(element);
        if (!role || (roleFilter && role !== roleFilter)) continue;
        const name = accessibleName(element);
        if (!name.toLowerCase().includes(nameFilter)) continue;
        const position = positionOf(element);
        let selector = registry.selectors.get(element);
        const previous = registry.targets.get(selector);
        if (!previous || !matchesTarget(previous, element, { position, role, name })) {
          registry.targets.delete(selector);
          selector = registry.prefix + (++registry.next).toString(36);
        }
        const displayName = name.slice(0, 160);
        const href = linkFor(element);
        const state = stateOf(element);
        const entry = structured ? JSON.stringify({ selector, role, name: displayName, state, href }) :
          [selector, role, displayName, href, Object.keys(state).length ? JSON.stringify(state) : ''].filter(Boolean).join(' ');
        if (used + 20 > controlsLimit) break;
        const separator = controls.length ? 1 : 0;
        if (used + separator + entry.length > controlsLimit) continue;
        used += separator + entry.length;
        registry.selectors.set(element, selector);
        registry.targets.delete(selector);
        registry.targets.set(selector, { ref: new WeakRef(element), position, role, name, href: element.href });
        if (registry.targets.size > 1000) registry.targets.delete(registry.targets.keys().next().value);
        controls.push(entry);
        if (controls.length >= 200) break;
      }
      if (structured) return { text: '[' + controls.join(',') + ']' };
      const header = 'Embedded JSON: ' + document.querySelectorAll(jsonScripts).length + '\n';
      const footer = '\n\nControls:\n' + controls.join('\n');
      const text = header + visibleText(root, Math.max(0, 12000 - header.length - footer.length)) + footer;
      return { text, url: location.origin + location.pathname, title: document.title.slice(0, 300) };
    }
    const clicking = ['click', 'upload', 'download'].includes(command);
    if (!clicking && !['type', 'select', 'scroll', 'press', 'history'].includes(command)) return fail('Unknown command');
    if (!await actionCurrent()) return fail('Tab released.');
    if (command === 'history') {
      const back = args.direction === 'back';
      if (!(back ? navigation.canGoBack : navigation.canGoForward)) return fail('No page to go ' + (back ? 'back' : 'forward') + ' to on this site');
      const { committed, finished } = back ? navigation.back() : navigation.forward();
      Promise.allSettled([committed, finished]);
      return { text: 'Navigation started. Check the page.' };
    }
    if (!targetCurrent()) return fail(changed);
    if (command === 'press' && !['Enter', 'Escape'].includes(args.key)) return fail('Invalid key');
    if (command === 'press' && args.key === 'Enter' && !args.selector) return fail('Provide a selector for Enter');
    const dispatchKey = async (keyTarget, key) => {
      const code = key === 'Enter' ? 13 : 27;
      const keyInit = {
        bubbles: true, composed: true, cancelable: true, view: window,
        key, code: key, keyCode: code, which: code
      };
      const downAllowed = keyTarget.dispatchEvent(new KeyboardEvent('keydown', keyInit));
      const pressAllowed = key === 'Enter' && downAllowed
        ? keyTarget.dispatchEvent(new KeyboardEvent('keypress', { ...keyInit, charCode: 13 }))
        : downAllowed;
      if (!await resume(24 + Math.floor(Math.random() * 35))) return null;
      const upTarget = keyTarget.isConnected ? keyTarget : (document.body || document.documentElement);
      upTarget.dispatchEvent(new KeyboardEvent('keyup', keyInit));
      return downAllowed && pressAllowed;
    };
    if (command === 'press' && args.key === 'Escape' && !args.selector) {
      const active = document.activeElement;
      const escapeTarget = active && active !== document.body && active !== document.documentElement &&
        visible(active, false) && !protectedTarget(active) ? active : (document.body || document.documentElement);
      if (await dispatchKey(escapeTarget, 'Escape') === null) return fail('Tab released.');
      return { text: 'Pressed Escape' };
    }
    if (command !== 'scroll' && !args.selector) return fail('Invalid selector');
    const innerScroller = () => {
      let best = null;
      let bestArea = 0;
      for (const node of document.body ? [document.body, ...document.body.querySelectorAll('*')] : []) {
        if (node.matches('textarea, select') || !['auto', 'scroll', 'overlay'].includes(getComputedStyle(node).overflowY)) continue;
        if (node.scrollHeight <= node.clientHeight + 1 || !visible(node) || protectedTarget(node)) continue;
        const rect = node.getBoundingClientRect();
        const width = Math.min(rect.right, window.innerWidth) - Math.max(rect.left, 0);
        const height = Math.min(rect.bottom, window.innerHeight) - Math.max(rect.top, 0);
        if (width < 120 || height < 80) continue;
        const area = width * height;
        if (area > bestArea) {
          best = node;
          bestArea = area;
        }
      }
      return best;
    };
    const pageScroller = document.scrollingElement || document.documentElement;
    const defaultScroller = () => {
      if (pageScroller && pageScroller.scrollHeight > pageScroller.clientHeight + 1 &&
          !['hidden', 'clip'].includes(getComputedStyle(pageScroller).overflowY) &&
          !['hidden', 'clip'].includes(getComputedStyle(document.body || pageScroller).overflowY)) return pageScroller;
      return innerScroller() || pageScroller;
    };
    const unavailable = node => !visible(node) || node.matches(':disabled, [aria-disabled="true"]') || protectedTarget(node);
    const matches = resolved ? [resolved] : args.selector ? document.querySelectorAll(args.selector) : [defaultScroller()];
    if (command === 'upload') {
      const fileField = 'input[type="file"]';
      const fileFields = [...new Set([...matches].flatMap(node => node.matches(fileField) ? [node] :
        [node.closest('label')?.control, ...node.querySelectorAll(fileField)].filter(field => field?.matches(fileField))))];
      if (fileFields.length > 1) {
        const choices = fileFields.slice(0, 10).map(field => ({
          label: normalize(field.getAttribute('aria-label') || [...field.labels].map(label => label.textContent).join(' ')).slice(0, 120),
          id: field.id.slice(0, 120), name: field.name.slice(0, 120), accept: field.accept.slice(0, 120)
        }));
        return fail('Several file fields match. Select one: ' + JSON.stringify(choices));
      }
      if (fileFields.length === 1) {
        fileFields[0].click();
        return { text: 'Clicked' };
      }
    }
    if (matches.length !== 1 || !matches[0]) return fail('Select one unique target');
    const element = matches[0];
    if (unavailable(element)) return fail('Target is unavailable or sensitive');
    if (element.closest('label')?.querySelector(privateField)) {
      return fail('Sensitive or file controls require manual interaction');
    }
    if (command === 'scroll') {
      const pixels = args.pixels === undefined ? element.clientHeight : args.pixels;
      if (!['up', 'down'].includes(args.direction) || !Number.isSafeInteger(pixels) || pixels <= 0) {
        return fail('Invalid scroll arguments');
      }
      const before = element.scrollTop;
      element.scrollBy({ top: args.direction === 'up' ? -pixels : pixels, behavior: 'instant' });
      return { text: JSON.stringify({ top: element.scrollTop, delta: element.scrollTop - before }) };
    }
    const controlFor = node => node.closest('button, input, textarea, select') || node.closest('label')?.control ||
      node.closest('[contenteditable], [role="textbox"]');
    const formFor = (node, ctrl = controlFor(node)) => ctrl?.form || node.closest('form');
    const control = controlFor(element);
    const form = formFor(element, control);
    const target = control || element.closest('[role="checkbox"], [role="button"], label') || element;
    const dialog = element.closest('dialog, [role="dialog"], [role="alertdialog"]');
    if (challenge.test(accessibleName(target)) || [element.closest('label'), form, dialog].some(node =>
      challenge.test(normalize(node?.innerText)))) {
      return fail('Manual verification required');
    }
    if (command === 'press' && args.key === 'Escape') {
      element.focus({ preventScroll: true });
      if (await dispatchKey(element, 'Escape') === null) return fail('Tab released.');
      return { text: 'Pressed Escape' };
    }
    const formAction = Object.getOwnPropertyDescriptor(HTMLFormElement.prototype, 'action').get;
    const formControls = targetForm => [...document.querySelectorAll('button, input')]
      .filter(item => item.form === targetForm);
    const findSubmitter = controls => controls.find(item => ['submit', 'image'].includes(item.type));
    const validFormOrigin = (targetForm, submitter) => {
      const action = submitter?.hasAttribute('formaction') ? submitter.formAction : formAction.call(targetForm);
      try {
        return new URL(action, location.href).origin === expectedOrigin;
      } catch {
        return false;
      }
    };
    const activate = perform => {
      let blocked = false;
      const checkSubmission = event => {
        if (validFormOrigin(event.target, event.submitter)) return;
        event.preventDefault();
        blocked = true;
      };
      window.addEventListener('submit', checkSubmission, true);
      window.addEventListener('submit', checkSubmission);
      try {
        const dispatched = perform();
        if (blocked) return fail('External form destination');
        if (dispatched === false) return { text: 'Click dispatched. Default action prevented. Check the page.' };
        return { text: clicking ? 'Clicked' : 'Pressed Enter' };
      } finally {
        window.removeEventListener('submit', checkSubmission, true);
        window.removeEventListener('submit', checkSubmission);
      }
    };
    const checkLink = node => {
      const link = node.closest('a[href]');
      if (!link) return null;
      const url = new URL(link.getAttribute('href') || '', document.baseURI);
      const downloading = command === 'download';
      if (downloading && ['blob:', 'data:'].includes(url.protocol)) return null;
      if (url.protocol !== 'https:' || url.username || url.password || (link.hasAttribute('download') && !downloading) ||
          restricted(decodeURIComponent(url.pathname))) {
        return fail('Link is not allowed');
      }
      if (downloading) {
        const pointsToThisPage = url.href.split('#')[0] === location.href.split('#')[0];
        return pointsToThisPage ? null : { openUrl: url.href };
      }
      const linkTarget = link.getAttribute('target') ?? document.querySelector('base[target]')?.target;
      if (linkTarget?.toLowerCase() === '_blank' || url.origin !== expectedOrigin) return { openUrl: url.href };
      return null;
    };
    const blockingTypes = ['text', 'search', 'url', 'tel', 'email', 'password', 'date', 'month', 'week', 'time', 'datetime-local', 'number'];
    const implicitInput = node => node.matches('input') && blockingTypes.includes(node.type);
    const enterInput = command === 'press' && args.key === 'Enter' && implicitInput(element);
    const initialSubmitter = enterInput && form ? findSubmitter(formControls(form)) : null;
    if (initialSubmitter && protectedTarget(initialSubmitter)) return fail('Manual control required');
    if (form && (!validFormOrigin(form, control) || (initialSubmitter && !validFormOrigin(form, initialSubmitter)))) {
      return fail('External form destination');
    }
    if (command === 'press') {
      const initialLink = checkLink(element);
      if (initialLink) return initialLink;
      element.focus({ preventScroll: true });
      if (!targetCurrent() || unavailable(element)) return fail(changed);
      const allowed = await dispatchKey(element, 'Enter');
      if (allowed === null) return fail('Tab released.');
      if (!targetCurrent() || unavailable(element)) return fail(changed);
      if (allowed) {
        const currentControl = controlFor(element);
        const currentForm = formFor(element, currentControl);
        if (currentForm?.isConnected && enterInput) {
          const controls = formControls(currentForm);
          const submitter = findSubmitter(controls);
          if (currentForm !== form || submitter !== initialSubmitter || !implicitInput(element)) return fail(changed);
          if (submitter && protectedTarget(submitter)) return fail('Manual control required');
          if (!validFormOrigin(currentForm, submitter)) return fail('External form destination');
          if (submitter?.matches(':disabled, [aria-disabled="true"]')) {
            return { text: 'Pressed Enter. Submit button is disabled.' };
          }
          if (submitter) {
            return activate(() => submitter.click());
          } else if (!controls.some(item => item !== element && implicitInput(item))) {
            return activate(() => HTMLFormElement.prototype.requestSubmit.call(currentForm));
          }
        } else if (element.matches('button, summary, a[href], input[type="button"], input[type="submit"], input[type="reset"], input[type="image"]')) {
          if (currentForm && !validFormOrigin(currentForm, currentControl)) return fail('External form destination');
          const activeLink = checkLink(element);
          if (activeLink) return activeLink;
          return activate(() => element.click());
        }
      }
      return { text: 'Pressed Enter' };
    }
    if (command === 'select') {
      if (!element.matches('select') || typeof args.value !== 'string' || args.value.length > 12000) return fail('Invalid selection');
      const options = Array.from(element.options).filter(option => !option.matches(':disabled') && visibleOption(option));
      const matching = options.filter(option => option.value === args.value || option.label.trim() === args.value);
      if (matching.length !== 1) return fail('Select one available option');
      element.selectedIndex = matching[0].index;
      element.dispatchEvent(new Event('input', { bubbles: true }));
      element.dispatchEvent(new Event('change', { bubbles: true }));
      return { text: 'Selected' };
    }
    if (clicking) {
      const randomBetween = (min, max) => min + Math.floor(Math.random() * (max - min + 1));
      const clampInside = (value, start, size) => size <= 3
        ? Math.round(start + size / 2)
        : Math.round(Math.min(start + size - 1, Math.max(start + 1, value)));
      const pickCoordinate = (start, size) => {
        const spread = Math.min(size * 0.28, 36);
        const offset = (Math.random() + Math.random() - 1) * spread;
        return clampInside(start + size / 2 + offset, start, size);
      };
      const hitVisible = node => Boolean(node?.isConnected && !node.closest('[hidden], [inert]') &&
        node.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }));
      const labelControl = element.matches('label') ? element.control : null;
      const safeDescendant = hit => {
        if (!hit || !element.contains(hit)) return false;
        for (let node = hit; node && node !== element; node = node.parentElement) {
          if (node.matches(':disabled, [aria-disabled="true"]') || sensitive(node)) {
            return false;
          }
          if (node === labelControl) continue;
          if (node.matches('a, button, input, select, textarea, summary, label, iframe, audio, video, details') ||
              explicitRole(node) || (node.isContentEditable && (!element.isContentEditable || node.hasAttribute('contenteditable')))) {
            return false;
          }
        }
        return true;
      };
      const hitAt = (x, y) => {
        const hit = document.elementFromPoint(x, y);
        return safeDescendant(hit) ? hit : null;
      };
      const bounds = element.getBoundingClientRect();
      const outside = bounds.top < 0 || bounds.bottom > window.innerHeight;
      element.scrollIntoView({ block: outside ? 'center' : 'nearest', inline: 'nearest', behavior: 'instant' });
      if (!await resume(randomBetween(22, 48))) return fail('Tab released.');
      if (!targetCurrent()) return fail(changed);
      if (unavailable(element)) return fail('Click cancelled');
      const rect = element.getBoundingClientRect();
      const left = Math.max(0, rect.left);
      const top = Math.max(0, rect.top);
      const width = Math.min(window.innerWidth, rect.right) - left;
      const height = Math.min(window.innerHeight, rect.bottom) - top;
      if (width <= 0 || height <= 0) return fail('Target is unavailable or sensitive');
      let clientX = pickCoordinate(left, width);
      let clientY = pickCoordinate(top, height);
      if (!hitAt(clientX, clientY)) {
        const points = [[0.5, 0.5], [0.2, 0.5], [0.8, 0.5], [0.5, 0.2], [0.5, 0.8]];
        const point = points.find(([x, y]) => hitAt(left + width * x, top + height * y));
        if (!point) return fail('Click cancelled');
        clientX = left + width * point[0];
        clientY = top + height * point[1];
      }
      const initialLink = checkLink(element);
      if (initialLink) return initialLink;
      const cursor = globalThis.hawkBrowserCursor ??= {
        x: Math.round(window.innerWidth * (0.3 + Math.random() * 0.4)),
        y: Math.round(window.innerHeight * (0.25 + Math.random() * 0.4)),
        target: null
      };
      const dx = clientX - cursor.x;
      const dy = clientY - cursor.y;
      const distance = Math.hypot(dx, dy) || 1;
      const step = Math.min(distance, randomBetween(3, 9));
      let entryX = clampInside(clientX - (dx / distance) * step, left, width);
      let entryY = clampInside(clientY - (dy / distance) * step, top, height);
      let hoverTarget = hitAt(entryX, entryY);
      if (!hoverTarget) {
        entryX = clientX;
        entryY = clientY;
        hoverTarget = hitAt(clientX, clientY);
      }
      if (!hoverTarget) return fail('Click cancelled');
      const approachStep = Math.min(distance, randomBetween(5, 16));
      const approachDx = Math.round((dx / distance) * approachStep);
      const approachDy = Math.round((dy / distance) * approachStep);
      const chromeX = Math.max(0, Math.round((window.outerWidth - window.innerWidth) / 2));
      const chromeY = Math.max(0, Math.round(window.outerHeight - window.innerHeight));
      const send = (node, type, {
        x = clientX, y = clientY, button = 0, buttons = 0, detail = 0, pressure = 0,
        movementX = 0, movementY = 0, bubbles = true, cancelable = true, relatedTarget = null
      } = {}) => {
        const isMouse = type.startsWith('mouse');
        const EventType = isMouse ? MouseEvent : PointerEvent;
        const init = {
          bubbles, composed: bubbles, cancelable, view: window, detail, button, buttons,
          clientX: x, clientY: y,
          screenX: Math.round((window.screenX || 0) + chromeX + x),
          screenY: Math.round((window.screenY || 0) + chromeY + y),
          movementX, movementY, relatedTarget
        };
        if (!isMouse) Object.assign(init, { pointerId: 1, pointerType: 'mouse', isPrimary: true, pressure });
        return node.dispatchEvent(new EventType(type, init));
      };
      const previous = cursor.target?.deref();
      const leftTarget = previous?.isConnected && previous !== hoverTarget ? previous : null;
      if (leftTarget && !hoverTarget.contains(leftTarget) && !leftTarget.contains(hoverTarget)) {
        send(leftTarget, 'pointerout', { x: cursor.x, y: cursor.y, button: -1, relatedTarget: hoverTarget });
        send(leftTarget, 'mouseout', { x: cursor.x, y: cursor.y, relatedTarget: hoverTarget });
      }
      if (!previous?.isConnected || previous !== hoverTarget) {
        send(hoverTarget, 'pointerover', { x: entryX, y: entryY, button: -1, relatedTarget: leftTarget });
        send(element, 'pointerenter', { x: entryX, y: entryY, button: -1, bubbles: false, cancelable: false, relatedTarget: leftTarget });
        send(hoverTarget, 'mouseover', { x: entryX, y: entryY, relatedTarget: leftTarget });
        send(element, 'mouseenter', { x: entryX, y: entryY, bubbles: false, cancelable: false, relatedTarget: leftTarget });
      }
      send(hoverTarget, 'pointermove', { x: entryX, y: entryY, button: -1, movementX: approachDx, movementY: approachDy });
      send(hoverTarget, 'mousemove', { x: entryX, y: entryY, movementX: approachDx, movementY: approachDy });
      if (!await resume(randomBetween(14, 28))) return fail('Tab released.');
      if (entryX !== clientX || entryY !== clientY) {
        const moveTarget = hitAt(clientX, clientY);
        if (!moveTarget) return fail('Click cancelled');
        send(moveTarget, 'pointermove', { button: -1, movementX: clientX - entryX, movementY: clientY - entryY });
        send(moveTarget, 'mousemove', { movementX: clientX - entryX, movementY: clientY - entryY });
      }
      if (!await resume(randomBetween(18, 45))) return fail('Tab released.');
      if (!targetCurrent()) return fail(changed);
      if (unavailable(element)) return fail('Click cancelled');
      const pressTarget = hitAt(clientX, clientY);
      if (!pressTarget) return fail('Click cancelled');
      const pointerDown = send(pressTarget, 'pointerdown', { buttons: 1, pressure: 0.5 });
      const mouseDown = pointerDown && send(pressTarget, 'mousedown', { buttons: 1, detail: 1 });
      if (mouseDown) {
        element.focus({ preventScroll: true });
        if (document.activeElement !== element) control?.focus?.({ preventScroll: true });
      }
      if (!await resume(randomBetween(42, 95))) return fail('Tab released.');
      const releaseNode = safeDescendant(pressTarget) && hitVisible(pressTarget)
        ? pressTarget
        : (hitVisible(element) ? element : document.documentElement);
      send(releaseNode, 'pointerup');
      if (pointerDown) send(releaseNode, 'mouseup', { detail: 1 });
      cursor.x = clientX;
      cursor.y = clientY;
      cursor.target = hitVisible(releaseNode) && releaseNode !== document.documentElement ? new WeakRef(releaseNode) : null;
      const clickTarget = hitAt(clientX, clientY);
      if (!hitVisible(element) || !clickTarget) {
        return { text: 'Press dispatched. Target hidden or covered. Check the page before any further action.' };
      }
      if (clickTarget !== releaseNode || !targetCurrent()) return fail(changed);
      if (protectedTarget(element) || protectedTarget(releaseNode) || element.matches(':disabled, [aria-disabled="true"]')) {
        return fail('Click cancelled');
      }
      const releaseControl = controlFor(releaseNode);
      const releaseForm = formFor(releaseNode, releaseControl);
      if (releaseForm && !validFormOrigin(releaseForm, releaseControl)) return fail('External form destination');
      const activeLink = checkLink(releaseNode);
      if (activeLink) return activeLink;
      return activate(() => send(releaseNode, 'click', { detail: 1 }));
    }
    if (typeof args.text !== 'string' || args.text.length > 12000) return fail('Invalid text');
    if (element.readOnly || element.matches('[aria-readonly="true"]')) return fail('Target is read-only');
    const initialType = element.type;
    const writable = () => targetCurrent() && !unavailable(element) && element.type === initialType &&
      !element.readOnly && !element.matches('[aria-readonly="true"]');
    if (element.matches('textarea, input') && ['textarea', 'text', 'number', 'search', 'url', 'email', 'tel', 'date', 'time', 'datetime-local'].includes(element.type)) {
      element.focus();
      if (!writable()) return fail(changed);
      const input = { bubbles: true, composed: true, inputType: 'insertText', data: args.text };
      if (!element.dispatchEvent(new InputEvent('beforeinput', { ...input, cancelable: true }))) return fail('Input cancelled');
      if (!writable()) return fail(changed);
      const prototype = element.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      const setValue = Object.getOwnPropertyDescriptor(prototype, 'value').set;
      const previous = element.value;
      setValue.call(element, args.text);
      if (element.validity.badInput || (args.text && !element.value)) {
        setValue.call(element, previous);
        return fail('Invalid field value');
      }
      element.dispatchEvent(new InputEvent('input', input));
      element.dispatchEvent(new Event('change', { bubbles: true }));
    } else if (element.isContentEditable) {
      if (!args.text && !element.textContent && !element.querySelector('img, video, audio, [contenteditable="false"]')) {
        return { text: 'Already empty' };
      }
      element.focus();
      if (!writable() || !element.isContentEditable) return fail(changed);
      const selection = window.getSelection();
      selection.selectAllChildren(element);
      if (!document.execCommand(args.text ? 'insertText' : 'delete', false, args.text)) return fail('Editor rejected input');
    } else {
      return fail('Target is not a text field');
    }
    return { text: 'Text replaced' };
  } catch {
    return fail('Unable to perform command');
  }
}
