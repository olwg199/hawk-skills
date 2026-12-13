#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- Node 22, TypeScript, ES modules.
- `syncDrafts` must not resolve until every draft is stored; the caller deletes the local copies right after.
EOF

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p src

cat > src/api.ts <<'EOF'
export interface Draft {
  id: string;
  body: string;
}

export interface DraftApi {
  save(draft: Draft): Promise<void>;
}
EOF

cat > src/sync.ts <<'EOF'
import type { Draft, DraftApi } from './api.js';

export async function syncDrafts(api: DraftApi, drafts: Draft[]): Promise<number> {
  for (const draft of drafts) {
    await api.save(draft);
  }
  return drafts.length;
}
EOF

cat > src/outbox.ts <<'EOF'
import type { Draft, DraftApi } from './api.js';
import { syncDrafts } from './sync.js';

export async function flushOutbox(api: DraftApi, local: Map<string, Draft>): Promise<void> {
  await syncDrafts(api, [...local.values()]);
  local.clear();
}
EOF

git add -A
git commit -qm "Add draft sync"

cat > src/sync.ts <<'EOF'
import type { Draft, DraftApi } from './api.js';

export async function syncDrafts(api: DraftApi, drafts: Draft[]): Promise<number> {
  const pending = drafts.filter((draft) => draft.body.trim().length > 0);
  pending.forEach(async (draft) => {
    await api.save(draft);
  });
  return pending.length;
}
EOF
