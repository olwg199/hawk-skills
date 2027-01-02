import { pathRules } from './permissions.js';

export async function actOnPage(command, args = {}, expectedOrigin, approved = false, rules = pathRules) {
  const jsonScripts = 'script[type="application/json"], script[type="application/ld+json"]';
  const supportedKeys = ['Enter', 'Escape', 'Tab', 'Backspace', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'];
  const limit = value => String(value).slice(0, 12000);
  const fail = message => ({ error: limit(message) });
  const docOf = node => node?.ownerDocument || document;
  const winOf = node => docOf(node).defaultView || window;
  const styleOf = node => {
    const view = winOf(node);
    return typeof view?.getComputedStyle === 'function' ? view.getComputedStyle(node) : getComputedStyle(node);
  };
  const composedParent = node => {
    if (!node) return null;
    if (node.assignedSlot) return node.assignedSlot;
    if (node.parentElement) return node.parentElement;
    const rootNode = node.getRootNode?.();
    return rootNode && rootNode !== node ? (rootNode.host ?? null) : null;
  };
  const closestComposed = (node, selector) => {
    for (let cur = node; cur;) {
      if (cur.matches?.(selector)) return cur;
      const next = composedParent(cur);
      if (!next) return cur.closest?.(selector) ?? null;
      cur = next;
    }
    return null;
  };
  const visible = (element, requireBox = true) => {
    if (!element || !element.isConnected || closestComposed(element, '[hidden], [inert], [aria-hidden="true"]')) return false;
    if (!element.checkVisibility?.({ checkOpacity: true, checkVisibilityCSS: true })) return false;
    if (!requireBox) return true;
    const rect = element.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };
  const privateField = 'input[type="hidden"], input[type="password"], input[type="file"]';
  const normalize = value => (value || '').replace(/\s+/g, ' ').trim();
  const labelledBy = element => {
    const rootNode = element.getRootNode?.();
    const ownerDoc = docOf(element);
    return normalize(element.getAttribute('aria-labelledby')).split(' ')
      .filter(Boolean)
      .map(id => rootNode?.getElementById?.(id) || ownerDoc.getElementById?.(id))
      .filter(Boolean);
  };
  const maskedFields = globalThis.hawkBrowserMaskedFields ??= new WeakSet();
  const masked = element => {
    if (maskedFields.has(element)) return true;
    const privateInput = element.matches?.('input[type="password"], input[type="file"]');
    const security = styleOf(element).webkitTextSecurity;
    if (!privateInput && (!security || security === 'none')) return false;
    if (privateInput || element.matches?.('input, textarea, select, [contenteditable]:not([contenteditable="false"])')) {
      maskedFields.add(element);
    }
    return true;
  };
  const sensitive = element => Boolean(element.matches?.(privateField) || masked(element));
  const protectedTarget = element => {
    for (let node = element; node; node = composedParent(node)) {
      if (sensitive(node) || (node.matches?.('label') && node.control && sensitive(node.control))) return true;
    }
    return false;
  };
  const isIframe = node => Boolean(node && (node.localName === 'iframe' || node.tagName === 'IFRAME'));
  const isCaptchaFrame = frame => {
    if (!visible(frame) || !/captcha|challenges\.cloudflare\.com/i.test(frame.src || '')) return false;
    try {
      const url = new URL(frame.src);
      const badge = closestComposed(frame, '.grecaptcha-badge') && /\/recaptcha\/(?:api2|enterprise)\/anchor$/.test(url.pathname) &&
        url.searchParams.get('size') === 'invisible';
      return !badge;
    } catch {
      return true;
    }
  };
  const sameOriginDoc = frame => {
    try {
      const doc = frame.contentDocument;
      const docOrigin = doc?.defaultView?.origin || doc?.location?.origin;
      return doc && docOrigin === expectedOrigin ? doc : null;
    } catch {
      return null;
    }
  };
  const framesConnected = (frameChain, element) => {
    for (const frame of frameChain) {
      if (!frame?.isConnected || !visible(frame) || !sameOriginDoc(frame)) return false;
    }
    if (element && frameChain.length) {
      const leafDoc = sameOriginDoc(frameChain.at(-1));
      if (leafDoc && docOf(element) !== leafDoc) return false;
    }
    return true;
  };
  function* walkRoots(root, frameChain = [], depth = 0) {
    if (!root || depth > 8) return;
    const doc = docOf(root);
    const win = winOf(root);
    yield { root, doc, win, frameChain };
    if (root.shadowRoot) {
      yield* walkRoots(root.shadowRoot, frameChain, depth + 1);
    }
    if (isIframe(root) && visible(root) && !isCaptchaFrame(root)) {
      const innerDoc = sameOriginDoc(root);
      const innerRoot = innerDoc?.body || innerDoc?.documentElement;
      if (innerRoot) yield* walkRoots(innerRoot, [...frameChain, root], depth + 1);
      return;
    }
    if (typeof root.querySelectorAll !== 'function') return;
    for (const node of root.querySelectorAll('*')) {
      if (node.shadowRoot) {
        yield* walkRoots(node.shadowRoot, frameChain, depth + 1);
      }
      if (isIframe(node) && visible(node) && !isCaptchaFrame(node)) {
        const innerDoc = sameOriginDoc(node);
        const innerRoot = innerDoc?.body || innerDoc?.documentElement;
        if (innerRoot) yield* walkRoots(innerRoot, [...frameChain, node], depth + 1);
      }
    }
  }
  let bodyScopes = null;
  const scopesOf = (root, frameChain = []) => {
    if (root === document.body && !frameChain.length) {
      return (bodyScopes ??= [...walkRoots(document.body)]);
    }
    return walkRoots(root, frameChain);
  };
  class SelectorError extends Error {}
  const deepQuerySelectorAll = (root, selector, frameChain = []) => {
    const found = [];
    const seen = new Set();
    const tryAdd = (element, frames) => {
      if (!element || seen.has(element)) return;
      try {
        if (!element.matches?.(selector)) return;
      } catch (error) {
        if (error?.name === 'SyntaxError') throw new SelectorError();
        return;
      }
      seen.add(element);
      found.push({ element, frameChain: frames });
    };
    for (const scope of scopesOf(root, frameChain)) {
      if (scope.root === scope.doc.body) tryAdd(scope.doc.documentElement, scope.frameChain);
      tryAdd(scope.root, scope.frameChain);
      let list;
      try {
        list = scope.root.querySelectorAll?.(selector) ?? [];
      } catch (error) {
        if (error?.name === 'SyntaxError') throw new SelectorError();
        continue;
      }
      for (const element of list) {
        if (seen.has(element)) continue;
        seen.add(element);
        found.push({ element, frameChain: scope.frameChain });
      }
    }
    return found;
  };
  const deepActiveElement = (frames = []) => {
    let active = document.activeElement;
    for (let hop = 0; hop < 16 && active; hop++) {
      if (active.shadowRoot?.activeElement) {
        active = active.shadowRoot.activeElement;
        continue;
      }
      if (isIframe(active)) {
        const inner = sameOriginDoc(active);
        if (inner?.activeElement) {
          frames.push(active);
          active = inner.activeElement;
          continue;
        }
      }
      break;
    }
    return active;
  };
  const isScrollContainer = node => ['auto', 'scroll', 'overlay'].includes(styleOf(node).overflowY) && node.scrollHeight > node.clientHeight + 1;
  const frameGeometry = frame => {
    for (let node = frame; node; node = composedParent(node)) {
      const style = styleOf(node);
      if (style.rotate && style.rotate !== 'none') return null;
      if (style.scale && style.scale !== 'none' && style.scale.split(' ').some(value => parseFloat(value) <= 0)) return null;
      if (style.transform && style.transform !== 'none') {
        const matrix = new DOMMatrixReadOnly(style.transform);
        if (!matrix.is2D || matrix.b || matrix.c || matrix.a <= 0 || matrix.d <= 0) return null;
      }
    }
    const rect = frame.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const scaleX = rect.width / (frame.offsetWidth || rect.width);
    const scaleY = rect.height / (frame.offsetHeight || rect.height);
    const style = styleOf(frame);
    return {
      rect, scaleX, scaleY,
      x: rect.left + ((frame.clientLeft || 0) + (parseFloat(style.paddingLeft) || 0)) * scaleX,
      y: rect.top + ((frame.clientTop || 0) + (parseFloat(style.paddingTop) || 0)) * scaleY
    };
  };
  const deepElementFromPoint = (x, y) => {
    let curRoot = document;
    let curX = x;
    let curY = y;
    let hit = null;
    for (let hop = 0; hop < 16; hop++) {
      const next = curRoot?.elementFromPoint?.(curX, curY);
      if (!next || next === hit) break;
      hit = next;
      if (hit.shadowRoot?.elementFromPoint) {
        curRoot = hit.shadowRoot;
        continue;
      }
      if (isIframe(hit)) {
        const inner = sameOriginDoc(hit);
        if (!inner?.elementFromPoint) return null;
        const geometry = frameGeometry(hit);
        if (!geometry) return null;
        curX = (curX - geometry.x) / geometry.scaleX;
        curY = (curY - geometry.y) / geometry.scaleY;
        curRoot = inner;
        continue;
      }
      break;
    }
    return isIframe(hit) ? null : hit;
  };
  const viewportRect = (element, frameChain = []) => {
    const raw = element.getBoundingClientRect();
    let left = raw.left;
    let top = raw.top;
    let right = raw.right;
    let bottom = raw.bottom;
    for (let index = frameChain.length - 1; index >= 0; index--) {
      const frame = frameChain[index];
      const frameWin = frame.contentWindow || window;
      left = Math.max(0, left);
      top = Math.max(0, top);
      right = Math.min(frameWin.innerWidth, right);
      bottom = Math.min(frameWin.innerHeight, bottom);
      if (right <= left || bottom <= top) return { left: 0, top: 0, width: 0, height: 0 };
      const geometry = frameGeometry(frame);
      if (!geometry) return { left: 0, top: 0, width: 0, height: 0 };
      const { rect, x, y, scaleX, scaleY } = geometry;
      left = Math.max(rect.left, x + left * scaleX);
      top = Math.max(rect.top, y + top * scaleY);
      right = Math.min(rect.right, x + right * scaleX);
      bottom = Math.min(rect.bottom, y + bottom * scaleY);
    }
    left = Math.max(0, left);
    top = Math.max(0, top);
    right = Math.min(window.innerWidth, right);
    bottom = Math.min(window.innerHeight, bottom);
    return { left, top, width: Math.max(0, right - left), height: Math.max(0, bottom - top) };
  };
  const scrollTargetIntoView = (element, frameChain = []) => {
    const view = winOf(element);
    const bounds = element.getBoundingClientRect();
    const outside = bounds.top < 0 || bounds.bottom > view.innerHeight;
    element.scrollIntoView({ block: outside ? 'center' : 'nearest', inline: 'nearest', behavior: 'instant' });
    if (!frameChain.length) return;
    const after = viewportRect(element, frameChain);
    if (after.width > 0 && after.height > 0) return;
    let targetTop = element.getBoundingClientRect().top;
    let targetBottom = element.getBoundingClientRect().bottom;
    for (let index = frameChain.length - 1; index >= 0; index--) {
      const frame = frameChain[index];
      const parentWin = winOf(frame);
      const fr = frame.getBoundingClientRect();
      if (fr.height <= parentWin.innerHeight) {
        frame.scrollIntoView?.({ block: 'center', inline: 'nearest', behavior: 'instant' });
      } else if (fr.right <= 0 || fr.left >= parentWin.innerWidth) {
        frame.scrollIntoView?.({ block: 'nearest', inline: 'nearest', behavior: 'instant' });
      }
      const geometry = frameGeometry(frame);
      if (!geometry) return;
      targetTop = geometry.y + targetTop * geometry.scaleY;
      targetBottom = geometry.y + targetBottom * geometry.scaleY;
      if (fr.height <= parentWin.innerHeight) continue;
      if (targetTop < 0 || targetBottom > parentWin.innerHeight) {
        const delta = Math.round((targetTop + targetBottom) / 2 - parentWin.innerHeight / 2);
        let scrolled = false;
        for (let anc = composedParent(frame); anc && anc !== docOf(frame).body; anc = composedParent(anc)) {
          if (!isScrollContainer(anc)) continue;
          const prevTop = anc.scrollTop;
          anc.scrollBy?.({ top: delta, behavior: 'instant' });
          if (anc.scrollTop !== prevTop) {
            const moved = anc.scrollTop - prevTop;
            targetTop -= moved;
            targetBottom -= moved;
            scrolled = true;
            break;
          }
        }
        if (!scrolled) {
          parentWin.scrollBy?.({ top: delta, behavior: 'instant' });
          targetTop -= delta;
          targetBottom -= delta;
        }
      }
    }
  };
  function* visibleParts(root) {
    const replaced = new WeakSet();
    let block;
    let pendingSpace = false;
    function* emitText(textNode, scopeDoc) {
      const slot = textNode.assignedSlot;
      if (slot && (protectedTarget(slot) || closestComposed(slot, '[hidden], [inert], [aria-hidden="true"]'))) return;
      const parent = textNode.parentElement || (textNode.parentNode?.host ?? null);
      if (!parent || closestComposed(parent, 'script, style, template, noscript, textarea, select, option, svg')) return;
      const raw = textNode.nodeValue;
      if (!raw || !visible(parent, parent !== scopeDoc.body) || protectedTarget(parent)) return;
      const part = normalize(raw);
      if (!part) {
        pendingSpace = true;
        return;
      }
      let container = slot || parent;
      while (composedParent(container) && ['inline', 'contents'].includes(styleOf(container).display)) {
        container = composedParent(container);
      }
      let separator = '';
      if (block !== container) separator = '\n';
      else if (pendingSpace || /^\s/.test(raw)) separator = ' ';
      yield { part, separator };
      pendingSpace = /\s$/.test(raw);
      block = container;
    }
    function* walkTree(nodeRoot, depth) {
      if (depth > 8) return;
      const scopeDoc = docOf(nodeRoot);
      if (typeof scopeDoc.createTreeWalker !== 'function') return;
      const walker = scopeDoc.createTreeWalker(nodeRoot, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
        acceptNode: node => replaced.has(node.parentNode) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT
      });
      for (let node = nodeRoot; node; node = walker.nextNode()) {
        if (node.nodeValue != null) {
          yield* emitText(node, scopeDoc);
        } else if (node.shadowRoot) {
          replaced.add(node);
          yield* walkTree(node.shadowRoot, depth + 1);
        } else if (node.localName === 'slot' && typeof node.assignedNodes === 'function') {
          const assigned = node.assignedNodes();
          if (assigned.length) {
            replaced.add(node);
            for (const child of assigned) yield* walkTree(child, depth);
          }
        } else if (isIframe(node) && visible(node) && !isCaptchaFrame(node)) {
          const inner = sameOriginDoc(node);
          if (inner?.body) {
            block = undefined;
            yield* walkTree(inner.body, depth + 1);
            block = undefined;
          }
        } else if (node.localName === 'br' && visible(node, false)) {
          block = null;
        }
      }
    }
    yield* walkTree(root, 0);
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
  const accessibleName = element => {
    const labelText = labels => labels.filter(label => visible(label)).map(label => visibleText(label, 12000)).join(' ');
    const referenced = labelledBy(element);
    const image = element.querySelector?.('img[alt]');
    return normalize(labelText(referenced)) || normalize(element.getAttribute('aria-label')) ||
      normalize(labelText(Array.from(element.labels || []))) || normalize(element.getAttribute('alt')) ||
      (element.matches?.('input[type="submit"], input[type="reset"], input[type="button"]') ? normalize(element.value) : '') ||
      (element.isContentEditable ? '' : normalize(visibleText(element, 12000))) || (visible(image) ? normalize(image.alt) : '') ||
      normalize(element.getAttribute('placeholder')) || normalize(element.getAttribute('aria-placeholder')) || normalize(element.getAttribute('title'));
  };
  const explicitRole = element => {
    const role = normalize(element.getAttribute?.('role')).toLowerCase().split(' ')[0];
    return ['button', 'link', 'checkbox', 'radio', 'switch', 'tab', 'textbox', 'searchbox', 'combobox', 'listbox',
      'menuitem', 'menuitemcheckbox', 'menuitemradio', 'option', 'slider', 'spinbutton', 'treeitem', 'scrollbar'].includes(role) ? role : '';
  };
  const roleOf = element => {
    const role = explicitRole(element);
    if (role) return role;
    if (!element.matches?.('a[href], button, input, select, textarea, summary') && !element.isContentEditable) return '';
    if (element.matches?.('a[href]')) return 'link';
    if (element.matches?.('select')) return element.multiple || element.size > 1 ? 'listbox' : 'combobox';
    if (element.matches?.('input')) {
      if (['radio', 'checkbox'].includes(element.type)) return element.type;
      if (element.type === 'search') return 'searchbox';
      if (element.type === 'number') return 'spinbutton';
      if (element.type === 'range') return 'slider';
      if (!['submit', 'button', 'reset', 'image'].includes(element.type)) return 'textbox';
    }
    return element.matches?.('textarea') || element.isContentEditable ? 'textbox' : 'button';
  };
  const visibleOption = option => {
    if (closestComposed(option, '[hidden], [inert], [aria-hidden="true"]')) return false;
    const group = closestComposed(option, 'optgroup');
    if (group && styleOf(group).display === 'none') return false;
    const style = styleOf(option);
    return style.display !== 'none' && style.visibility === 'visible';
  };
  const editorText = element => {
    const contents = element.querySelector?.('[data-contents="true"]');
    if (!contents || !contents.children.length || contents.textContent !== element.textContent) return;
    const lines = [];
    for (const block of contents.children) {
      if (!block.matches('[data-block="true"]') || !visible(block) || protectedTarget(block)) return;
      const walker = docOf(block).createTreeWalker(block, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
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
  const stateOf = element => {
    const state = {};
    if (element.matches?.(':disabled, [aria-disabled="true"]')) state.disabled = true;
    if (element.matches?.('textarea, select, input:not([type="checkbox"], [type="radio"], [type="button"], [type="submit"], [type="reset"], [type="image"])')) {
      state.value = element.value.slice(0, 1000);
    } else if (element.isContentEditable) {
      state.value = visibleText(element, 1000);
      if (command === 'snapshot' && location.origin === 'https://x.com' && element.matches?.('[role="textbox"]')) {
        state.editorText = editorText(element);
      }
    }
    if (element.required) state.required = true;
    if (element.readOnly) state.readonly = true;
    if (element.matches?.('input[type="checkbox"], input[type="radio"]')) state.checked = element.indeterminate ? 'mixed' : element.checked;
    if (element.matches?.('summary')) state.expanded = element.parentElement?.open;
    if (element.matches?.('select')) {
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
    if (!element.matches?.('a[href]')) return;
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
  const targetIdentity = element => ({ role: roleOf(element), name: accessibleName(element), href: element.href });
  const matchesTarget = (target, element, known = {}) =>
    target.role === (known.role ?? roleOf(element)) &&
    target.name === (known.name ?? accessibleName(element)) &&
    target.href === element.href;
  const changed = 'Target changed. Read the page again.';
  const challenge = /\bverify (?:that )?you(?:'re| are)(?: a)? human\b|\bare you (?:a )?human\b|checking your browser|complete the security check|verify your (?:identity|humanity)\b|verify (?:that )?you(?:'re| are) not a robot\b/i;

  const pendingStore = globalThis.hawkBrowserPendingActions ??= new Map();
  const savePending = data => {
    const token = crypto.randomUUID();
    pendingStore.set(token, data);
    if (pendingStore.size > 20) pendingStore.delete(pendingStore.keys().next().value);
    return token;
  };
  const submitGuards = globalThis.hawkBrowserSubmitGuards ??= new Map();
  const linkTarget = link => link.getAttribute('target') ?? docOf(link).querySelector?.('base[target]')?.target;
  const linkUrl = link => {
    try {
      return new URL(link.getAttribute('href') || '', docOf(link).baseURI || location.href);
    } catch {
      return null;
    }
  };
  const armActivationGuard = (element, frameChain, token, submission, selected = element) => {
    submitGuards.get(token)?.cleanup();
    const targets = new Set([window]);
    for (const frame of frameChain) {
      if (frame?.contentWindow) targets.add(frame.contentWindow);
    }
    for (let cur = element; cur; cur = composedParent(cur)) {
      const rootNode = cur.getRootNode?.();
      if (rootNode?.host) targets.add(rootNode);
    }
    const knownForm = formFor(element);
    if (knownForm) targets.add(knownForm);
    const listeners = [...targets].filter(node => typeof node?.addEventListener === 'function');
    const guard = { url: location.href, blocked: false, cleanup: () => {} };
    const link = closestComposed(element, 'a[href]');
    const href = link && linkUrl(link)?.href;
    const target = link && linkTarget(link);
    const download = link?.getAttribute('download');
    const action = closestComposed(element,
      'button, [role="button"], input[type="submit"], input[type="button"], input[type="reset"], input[type="image"]') || selected;
    const identity = targetIdentity(action);
    const actionCurrent = () => framesConnected(frameChain, action) && !unavailable(action) && matchesTarget(identity, action);
    const forwarded = submission?.submitter || closestComposed(element, 'label')?.control;
    const submitterIdentity = submission?.submitter && roleOf(submission.submitter) ? targetIdentity(submission.submitter) : null;
    let activated = false;
    const onClick = event => {
      if (!event.isTrusted) return;
      const path = event.composedPath();
      if (!activated) {
        const expected = path.includes(action) || (forwarded && path.includes(forwarded));
        const submitterChanged = submitterIdentity && !matchesTarget(submitterIdentity, submission.submitter);
        if (!expected || !actionCurrent() || submitterChanged) {
          guard.blocked = changed;
          event.preventDefault();
          event.stopImmediatePropagation();
          return;
        }
        activated = true;
      }
      const clicked = path.find(node => node.matches?.('a[href]')) ?? null;
      if (!link && !clicked) return;
      if (href && clicked === link && linkUrl(link)?.href === href &&
          linkTarget(link) === target && link.getAttribute('download') === download) return;
      guard.blocked = 'Click cancelled';
      event.preventDefault();
      event.stopImmediatePropagation();
    };
    const onSubmit = event => {
      const targetForm = event.target;
      if (!targetForm || !validFormOrigin(targetForm, event.submitter)) guard.blocked = 'External form destination';
      else if (submission && (submission.form !== targetForm || submission.submitter !== event.submitter)) guard.blocked = changed;
      else if (submission && !activated && !actionCurrent()) guard.blocked = changed;
      else return;
      event.preventDefault?.();
      event.stopImmediatePropagation?.();
    };
    for (const targetNode of listeners) {
      targetNode.addEventListener('click', onClick, true);
      targetNode.addEventListener('click', onClick, false);
      targetNode.addEventListener('submit', onSubmit, true);
      targetNode.addEventListener('submit', onSubmit, false);
    }
    let cleaned = false;
    const cleanup = () => {
      if (cleaned) return;
      cleaned = true;
      clearTimeout(timer);
      for (const targetNode of listeners) {
        targetNode.removeEventListener('click', onClick, true);
        targetNode.removeEventListener('click', onClick, false);
        targetNode.removeEventListener('submit', onSubmit, true);
        targetNode.removeEventListener('submit', onSubmit, false);
      }
      if (submitGuards.get(token) === guard) submitGuards.delete(token);
    };
    const timer = typeof setTimeout === 'function' ? setTimeout(cleanup, 5000) : undefined;
    timer?.unref?.();
    guard.cleanup = cleanup;
    submitGuards.set(token, guard);
    if (submitGuards.size > 20) submitGuards.values().next().value?.cleanup();
  };

  const controlFor = node => closestComposed(node, 'button, input, textarea, select') || closestComposed(node, 'label')?.control ||
    closestComposed(node, '[contenteditable], [role="textbox"]');
  const formFor = (node, ctrl = controlFor(node)) => ctrl?.form || closestComposed(node, 'form');
  const formControls = (doc, targetForm) => {
    const scope = targetForm?.getRootNode?.() || doc;
    return [...(scope.querySelectorAll?.('button, input') ?? [])].filter(item => item.form === targetForm);
  };
  const findSubmitter = controls => controls.find(item => ['submit', 'image'].includes(item.type));
  const validFormOrigin = (targetForm, submitter) => {
    const formProto = winOf(targetForm).HTMLFormElement?.prototype || (typeof HTMLFormElement !== 'undefined' ? HTMLFormElement.prototype : null);
    const getter = formProto ? Object.getOwnPropertyDescriptor(formProto, 'action')?.get : null;
    const actionUrl = submitter?.hasAttribute?.('formaction')
      ? submitter.formAction
      : (getter ? getter.call(targetForm) : targetForm.action);
    try {
      return new URL(actionUrl, docOf(targetForm).baseURI || location.href).origin === expectedOrigin;
    } catch {
      return false;
    }
  };
  const blockingTypes = ['text', 'search', 'url', 'tel', 'email', 'password', 'date', 'month', 'week', 'time', 'datetime-local', 'number'];
  const implicitInput = node => node.matches?.('input') && blockingTypes.includes(node.type);
  const checkFormTarget = (node, ctrl, targetForm, isEnter, expected) => {
    const implicit = isEnter && implicitInput(node);
    const submitter = implicit && targetForm ? findSubmitter(formControls(docOf(node), targetForm)) ?? null : null;
    if (expected && (!implicit || expected.form !== targetForm || expected.submitter !== submitter)) return fail(changed);
    if (submitter && (protectedTarget(submitter) || submitter.matches(':disabled, [aria-disabled="true"]'))) {
      return fail('Manual control required');
    }
    if (targetForm && (!validFormOrigin(targetForm, ctrl) || (submitter && !validFormOrigin(targetForm, submitter)))) {
      return fail('External form destination');
    }
    return { submission: implicit ? { form: targetForm, submitter } : null };
  };
  const preparePress = (active, frameChain, submission) => {
    const token = savePending({
      command: 'press', ref: new WeakRef(active), frameChain, key: args.key, submission,
      identity: args.key === 'Enter' ? targetIdentity(active) : null,
      href: closestComposed(active, 'a[href]')?.href
    });
    return { cdp: 'press', key: args.key, token };
  };
  const checkLinkFor = (node, mode) => {
    const link = closestComposed(node, 'a[href]');
    if (!link) return null;
    const ownerDoc = docOf(link);
    const url = linkUrl(link);
    if (!url) return fail('Link is not allowed');
    const downloading = mode === 'download';
    if (downloading && ['blob:', 'data:'].includes(url.protocol)) return null;
    if (url.protocol !== 'https:' || url.username || url.password || (link.hasAttribute('download') && !downloading) ||
        restricted(decodeURIComponent(url.pathname))) {
      return fail('Link is not allowed');
    }
    if (downloading) {
      const currentHref = (ownerDoc.location?.href || location.href).split('#')[0];
      const pointsToThisPage = url.href.split('#')[0] === currentHref;
      return pointsToThisPage ? null : { openUrl: url.href };
    }
    if (linkTarget(link)?.toLowerCase() === '_blank' || url.origin !== expectedOrigin) return { openUrl: url.href };
    return null;
  };
  const unavailable = node => !visible(node) || node.matches?.(':disabled, [aria-disabled="true"]') || protectedTarget(node);
  const safeDescendantOf = (element, hit) => {
    if (!hit) return false;
    if (hit === element) return true;
    const labelControl = element.matches?.('label') ? element.control : null;
    for (let node = hit, hop = 0; node && hop < 32; node = composedParent(node), hop++) {
      if (node === element) return true;
      if (node.matches?.(':disabled, [aria-disabled="true"]') || sensitive(node)) return false;
      if (node === labelControl) continue;
      if (node.matches?.('a, button, input, select, textarea, summary, label, iframe, audio, video, details') ||
          explicitRole(node) || (node.isContentEditable && (!element.isContentEditable || node.hasAttribute?.('contenteditable')))) {
        return false;
      }
    }
    return false;
  };
  const focusError = (active, element = active) => {
    if (!active) return fail('Target cannot receive focus');
    if ((isIframe(active) && !sameOriginDoc(active)) || protectedTarget(active) || active.matches?.(':disabled, [aria-disabled="true"]')) {
      return fail('Target is unavailable or sensitive');
    }
    if (active !== element && !safeDescendantOf(element, active)) return fail('Target cannot receive focus');
    return null;
  };
  const editableStillValid = (saved, element) =>
    !element.readOnly && !element.matches?.('[aria-readonly="true"]') &&
    element.type === saved.inputType && Boolean(element.isContentEditable) === saved.isContentEditable;
  const clampInside = (value, start, size) => size <= 3
    ? Math.round(start + size / 2)
    : Math.round(Math.min(start + size - 1, Math.max(start + 1, value)));
  const pickCoordinate = (start, size) => {
    const spread = Math.min(size * 0.28, 36);
    const offset = (Math.random() + Math.random() - 1) * spread;
    return clampInside(start + size / 2 + offset, start, size);
  };
  const pickSafePoint = (element, frameChain) => {
    const rect = viewportRect(element, frameChain);
    if (rect.width <= 0 || rect.height <= 0) return null;
    const hitAt = (x, y) => {
      const hit = deepElementFromPoint(x, y);
      return safeDescendantOf(element, hit) ? hit : null;
    };
    let x = pickCoordinate(rect.left, rect.width);
    let y = pickCoordinate(rect.top, rect.height);
    if (hitAt(x, y)) return { x, y };
    const points = [[0.5, 0.5], [0.2, 0.5], [0.8, 0.5], [0.5, 0.2], [0.5, 0.8]];
    const point = points.find(([px, py]) => hitAt(rect.left + rect.width * px, rect.top + rect.height * py));
    if (!point) return null;
    return { x: Math.round(rect.left + rect.width * point[0]), y: Math.round(rect.top + rect.height * point[1]) };
  };

  const scrollResult = (node, before) => {
    const top = node.scrollTop;
    return { text: JSON.stringify({ top, delta: top - before }) };
  };
  const pickScrollPoint = (element, rect, isDocScroller) => {
    const elementDoc = docOf(element);
    const cleanHit = hit => {
      if (!hit || docOf(hit) !== elementDoc) return false;
      for (let node = hit, hop = 0; node && hop < 64; node = composedParent(node), hop++) {
        if (node === element || (isDocScroller && (node === elementDoc.body || node === elementDoc.documentElement))) return true;
        if (isIframe(node)) return false;
        if (isScrollContainer(node)) return false;
      }
      return false;
    };
    const points = [[0.5, 0.5], [0.2, 0.5], [0.8, 0.5], [0.5, 0.2], [0.5, 0.8]];
    for (const [px, py] of points) {
      const x = Math.round(rect.left + rect.width * px);
      const y = Math.round(rect.top + rect.height * py);
      if (cleanHit(deepElementFromPoint(x, y))) return { x, y };
    }
    return null;
  };

  try {
    if (window !== window.top || typeof expectedOrigin !== 'string' || location.origin !== expectedOrigin) {
      return fail('Origin or frame mismatch');
    }
    if (!args || typeof args !== 'object' || Array.isArray(args)) return fail('Invalid arguments');
    if (command === 'disarmSubmitGuard') {
      const guard = submitGuards.get(args.token);
      if (!guard) return { ok: true, blocked: false };
      const blocked = guard.blocked;
      guard.cleanup();
      if (!blocked && guard.url !== location.href) return { ok: true, blocked, navigated: true };
      return { ok: true, blocked };
    }
    if (command === 'cleanupUpload') {
      const saved = pendingStore.get(args.token);
      pendingStore.delete(args.token);
      const node = saved?.ref.deref();
      if (node?.isConnected) node.removeAttribute?.('data-hawk-upload');
      return { ok: true };
    }
    if (command === 'finishScroll') {
      const saved = pendingStore.get(args.token);
      pendingStore.delete(args.token);
      const node = saved?.ref.deref();
      if (!node?.isConnected || !framesConnected(saved.frameChain, node)) return fail(changed);
      return scrollResult(node, saved.before);
    }
    if (command === 'verifyClick') {
      const saved = pendingStore.get(args.token);
      if (!saved) return fail(changed);
      if (saved.command !== 'type') pendingStore.delete(args.token);
      const dropAndReturn = reply => {
        pendingStore.delete(args.token);
        return reply;
      };
      const element = saved.ref.deref();
      if (!element?.isConnected || !framesConnected(saved.frameChain, element) || !matchesTarget(saved, element)) return dropAndReturn(fail(changed));
      if (unavailable(element)) return dropAndReturn(fail('Click cancelled'));
      if (saved.command === 'type' && !editableStillValid(saved, element)) return dropAndReturn(fail(changed));
      const hit = deepElementFromPoint(saved.x, saved.y);
      if (!safeDescendantOf(element, hit)) return dropAndReturn(fail('Click cancelled'));
      const hitControl = controlFor(hit);
      const hitForm = formFor(hit, hitControl);
      if (hitForm && !validFormOrigin(hitForm, hitControl)) return dropAndReturn(fail('External form destination'));
      const activeLink = checkLinkFor(hit, saved.command);
      if (activeLink) return dropAndReturn(activeLink);
      armActivationGuard(hit, saved.frameChain, args.token, null, element);
      return { ok: true, guarded: true };
    }
    if (command === 'verifyPress') {
      const saved = pendingStore.get(args.token);
      if (saved?.command !== 'press') return fail(changed);
      pendingStore.delete(args.token);
      const active = deepActiveElement();
      if (!active || active !== saved.ref.deref() || !active.isConnected || !framesConnected(saved.frameChain, active)) return fail(changed);
      const focusFailure = focusError(active);
      if (focusFailure) return focusFailure;
      if (saved.key === 'Enter') {
        if (!matchesTarget(saved.identity, active) || unavailable(active)) return fail(changed);
        if (closestComposed(active, 'a[href]')?.href !== saved.href) return fail(changed);
        const control = controlFor(active);
        const checked = checkFormTarget(active, control, formFor(active, control), true, saved.submission);
        if (checked.error) return checked;
        const link = checkLinkFor(active, 'press');
        if (link) return link;
        armActivationGuard(active, saved.frameChain, args.token, checked.submission);
      }
      return { ok: true };
    }
    if (command === 'verifyType') {
      const saved = pendingStore.get(args.token);
      if (!saved || saved.command !== 'type') return fail(changed);
      pendingStore.delete(args.token);
      const element = saved.ref.deref();
      if (!element?.isConnected || !framesConnected(saved.frameChain, element) || !matchesTarget(saved, element)) return fail(changed);
      if (unavailable(element) || !editableStillValid(saved, element)) return fail(changed);
      if (args.expected !== undefined) {
        const expected = saved.isContentEditable || element.type === 'textarea' ? args.expected.replace(/\r\n?/g, '\n') : args.expected;
        const actual = saved.isContentEditable ? editorText(element) : element.value;
        const accepted = actual !== undefined
          ? actual === expected
          : normalize(element.innerText) === normalize(expected);
        if (!accepted) return fail('Invalid field value');
        return { ok: true };
      }
      const error = focusError(deepActiveElement(), element);
      if (error) return error;
      pendingStore.set(args.token, saved);
      return { ok: true };
    }
    if (document.readyState === 'loading' || !document.body) {
      return command === 'wait' ? { pending: true } : fail('Page is loading.');
    }
    if (challenge.test(normalize(document.body?.innerText).slice(0, 1200))) {
      return fail('Manual verification required');
    }
    for (const scope of scopesOf(document.body)) {
      if ([...(scope.root.querySelectorAll?.('iframe') ?? [])].some(isCaptchaFrame)) {
        return fail('Manual verification required');
      }
      if (scope.frameChain.length && challenge.test(normalize(scope.doc.body?.innerText).slice(0, 1200))) {
        return fail('Manual verification required');
      }
      for (const field of scope.root.querySelectorAll?.('input, textarea') ?? []) masked(field);
    }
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
      if (command === 'hidden') return readResult(field.value, 'Field exceeds size limit');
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
    const resolvedFrames = reference?.frameChain ?? [];
    const targetCurrent = () => {
      if (!byReference) return true;
      if (resolved?.isConnected && framesConnected(resolvedFrames, resolved) && matchesTarget(reference, resolved)) return true;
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
        const list = resolved ? [{ element: resolved, frameChain: resolvedFrames }] : deepQuerySelectorAll(document.body, args.selector);
        for (const { element, frameChain } of list) {
          if (framesConnected(frameChain, element) && visible(element, element !== document.body && element !== document.documentElement) && !protectedTarget(element)) return { text: 'Found' };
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
      let root = document.body;
      let rootFrames = [];
      if (args.selector !== undefined) {
        if (resolved) {
          root = resolved;
          rootFrames = resolvedFrames;
        } else {
          const first = deepQuerySelectorAll(document.body, args.selector)[0];
          root = first?.element;
          rootFrames = first?.frameChain ?? [];
        }
      }
      if (!visible(root, root !== document.body) || !framesConnected(rootFrames, root)) return fail('Visible element not found');
      const roleFilter = command === 'find' ? normalize(args.role).toLowerCase() : '';
      const nameFilter = command === 'find' ? normalize(args.name).toLowerCase() : '';
      const controls = [];
      const query = 'a[href], button, input, select, textarea, summary, [role], [contenteditable]:not([contenteditable="false"])';
      const structured = command !== 'read';
      const controlsLimit = structured ? 11998 : 5280;
      let used = 0;
      for (const { element, frameChain } of deepQuerySelectorAll(root, query, rootFrames)) {
        if (!visible(element) || protectedTarget(element)) continue;
        const role = roleOf(element);
        if (!role || (roleFilter && role !== roleFilter)) continue;
        const name = accessibleName(element);
        if (!name.toLowerCase().includes(nameFilter)) continue;
        let selector = registry.selectors.get(element);
        const previous = registry.targets.get(selector);
        if (!previous || !matchesTarget(previous, element, { role, name })) {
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
        registry.targets.set(selector, { ref: new WeakRef(element), frameChain, role, name, href: element.href });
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
    if (command === 'history') {
      const back = args.direction === 'back';
      if (!(back ? navigation.canGoBack : navigation.canGoForward)) return fail('No page to go ' + (back ? 'back' : 'forward') + ' to on this site');
      const { committed, finished } = back ? navigation.back() : navigation.forward();
      Promise.allSettled([committed, finished]);
      return { text: 'Navigation started. Check the page.' };
    }
    if (command === 'press' && !supportedKeys.includes(args.key)) return fail('Invalid key');
    if (command === 'press' && args.key === 'Enter' && !args.selector) return fail('Provide a selector for Enter');
    if (command === 'press' && !args.selector) {
      const frames = [];
      const active = deepActiveElement(frames) || document.body;
      return focusError(active) || preparePress(active, frames);
    }
    if (command !== 'scroll' && !args.selector) return fail('Invalid selector');
    const innerScroller = () => {
      let best = null;
      let bestArea = 0;
      for (const scope of scopesOf(document.body)) {
        const isDocRoot = scope.root === scope.doc.body || scope.root === scope.doc.documentElement;
        const roots = !isDocRoot ? [] : scope.frameChain.length
          ? [scope.doc.scrollingElement, scope.root].filter(Boolean)
          : [scope.root];
        const nodes = [...new Set([...roots, ...(scope.root.querySelectorAll?.('*') ?? [])])];
        for (const node of nodes) {
          const isFrameScroller = scope.frameChain.length > 0 && node === scope.doc.scrollingElement;
          const scrollable = isFrameScroller
            ? node.scrollHeight > node.clientHeight + 1 && !['hidden', 'clip'].includes(styleOf(node).overflowY) && !['hidden', 'clip'].includes(styleOf(scope.doc.body || node).overflowY)
            : !node.matches?.('textarea, select') && isScrollContainer(node);
          if (!scrollable || !visible(node) || protectedTarget(node)) continue;
          const rect = isFrameScroller
            ? viewportRect(scope.frameChain.at(-1), scope.frameChain.slice(0, -1))
            : viewportRect(node, scope.frameChain);
          if (rect.width < 120 || rect.height < 80) continue;
          const area = rect.width * rect.height;
          if (area > bestArea) {
            best = { element: node, frameChain: scope.frameChain };
            bestArea = area;
          }
        }
      }
      return best;
    };
    const pageScroller = document.scrollingElement || document.documentElement;
    const defaultScroller = () => {
      if (pageScroller && pageScroller.scrollHeight > pageScroller.clientHeight + 1 &&
          !['hidden', 'clip'].includes(styleOf(pageScroller).overflowY) &&
          !['hidden', 'clip'].includes(styleOf(document.body || pageScroller).overflowY)) {
        return { element: pageScroller, frameChain: [] };
      }
      return innerScroller() || { element: pageScroller, frameChain: [] };
    };
    const matches = resolved
      ? [{ element: resolved, frameChain: resolvedFrames }]
      : args.selector
        ? deepQuerySelectorAll(document.body, args.selector)
        : [defaultScroller()];
    if (command === 'upload') {
      const fileField = 'input[type="file"]';
      const fileFields = [];
      const seenFiles = new Set();
      const addFileField = (field, frames) => {
        if (!field?.matches?.(fileField) || seenFiles.has(field)) return;
        seenFiles.add(field);
        fileFields.push({ field, frameChain: frames });
      };
      for (const { element: node, frameChain: nodeFrames } of matches) {
        if (node.matches?.(fileField)) {
          addFileField(node, nodeFrames);
        } else {
          addFileField(closestComposed(node, 'label')?.control, nodeFrames);
          for (const item of deepQuerySelectorAll(node, fileField, nodeFrames)) {
            addFileField(item.element, item.frameChain);
          }
        }
      }
      if (fileFields.length > 1) {
        const choices = fileFields.slice(0, 10).map(({ field }) => ({
          label: normalize(field.getAttribute('aria-label') || [...(field.labels || [])].map(label => label.textContent).join(' ')).slice(0, 120),
          id: (field.id || '').slice(0, 120), name: (field.name || '').slice(0, 120), accept: (field.accept || '').slice(0, 120)
        }));
        return fail('Several file fields match. Select one: ' + JSON.stringify(choices));
      }
      if (fileFields.length === 1) {
        const { field, frameChain: fieldFrames } = fileFields[0];
        if (!field.isConnected || field.matches?.(':disabled, [aria-disabled="true"]') ||
            closestComposed(field, '[inert]') || !framesConnected(fieldFrames, field)) {
          return fail('Target is unavailable or sensitive');
        }
        const token = savePending({ ref: new WeakRef(field), frameChain: fieldFrames });
        field.setAttribute?.('data-hawk-upload', token);
        return { cdp: 'uploadInput', token, multiple: Boolean(field.multiple) };
      }
    }
    if (matches.length !== 1 || !matches[0]?.element) return fail('Select one unique target');
    const { element, frameChain } = matches[0];
    const isRootScroller = command === 'scroll' && (element === document.body || element === document.documentElement || element === pageScroller);
    if ((!isRootScroller && unavailable(element)) || (isRootScroller && protectedTarget(element)) || !framesConnected(frameChain, element)) {
      return fail('Target is unavailable or sensitive');
    }
    if (closestComposed(element, 'label')?.querySelector?.(privateField)) {
      return fail('Sensitive or file controls require manual interaction');
    }
    if (command === 'scroll') {
      const elementDoc = docOf(element);
      const scroller = element === elementDoc.body && !isScrollContainer(element)
        ? elementDoc.scrollingElement || element
        : element;
      if (scroller !== element && protectedTarget(scroller)) return fail('Target is unavailable or sensitive');
      const pixels = args.pixels === undefined ? scroller.clientHeight : args.pixels;
      if (!['up', 'down'].includes(args.direction) || !Number.isSafeInteger(pixels) || pixels <= 0) {
        return fail('Invalid scroll arguments');
      }
      const deltaY = args.direction === 'up' ? -pixels : pixels;
      const isFrameScroller = frameChain.length > 0 &&
        (element === elementDoc.body || element === elementDoc.documentElement || element === elementDoc.scrollingElement);
      if (args.selector && !isRootScroller) {
        if (isFrameScroller) scrollTargetIntoView(frameChain.at(-1), frameChain.slice(0, -1));
        else scrollTargetIntoView(element, frameChain);
      }
      const before = scroller.scrollTop;
      scroller.scrollBy?.({ top: deltaY, behavior: 'instant' });
      const nativeRange = scroller.scrollHeight > scroller.clientHeight &&
        (scroller === elementDoc.scrollingElement || isScrollContainer(scroller));
      if (scroller.scrollTop !== before || nativeRange) {
        return scrollResult(scroller, before);
      }
      const rect = isRootScroller
        ? { left: 0, top: 0, width: window.innerWidth, height: window.innerHeight }
        : isFrameScroller
          ? viewportRect(frameChain.at(-1), frameChain.slice(0, -1))
          : viewportRect(element, frameChain);
      const point = rect.width > 0 && rect.height > 0 ? pickScrollPoint(element, rect, isRootScroller || isFrameScroller) : null;
      if (!point) return scrollResult(scroller, before);
      const token = savePending({ ref: new WeakRef(scroller), frameChain, before });
      return { cdp: 'scroll', x: point.x, y: point.y, deltaY, token };
    }
    const control = controlFor(element);
    const form = formFor(element, control);
    const target = control || closestComposed(element, '[role="checkbox"], [role="button"], label') || element;
    const dialog = closestComposed(element, 'dialog, [role="dialog"], [role="alertdialog"]');
    if (challenge.test(accessibleName(target)) || [closestComposed(element, 'label'), form, dialog].some(node =>
      challenge.test(normalize(node?.innerText)))) {
      return fail('Manual verification required');
    }
    const initial = checkFormTarget(element, control, form, command === 'press' && args.key === 'Enter');
    if (initial.error) return initial;
    if (command === 'select') {
      if (!element.matches?.('select') || typeof args.value !== 'string' || args.value.length > 12000) return fail('Invalid selection');
      const options = Array.from(element.options).filter(option => !option.matches(':disabled') && visibleOption(option));
      const matching = options.filter(option => option.value === args.value || option.label.trim() === args.value);
      if (matching.length !== 1) return fail('Select one available option');
      element.selectedIndex = matching[0].index;
      element.dispatchEvent(new Event('input', { bubbles: true }));
      element.dispatchEvent(new Event('change', { bubbles: true }));
      return { text: 'Selected' };
    }
    if (command === 'press') {
      if (args.key === 'Enter') {
        const initialLink = checkLinkFor(element, command);
        if (initialLink) return initialLink;
      }
      scrollTargetIntoView(element, frameChain);
      element.focus?.({ preventScroll: true });
      if (!targetCurrent() || unavailable(element)) return fail(changed);
      const active = deepActiveElement();
      const error = focusError(active, element);
      if (error) return error;
      const activeControl = controlFor(active);
      const checked = checkFormTarget(active, activeControl, formFor(active, activeControl), args.key === 'Enter', initial.submission);
      if (checked.error) return checked;
      if (args.key === 'Enter') {
        const activeLink = checkLinkFor(active, command);
        if (activeLink) return activeLink;
      }
      return preparePress(active, frameChain, checked.submission);
    }
    if (clicking) {
      scrollTargetIntoView(element, frameChain);
      if (!targetCurrent()) return fail(changed);
      if (unavailable(element)) return fail('Click cancelled');
      const point = pickSafePoint(element, frameChain);
      if (!point) return fail('Click cancelled');
      const initialLink = checkLinkFor(element, command);
      if (initialLink) return initialLink;
      const token = savePending({
        ref: new WeakRef(element), frameChain, ...targetIdentity(element), x: point.x, y: point.y, command
      });
      return { cdp: 'click', x: point.x, y: point.y, token };
    }
    if (typeof args.text !== 'string' || args.text.length > 12000) return fail('Invalid text');
    if (element.readOnly || element.matches?.('[aria-readonly="true"]')) return fail('Target is read-only');
    const initialType = element.type;
    const writable = () => targetCurrent() && !unavailable(element) && element.type === initialType &&
      !element.readOnly && !element.matches?.('[aria-readonly="true"]');
    const directValueTypes = ['number', 'date', 'time', 'datetime-local'];
    const textInputTypes = ['textarea', 'text', 'search', 'url', 'email', 'tel'];
    if (element.matches?.('input') && directValueTypes.includes(element.type)) {
      element.focus();
      if (!writable()) return fail(changed);
      const input = { bubbles: true, composed: true, inputType: 'insertText', data: args.text };
      if (!element.dispatchEvent(new InputEvent('beforeinput', { ...input, cancelable: true }))) return fail('Input cancelled');
      if (!writable()) return fail(changed);
      const inputProto = winOf(element).HTMLInputElement?.prototype || HTMLInputElement.prototype;
      const setValue = Object.getOwnPropertyDescriptor(inputProto, 'value').set;
      const previous = element.value;
      setValue.call(element, args.text);
      if (element.validity?.badInput || (args.text && !element.value)) {
        setValue.call(element, previous);
        return fail('Invalid field value');
      }
      element.dispatchEvent(new InputEvent('input', input));
      element.dispatchEvent(new Event('change', { bubbles: true }));
      return { text: 'Text replaced' };
    }
    if ((element.matches?.('textarea, input') && textInputTypes.includes(element.type)) || element.isContentEditable) {
      if (element.isContentEditable && !args.text && !element.textContent && !element.querySelector?.('img, video, audio, [contenteditable="false"]')) {
        return { text: 'Already empty' };
      }
      scrollTargetIntoView(element, frameChain);
      if (!writable()) return fail(changed);
      const point = pickSafePoint(element, frameChain);
      if (!point) return fail('Target is unavailable or sensitive');
      const hasValue = element.isContentEditable
        ? Boolean(element.textContent || element.querySelector?.('img, video, audio, [contenteditable="false"]'))
        : Boolean(element.value);
      const token = savePending({
        ref: new WeakRef(element), frameChain, role: roleOf(element), name: accessibleName(element),
        href: element.href, x: point.x, y: point.y, command: 'type',
        inputType: element.type, isContentEditable: Boolean(element.isContentEditable)
      });
      return { cdp: 'type', x: point.x, y: point.y, text: args.text, clear: hasValue, token };
    }
    return fail('Target is not a text field');
  } catch (error) {
    return fail(error instanceof SelectorError ? 'Invalid selector' : 'Unable to perform command');
  }
}
