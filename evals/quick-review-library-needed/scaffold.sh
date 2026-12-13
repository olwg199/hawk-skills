#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- Node 22, plain JavaScript, ES modules.
- `vendor/` holds third-party code copied in as is; never edit it.
- `UPLOAD_RETRIES` is how many extra attempts an upload gets after the first one; unset means no extra attempts.
EOF

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p vendor/tiny-retry src

cat > vendor/tiny-retry/package.json <<'EOF'
{ "name": "tiny-retry", "version": "1.2.0", "type": "module", "main": "index.js" }
EOF

cat > vendor/tiny-retry/index.js <<'EOF'
export async function retry(task, attempts, { delayMs = 0 } = {}) {
  let lastError;
  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    try {
      return await task(attempt);
    } catch (error) {
      lastError = error;
      if (delayMs > 0) {
        await new Promise((resolve) => setTimeout(resolve, delayMs));
      }
    }
  }
  if (lastError) {
    throw lastError;
  }
  return undefined;
}

export function isTransient(error) {
  return error?.code === 'ECONNRESET' || error?.status === 503;
}
EOF

cat > src/client.js <<'EOF'
export async function sendFile(endpoint, path) {
  const response = await fetch(endpoint, { method: 'PUT', body: path });
  if (!response.ok) {
    const error = new Error(`upload failed: ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.headers.get('location');
}
EOF

cat > src/upload.js <<'EOF'
import { sendFile } from './client.js';

export async function uploadReport(endpoint, path) {
  return sendFile(endpoint, path);
}
EOF

git add -A
git commit -qm "Add report upload"

cat > src/upload.js <<'EOF'
import { retry } from '../vendor/tiny-retry/index.js';
import { sendFile } from './client.js';

const uploadRetries = Number(process.env.UPLOAD_RETRIES ?? 0);

export async function uploadReport(endpoint, path) {
  const location = await retry(() => sendFile(endpoint, path), uploadRetries, { delayMs: 500 });
  return location;
}
EOF
