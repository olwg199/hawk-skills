import { maxMessageBytes, maxReplyBytes } from '../extension/protocol.js';
import { randomUUID } from 'node:crypto';
import { createConnection } from 'node:net';
import { receive, recordedPipe, send, socketPath } from './channel.js';

let socket;
let pending;

function finish(response) {
  const action = pending;
  pending = undefined;
  clearTimeout(action.timer);
  action.signal?.removeEventListener('abort', action.cancel);
  action.resolve(response);
}

export function close() {
  socket?.destroy();
  socket = undefined;
  if (pending) finish({ error: 'Session ended. Check the tab before retrying.' });
}

export function request(name, args, signal, label) {
  if (signal?.aborted) return { error: 'Action cancelled.' };
  if (pending) return { error: 'Wait for the current action to finish.' };
  const id = randomUUID();
  const message = { id, name, args, label };
  if (Buffer.byteLength(JSON.stringify({ session: id, ...message })) > maxMessageBytes) {
    return { error: 'Message limit reached' };
  }
  if (!socket) {
    if (name !== 'tabs') return { error: 'Call tabs first to request a new session. Do not repeat a previous action automatically.' };
    try {
      const path = process.platform === 'win32' ? recordedPipe() : socketPath();
      if (!path) return { error: 'Start the local extension first.' };
      socket = createConnection(path);
    } catch {
      return { error: 'Start the local extension first.' };
    }
    const current = socket;
    current.on('error', error => {
      if (socket === current && pending && ['ENOENT', 'ECONNREFUSED'].includes(error.code)) {
        socket = undefined;
        finish({ error: 'Start the local extension first.' });
      }
      current.destroy();
    });
    current.on('close', () => { if (socket === current) close(); });
    receive(current, reply => {
      if (socket === current && pending && pending.id === reply.id) finish(reply.response);
    }, maxReplyBytes);
  }
  return new Promise(resolve => {
    const dispatch = () => {
      try {
        send(socket, message);
      } catch {
        close();
      }
    };
    const cancelRequest = (error, reason) => {
      try {
        if (socket.connecting) socket.off('connect', dispatch);
        else send(socket, { event: 'cancel', id, ...(reason && { reason }) });
        finish({ error });
      } catch {
        close();
      }
    };
    const cancel = () => cancelRequest('Action cancelled.');
    const timeout = () => cancelRequest('Action timed out. Check the tab before retrying.', 'timeout');
    const isSlow = ['hidden', 'json', 'request_access', 'upload', 'download'].includes(name);
    const timer = setTimeout(timeout, isSlow ? 45000 : 30000);
    pending = { id, resolve, signal, cancel, timer };
    signal?.addEventListener('abort', cancel, { once: true });
    if (socket.connecting) socket.once('connect', dispatch);
    else dispatch();
  });
}
