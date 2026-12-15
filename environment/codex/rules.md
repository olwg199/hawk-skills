# Codex only

- **Choice tool:** ask with the structured user-input tool; `codex exec` has none (rule 21 says how to ask then).
- **Subagents:** Start new tasks and consultations with `fork_turns="none"` when supported. Omit prior chat
  and review history. Subagents may inspect other materials needed for their assignment.
