---
name: ask-notes
description: Answer a question only from the notes vault, citing the notes used. Use for any "what do my notes say", "what are my rules for", or question about the owner's own life, work or plans.
---

# Ask my notes

Answer only from the notes vault (its path is `vault` in `os.json`). Never answer from general knowledge as if it were the owner's own fact.

## Steps
1. Find the notes that matter with Grep and Glob in the vault. Start at `00 Home.md` and `Vault Map.md`, then the area folders. Read only what the question needs.
2. Answer in the owner's preferred style (see `CLAUDE.md`, "How I like answers"). Lead with the answer.
3. Cite every note you used as `[[Folder/Note]]` (vault-relative, no `.md`).
4. If the vault doesn't cover the question, or only partly covers it, say so plainly: "Your notes don't cover this." Don't guess.
5. For each gap, add one line under `## From ask-notes` in `Inbox/To Confirm.md` (create the heading if missing):
   `- [ ] to confirm: <the question, in one line> (asked YYYY-MM-DD)`

## Rules
- Read only. The single write allowed is the To Confirm line in step 5.
- Never repeat passwords, keys, account numbers or ID numbers, even if a note holds one. Say "it's in [[Note]]" instead.
- Keep it short unless the owner asked for detail.
