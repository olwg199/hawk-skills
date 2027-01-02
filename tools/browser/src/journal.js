import { lstatSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { siteOrigin } from '../extension/permissions.js';
import { pipeFile } from './channel.js';

const tools = new Set([
  'tabs', 'open', 'close_tab', 'request_access', 'read', 'snapshot', 'find', 'wait', 'screenshot',
  'click', 'type', 'press', 'select', 'scroll', 'history', 'upload', 'download', 'hidden', 'json'
]);
const stages = new Set([
  'check tab', 'wait for page', 'attach', 'verify tab', 'capture', 'detach', 'verify capture', 'complete',
  'Page.enable', 'Page.startScreencast', 'Page.getLayoutMetrics', 'Page.captureScreenshot'
]);
const interruptions = new Set(['timeout', 'tab changed', 'debugger disconnected', 'detach failed', 'cancelled',
  'URL changed', 'access ended', 'page loading', 'page did not settle']);
const cleanupReasons = new Set(['Access ended', 'Tab changed', 'Pinned tab', 'Navigation pending', 'Chrome API error']);
const denied = new Set([
  'Site or URL not allowed.', 'Site blocked by owner.', 'Site access not approved.', 'Read not approved.',
  'Chrome has not granted access to this site.', 'Not a session tab.', 'Tab access ended.',
  'Manual verification required', 'Manual control required', 'External form destination', 'Link is not allowed',
  'Origin or frame mismatch', 'Sensitive or file controls require manual interaction', 'Target is unavailable or sensitive'
]);
const cancelled = new Set(['Cancelled', 'Wait cancelled', 'Click cancelled', 'Input cancelled', 'Screenshot cancelled. Check the tab.', 'Upload cancelled.']);
const errors = new Set([
  'Provide an exact domain without a path or port.', 'Invalid arguments', 'Invalid JSON index or path',
  'Invalid wait arguments', 'Provide a role or name', 'Unknown command', 'Invalid key', 'Provide a selector for Enter',
  'Invalid scroll arguments', 'Invalid selection', 'Invalid text',
  'Unsupported command', 'Session ended', 'Wait timed out', 'Approval already pending for this site.',
  'Wait for the page to settle before the next action.', 'Site unavailable.', 'Tab released.', 'Page is loading.',
  'Initial tab is still loading.', 'Page did not respond.', 'Read unavailable.', 'Screenshot unavailable.',
  'Screenshot timed out.', 'Upload timed out. Check the page.', 'No file picker opened. Check the page.',
  'This file picker is not supported.', 'This field accepts one file.', 'The target is a link, not a file picker.',
  'The download was removed.', 'Response exceeds the local message limit.', 'Operation interrupted. Check the page before retrying.',
  'Select one unique field or JSON block', 'Hidden field unavailable', 'Target changed. Read the page again.',
  'Field exceeds size limit', 'JSON exceeds size limit', 'Invalid JSON', 'JSON path not found', 'Select a smaller JSON path',
  'JSON contains a number outside the safe range. Select a smaller JSON path.', 'Invalid selector', 'Visible element not found',
  'Select one unique target', 'Select one available option', 'Target is read-only', 'Invalid field value',
  'Target is not a text field', 'Target cannot receive focus', 'File input not found.', 'Unable to perform command',
  'No page to go back to on this site', 'No page to go forward to on this site'
]);

function outcome(error) {
  if (error === undefined) return { result: 'success' };
  if (denied.has(error)) return { result: 'denied', reason: error };
  if (cancelled.has(error)) return { result: 'cancelled', reason: error };
  if (errors.has(error)) return { result: 'error', reason: error };
  if (typeof error === 'string') {
    const stopped = /^Screenshot stopped: (.+)\.$/.exec(error);
    if (stopped && interruptions.has(stopped[1])) return { result: 'cancelled', reason: stopped[1] };
    const capture = /^Screenshot failed \(([^)]+)\): (debugger already attached|debugger disconnected|access denied|tab or window closed|tab unavailable|Chrome API error)\.$/.exec(error);
    if (capture && stages.has(capture[1])) {
      return { result: capture[2] === 'access denied' ? 'denied' : 'error', stage: capture[1], reason: capture[2] };
    }
    const cdpFailure = /^(?:Upload|Action|Download) failed: (debugger already attached|debugger disconnected|access denied|tab or window closed|tab unavailable|Chrome API error)\.$/.exec(error);
    if (cdpFailure) {
      return { result: cdpFailure[1] === 'access denied' ? 'denied' : 'error', reason: cdpFailure[1] };
    }
    if (error.startsWith('Ask the owner to turn on "Allow access to file URLs"')) return { result: 'denied', reason: 'File access disabled' };
    if (error.startsWith('Download failed: ')) return { result: 'error', reason: 'Download interrupted' };
    if (error.startsWith('No download started.')) return { result: 'error', reason: 'No download started' };
    if (error.startsWith('Several file fields match.')) return { result: 'error', reason: 'Several file fields match' };
  }
  return { result: 'error', reason: 'Unrecognized error' };
}

function target(tabId, domain) {
  const fields = {};
  if (Number.isSafeInteger(tabId) && tabId >= 0) fields.tabId = tabId;
  const origin = typeof domain === 'string' && siteOrigin(domain);
  if (origin) fields.domain = new URL(origin).hostname;
  return fields;
}

function diagnostics(audit) {
  const fields = target(audit?.tabId, audit?.domain);
  if (audit?.opened) {
    const opened = target(audit.opened.tabId, audit.opened.domain);
    if (opened.tabId !== undefined) fields.opened = opened;
  }
  if (stages.has(audit?.stage)) fields.stage = audit.stage;
  if (interruptions.has(audit?.interruption)) fields.interruption = audit.interruption;
  for (const key of ['active', 'focused', 'detached', 'fullPage', 'retried']) {
    if (typeof audit?.[key] === 'boolean') fields[key] = audit[key];
  }
  return fields;
}

export function startRequest(id, name, args) {
  const tool = tools.has(name) ? name : 'unknown';
  let domain;
  if (tool === 'open' && typeof args?.url === 'string') domain = URL.parse(args.url)?.hostname;
  if (tool === 'request_access') domain = args?.domain;
  const fields = { tool, ...target(args?.tabId, domain) };
  if (tool === 'screenshot') fields.fullPage = args?.fullPage === true;
  return { id, fields, start: performance.now() };
}

const limit = 1000;

export function createJournal(file = join(dirname(pipeFile), 'events.jsonl')) {
  const temporary = file + '.tmp';
  let records;
  function save(event, captureId) {
    try {
      if (!records) {
        const stat = lstatSync(file, { throwIfNoEntry: false });
        if (stat && (!stat.isFile() || stat.size > 2048000)) throw Error('Invalid journal');
        const lines = stat ? readFileSync(file, 'utf8').split('\n').filter(Boolean) : [];
        records = lines.slice(-limit).map(line => ({ line }));
      }
      if (event) {
        records.push({ line: JSON.stringify({ time: new Date().toISOString(), ...event }), captureId });
        if (records.length > limit) records.shift();
      }
      const previous = lstatSync(temporary, { throwIfNoEntry: false });
      if (previous && (!previous.isFile() || previous.nlink !== 1)) throw Error('Invalid temporary file');
      writeFileSync(temporary, records.map(row => row.line).join('\n') + '\n', { mode: 0o600 });
      renameSync(temporary, file);
    } catch {
      console.error('HawkBrowser: could not save local events.');
    }
  }

  function finish(session, agent, request, result, audit) {
    const durationMs = Math.round(performance.now() - request.start);
    const capture = request.fields.tool === 'screenshot' && ['cancelled', 'disconnected'].includes(result.result);
    save({ session, agent, ...request.fields, durationMs, ...result, ...diagnostics(audit) }, capture ? request.id : undefined);
  }

  function reply(session, agent, request, response) {
    finish(session, agent, request, outcome(response.error), response.audit);
  }

  function capture({ session, id, audit }) {
    if (typeof id !== 'string') return;
    const row = records?.findLast(item => item.captureId === id && JSON.parse(item.line).session === session);
    if (!row) return;
    row.line = JSON.stringify({ ...JSON.parse(row.line), ...diagnostics(audit) });
    delete row.captureId;
    save();
  }

  function cleanup({ session, tabId, domain, result, reason, occurredAt }) {
    if (typeof session !== 'string' || !/^[a-f0-9-]{36}$/.test(session) || !['closed', 'skipped', 'failed'].includes(result)) return;
    const time = Number.isSafeInteger(occurredAt) && occurredAt > 0 && occurredAt <= Date.now()
      ? new Date(occurredAt).toISOString() : new Date().toISOString();
    save({ time, session, tool: 'cleanup', ...target(tabId, domain), result, reason: cleanupReasons.has(reason) ? reason : undefined });
  }

  function disconnect(session, agent, request, stopping) {
    const result = { result: 'disconnected', reason: stopping ? 'Host stopped' : 'Client disconnected' };
    if (request) finish(session, agent, request, result);
    else save({ session, agent, tool: 'session', ...result });
  }

  function cancel(session, agent, request, reason) {
    finish(session, agent, request, { result: 'cancelled', reason: reason === 'timeout' ? 'Client timed out' : 'Client cancelled' });
  }

  return { reply, capture, cleanup, disconnect, cancel };
}
