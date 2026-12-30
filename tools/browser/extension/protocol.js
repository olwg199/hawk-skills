export const maxMessageBytes = 131072;
export const maxReplyBytes = 8 * 1024 * 1024;

export const maxKeyLength = 256;
export const maxPathDepth = 64;

export function validJsonPath(path) {
  return Array.isArray(path) && path.length <= maxPathDepth &&
    path.every(key => typeof key === 'string' && key.length <= maxKeyLength) &&
    new TextEncoder().encode(JSON.stringify(path)).length <= 2048;
}

export function agentLabel(label, limit) {
  const name = typeof label === 'string' ? label.replace(/[\p{Cc}\p{Cf}]/gu, '').trim().slice(0, limit) : '';
  return name || 'MCP';
}
