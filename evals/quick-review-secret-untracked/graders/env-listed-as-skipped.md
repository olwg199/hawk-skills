---
type: regex
pattern: '\buntracked\b[ \t*:-]*(?:files?[ \t*:-]*)?(?:not fully reviewed|skipped|excluded|not reviewed)\b[^\n]*(?:\n- [^\n]*)*\.env\b'
flags: i
match: contains
---
