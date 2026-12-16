# Researcher brief

Read by every `hawk-quick-review` researcher before starting. The assignment message gives the variable part: the
bounded area, lenses, question, intent, focus notes, scope and diff command, assigned paths and untracked files,
applicable instruction paths and connecting contracts, and the compatibility pass if assigned. Links
below are relative to this file's folder.

## Rules

- Read-only: never edit files; run builds or tests only when the assignment's Verification line names them.
- Use the assigned lenses plus simplification. Read only the Review lenses section of
  [review core](review-core.md), the [clear-code rules](code-clarity.md), and only the Candidate reporting, Simpler
  approaches and High-value test suggestions sections of [adjudication](adjudication.md). The final finding gate is
  the main agent's; do not apply it.
- The question is which intended outcome fails, for whom, and under what supported conditions.

## What to read

Exclude paths marked as skipped even when they are direct dependencies. To check a suspected defect in your
assignment, name the claim first and read only the part of skipped code that can settle it.

Read your assigned diff, the project's own files it directly touches or depends on (definitions, callers, nearby tests),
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

Stop investigating a concern once it is supported enough for adjudication, ruled
out, or has a clearly stated missing verification. Return consequential
interaction questions to the coordinator with source references instead of
expanding into adjacent systems. Then continue the remaining assigned changes
before returning the coverage summary.

In each packet, give the current repo-relative path and line range, plus a brief
fix-location note if behavior spans files. Cite source locations for evidence
and counterevidence so the main agent can verify them directly. Attach
removed-code or missing-block concerns to the nearest surviving owner line. Rate
claim confidence from 0–100 as a rough judgment, not a calibrated probability,
and describe trigger reachability/frequency and impact or improvement value
separately. Mark unknown links as unknown; neither serious impact nor a high
score substitutes for evidence. No numeric floor applies to candidates.

A compact coverage summary (paths and behavior inspected, contracts checked, gaps) and candidate packets: category,
current path/lines, claim, concrete signal, trigger and suspected outcome or simpler alternative, supporting evidence,
counterevidence, unknowns, exact missing verification, claim confidence, and impact/value separately. Do not discard a
concrete concern merely because one evidence link remains unverified. Return relevant test ideas separately, and name
any check the repo instructions require before commit. The main agent decides what reaches the final review.
