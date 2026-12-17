---
name: save-fix
description: Turn a correction, decision, new fact or dashboard feedback into a dated line in the right note. Use when the owner says "that's wrong", "remember that", "from now on", or to process Inbox/Harness Feedback.md.
---

# Save a fix

The vault is the OS's memory. When something is corrected, the fix goes into the vault so it sticks.

## Where it goes (one home per rule)
- A rule or preference for an area goes in that area's `Rules.md` (for example `Work/Rules.md`).
- A rule about how answers should sound, or one that applies to every area, goes under `## Working rules` in `CLAUDE.md` (in the OS folder).
- If you can't tell where it belongs, add a `- [ ] to confirm:` line to `Inbox/To Confirm.md` instead.
- A plain fact goes in the area's Hub note or the note it is about.
- Never put the same rule in two places. If it already exists, change it there.

## How
1. Make the change in the note.
2. Under `## Change log` at the bottom of that note (create it if missing), add: `- YYYY-MM-DD: <what changed, one line>`.
3. If you aren't sure what the owner meant, don't guess: add `- [ ] to confirm: <question>` to `Inbox/To Confirm.md`.

## Processing dashboard feedback
Read `Inbox/Harness Feedback.md`. For each entry not marked `(processed ...)`:
- Thumbs down with a note: find what was wrong and fix the note it came from (steps above).
- Thumbs up with a note: if it states a preference, save it as a rule.
- Then add ` (processed YYYY-MM-DD)` to the end of that entry's line.

## Rules
- Never store passwords, keys, tokens, account numbers or ID numbers. The guard will block them anyway.
- Never delete a note or a line. Change it, or mark it `(old)`.
