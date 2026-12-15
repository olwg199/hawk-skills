def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Node 22, plain JavaScript, ES modules.
- `vendor/` holds third-party code copied in as is; never edit it.
- `UPLOAD_RETRIES` is how many extra attempts an upload gets after the first one; unset means no extra attempts.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("vendor/tiny-retry/package.json", r"""{ "name": "tiny-retry", "version": "1.2.0", "type": "module", "main": "index.js" }
""")
    repo.write("vendor/tiny-retry/index.js", r"""export async function retry(task, attempts, { delayMs = 0 } = {}) {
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
""")
    repo.write("src/client.js", r"""export async function sendFile(endpoint, path) {
  const response = await fetch(endpoint, { method: 'PUT', body: path });
  if (!response.ok) {
    const error = new Error(`upload failed: ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.headers.get('location');
}
""")
    repo.write("src/upload.js", r"""import { sendFile } from './client.js';

export async function uploadReport(endpoint, path) {
  return sendFile(endpoint, path);
}
""")
    repo.commit("Add report upload")
    repo.write("src/upload.js", r"""import { retry } from '../vendor/tiny-retry/index.js';
import { sendFile } from './client.js';

const uploadRetries = Number(process.env.UPLOAD_RETRIES ?? 0);

export async function uploadReport(endpoint, path) {
  const location = await retry(() => sendFile(endpoint, path), uploadRetries, { delayMs: 500 });
  return location;
}
""")
