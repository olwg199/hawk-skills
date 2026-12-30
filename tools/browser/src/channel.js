import { lstatSync, mkdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { maxMessageBytes } from '../extension/protocol.js';

export function socketPath(create = false) {
  const dir = join(homedir(), '.beatbrowser-local');
  if (create) mkdirSync(dir, { recursive: true, mode: 0o700 });
  const stat = lstatSync(dir);
  if (!stat.isDirectory() || stat.uid !== process.getuid() || (stat.mode & 0o077)) throw Error('Unsafe socket directory');
  const path = join(dir, 'control.sock');
  if (Buffer.byteLength(path) >= 104) throw Error('Socket path too long');
  return path;
}

export function send(stream, message) {
  const body = Buffer.from(JSON.stringify(message));
  if (body.length > maxMessageBytes || stream.writableLength > 524288) throw Error('Message limit reached');
  const header = Buffer.alloc(4);
  header.writeUInt32LE(body.length);
  stream.write(Buffer.concat([header, body]));
}

export function receive(stream, onMessage) {
  let buffer = Buffer.alloc(0);
  stream.on('data', chunk => {
    buffer = Buffer.concat([buffer, chunk]);
    try {
      while (buffer.length >= 4) {
        const length = buffer.readUInt32LE(0);
        if (!length || length > maxMessageBytes) throw Error('Invalid frame');
        if (buffer.length < 4 + length) return;
        const data = JSON.parse(buffer.toString('utf8', 4, 4 + length));
        buffer = buffer.subarray(4 + length);
        if (!data || typeof data !== 'object' || Array.isArray(data)) throw Error('Invalid message');
        onMessage(data);
      }
    } catch {
      stream.destroy(new Error('Invalid local channel'));
    }
  });
}
