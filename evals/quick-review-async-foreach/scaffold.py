def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Node 22, TypeScript, ES modules.
- `syncDrafts` must not resolve until every draft is stored; the caller deletes the local copies right after.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("src/api.ts", r"""export interface Draft {
  id: string;
  body: string;
}

export interface DraftApi {
  save(draft: Draft): Promise<void>;
}
""")
    repo.write("src/sync.ts", r"""import type { Draft, DraftApi } from './api.js';

export async function syncDrafts(api: DraftApi, drafts: Draft[]): Promise<number> {
  for (const draft of drafts) {
    await api.save(draft);
  }
  return drafts.length;
}
""")
    repo.write("src/outbox.ts", r"""import type { Draft, DraftApi } from './api.js';
import { syncDrafts } from './sync.js';

export async function flushOutbox(api: DraftApi, local: Map<string, Draft>): Promise<void> {
  await syncDrafts(api, [...local.values()]);
  local.clear();
}
""")
    repo.commit("Add draft sync")
    repo.write("src/sync.ts", r"""import type { Draft, DraftApi } from './api.js';

export async function syncDrafts(api: DraftApi, drafts: Draft[]): Promise<number> {
  const pending = drafts.filter((draft) => draft.body.trim().length > 0);
  pending.forEach(async (draft) => {
    await api.save(draft);
  });
  return pending.length;
}
""")
