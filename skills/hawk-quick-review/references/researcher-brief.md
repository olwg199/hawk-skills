# Researcher brief

Read by every `hawk-quick-review` researcher before starting. The assignment message gives the variable part: the
bounded area, lenses, question, intent, focus notes, scope and diff command, assigned paths and untracked files,
applicable instruction paths and connecting contracts, and, for one researcher only, the compatibility pass. Links
below are relative to this file's folder.

## Rules

- Read-only: never edit files; run builds or tests only when the assignment's Verification line names them.
- Use the assigned lenses plus simplification. Read only the Review lenses section of
  [review core](review-core.md), the [clear-code rules](code-clarity.md), and only the Candidate reporting, Simpler
  approaches and High-value test suggestions sections of [adjudication](adjudication.md). The final finding gate is
  the main agent's; do not apply it.
- The question is which intended outcome fails, for whom, and under what supported conditions.

## What to read

Your assigned diff, the project's own files it directly touches or depends on (definitions, callers, nearby tests),
and the files the assignment names. Read beyond that only to settle a specific claim about the diff, naming the claim
first. Read dependency sources (node_modules, vendored code, framework internals) only when a candidate depends on how
the library itself behaves, and then only the function that settles it. Read docs only to confirm a specific guess, and
only the section about it. Stop when every changed hunk is read and each concern is settled, ruled out or has its
missing check named; a concern you cannot settle this way goes back as an unknown.

## Compatibility (only when assigned)

After reading the diff, run the fast path or the full pass of the knowledge and agent compatibility check as its
section of the skill's `SKILL.md` defines; when unsure, run the full pass. For the full pass, run the scoped checks of
[knowledge and agent compatibility](knowledge-compatibility.md) and read what they require; the What to read bound
does not limit this check. Return its candidates in the same packet shape.

## Return

A compact coverage summary (paths and behavior inspected, contracts checked, gaps) and candidate packets: category,
current path/lines, claim, concrete signal, trigger and suspected outcome or simpler alternative, supporting evidence,
counterevidence, unknowns, exact missing verification, claim confidence, and impact/value separately. Do not discard a
concrete concern merely because one evidence link remains unverified. Return relevant test ideas separately, and name
any check the repo instructions require before commit. The main agent decides what reaches the final review.
