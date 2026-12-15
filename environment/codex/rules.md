# Codex only

- **Choice tool:** ask with the structured user-input tool; `codex exec` has none (rule 21 says how to ask then).
- **Subagents:** Keep the user's selected main model. Follow the user's instructions and the active skill's
  delegation, model and reasoning requirements. Choose a suitable role by its description. If no role fits,
  use a standard subagent where available. Respect host limits and the skill's fallback rules.
  Delegate worthwhile independent work without asking separately. Otherwise handle simple tasks yourself.
  Start each new task or consultation with a fresh subagent and no prior chat or review history. Pass only
  the task, constraints and relevant references. The subagent may inspect other necessary materials.
  Reuse a run only for follow-ups on the same task. Avoid duplicate checks. Verify results yourself.
