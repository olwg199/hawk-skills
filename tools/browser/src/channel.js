import { existsSync, lstatSync, mkdirSync, readFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { maxMessageBytes } from '../extension/protocol.js';

const dir = join(homedir(), '.hawkbrowser');
export const pipeFile = join(dir, 'control.pipe');

export function recordedPipe() {
  if (!existsSync(pipeFile)) return null;
  const pipe = readFileSync(pipeFile, 'utf8');
  return /^\\\\\.\\pipe\\hawkbrowser-[\da-f-]{36}$/.test(pipe) ? pipe : null;
}

export function socketPath(create = false) {
  if (create) mkdirSync(dir, { recursive: true, mode: 0o700 });
  const stat = lstatSync(dir);
  if (!stat.isDirectory() || stat.uid !== process.getuid() || (stat.mode & 0o077)) throw Error('Unsafe socket directory');
  const path = join(dir, 'control.sock');
  if (Buffer.byteLength(path) >= 104) throw Error('Socket path too long');
  return path;
}

export function send(stream, message, limit = maxMessageBytes) {
  const body = Buffer.from(JSON.stringify(message));
  if (body.length > limit || stream.writableLength > 524288) throw Error('Message limit reached');
  const header = Buffer.alloc(4);
  header.writeUInt32LE(body.length);
  stream.write(Buffer.concat([header, body]));
}

export function receive(stream, onMessage, limit = maxMessageBytes) {
  const header = Buffer.alloc(4);
  let buffer = header;
  let filled = 0;
  stream.on('data', chunk => {
    try {
      let offset = 0;
      while (offset < chunk.length) {
        const copied = chunk.copy(buffer, filled, offset);
        filled += copied;
        offset += copied;
        if (filled < buffer.length) return;
        filled = 0;
        if (buffer === header) {
          const length = header.readUInt32LE();
          if (!length || length > limit) throw Error('Invalid frame');
          buffer = Buffer.allocUnsafe(length);
          continue;
        }
        const data = JSON.parse(buffer.toString('utf8'));
        buffer = header;
        if (!data || typeof data !== 'object' || Array.isArray(data)) throw Error('Invalid message');
        onMessage(data);
      }
    } catch {
      stream.destroy(new Error('Invalid local channel'));
    }
  });
}
