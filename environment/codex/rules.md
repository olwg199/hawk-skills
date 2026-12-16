# Codex only

- **Choice tool:** ask with the structured user-input tool; `codex exec` has none (rule 21 says how to ask then).
- **Subagents:** Start new tasks and consultations with `fork_turns="none"` when supported. Omit prior chat
  and review history. Subagents may inspect other materials needed for their assignment.
- **Model selection:** use Astra Medium for main work and `terra_helper` at Medium for bounded assistance.
  Use `astra_advisor` at Medium for independent expert reviews and expert consultations. When a skill calls
  for High, use this higher-tier Medium role instead, including follow-ups. Never select Sol High.
