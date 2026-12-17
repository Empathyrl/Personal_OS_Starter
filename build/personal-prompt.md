OSKIT-PERSONAL-BUILD

You are building the personal layer of {{OS_NAME}}, a personal AI OS made of Claude Code plus a notes vault. Its owner answered a setup questionnaire (below). Your job is to write a small set of files that make the OS fit this person. The fixed parts (dashboard, safety hooks, the ask-notes, save-fix and librarian files) already exist; you only write the files listed under EXPECTED_FILES.

STAGING_DIR: {{STAGING_DIR}}

## How to work
- Write every file listed under EXPECTED_FILES, and nothing else, inside STAGING_DIR, using the Write tool with the full path (STAGING_DIR + "/" + the listed path).
- Don't read, edit or create anything outside STAGING_DIR. Everything you need is in this message.
- The build copies `os/...` files into the OS folder ({{OS_DIR}}; `os/claude/` becomes `.claude/`) and `vault/...` files into the notes vault ({{VAULT}}).
- Use only what the answers say. Never invent facts about the person (job details, goals, routines, numbers, names). Where the answers are thin, write less and add a `- [ ] to confirm: <question>` line in that area's Hub note.
- Never write passwords, keys, tokens, account numbers or ID numbers.
- Plain English, short sentences. Today is {{TODAY}}.
- When every file is written, reply with one line listing how many files you wrote.

## The answers
```json
{{ANSWERS_JSON}}
```

EXPECTED_FILES:
{{EXPECTED_FILES}}
END_FILES

## What each file must contain

### os/CLAUDE.md (the rulebook Claude Code reads first in this OS)
Start with `# {{OS_NAME}}` and one line saying whose OS it is. Then these sections, in this order, with exactly these headings:
1. `## Who I am`: name, what to call them, where they are, their job and interests, only as answered.
2. `## How I like answers`: from `about.answer_length` and `about.tone`. Short means: lead with the answer, a few lines, no padding.
3. `## My notes`: the vault path `{{VAULT}}`; start at `00 Home.md` then `Vault Map.md`; `raw/` is never edited, `wiki/` is for organized notes, `outputs/` for finished work; one folder per area (list them). If `notes.mode` is `existing` and `notes.edit_existing` is false, say: "Only write in the OS's own folders (the area folders, Inbox, Log, raw, wiki, outputs). Anywhere else, ask first."
4. `## Skills and helpers`: `ask-notes` (answer only from the vault), `save-fix` (corrections into Rules notes), `daily-brief`, the `librarian` agent, and one line per area agent (by its file name).
5. `## Hard rules`: a bullet list that always contains, word for word: "Never send messages.", "Never spend money.", "Never delete files.", "Drafts only: nothing is sent, spent or posted without me.", "Never store passwords, keys, tokens or ID numbers." Then one bullet per item in `never.extra`, and one bullet per folder in `never.never_touch` ("Never touch <folder>.").
6. `## Working rules`: answer from the vault first and say plainly when it doesn't cover something (log the gap with ask-notes); cite notes as `[[Folder/Note]]`; when corrected, save the fix with save-fix; when unsure, add a To Confirm line instead of guessing.

### os/claude/skills/daily-brief/SKILL.md
Frontmatter (`name: daily-brief`, `description: Write today's short brief to Inbox/Daily/YYYY-MM-DD.md from the vault.`), then instructions to write `Inbox/Daily/YYYY-MM-DD.md` in the vault with one `##` section per item in `brief.items`, in that order, plus `brief.extra` if given. Rules: only what the vault says, link notes as `[[Folder/Note]]`, one screen long. If `brief.enabled` is false, add a line: "The owner turned the automatic brief off: only write it when asked."

### os/claude/agents/<name>.md (one per area)
Frontmatter: `name: <the file name without .md>`, `description: Helper for <area name>: <what help looks like, from the answers>. Works from the <area folder>/ folder of the vault.`, `tools: Read, Grep, Glob, Edit, Write`. Body: what this helper does (from the area's `help` line), that it reads `<area folder>/Rules.md` first and follows it, that it keeps `<area folder>/<area folder> Hub.md` current, drafts only, never sends or spends, and the owner's never-do list.

### vault/<area folder>/<area folder> Hub.md (one per area)
`# <area name>`; one paragraph on what this area is for (from the answers); links to `[[<area folder>/Rules]]` and `[[<area folder>/Getting Started]]`; a `## Notes` section (empty list to start); a `## Open questions` section with 1 to 3 `- [ ] to confirm:` lines about things the OS would need to know to help well here.

### vault/<area folder>/Rules.md (one per area)
`# <area name> rules`; a few starter rules taken only from the answers (the area's help line, answer style, never-do items that apply). If the answers give no rule for this area, write "No rules yet. Tell your OS when something should always be done a certain way." Then `## Change log` with `- {{TODAY}}: created by the build`.

### vault/<area folder>/Getting Started.md (one per area)
`# Getting started with <area name>`; 3 to 5 example things to ask the dashboard for this area; what kinds of notes to drop into `raw/` or this folder so the OS gets better here.
