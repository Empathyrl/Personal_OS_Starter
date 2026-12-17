# How It Works

A plain-English guide to SkylerOS, the personal AI setup this kit is based on, and to the one your kit will build for you.

## What this is

SkylerOS is Skyler's personal "operating system" for getting things done with AI. It isn't a new computer program you buy. It's a few simple parts working together on one PC:

- **Claude Code**, Anthropic's AI assistant that can read and write files on your computer.
- **A notes vault**: a folder of plain notes (opened in Obsidian) that acts as the AI's memory.
- **A rulebook** that tells Claude who you are, how you like answers, and what it must never do.
- **A small dashboard** in your web browser with buttons for the things you do every day.
- **Safety rails** that stop it storing secrets or doing anything risky without your yes.

This kit asks you some questions and then builds your own version, shaped around what *you* do. It runs only on your computer, on your own Claude plan.

<svg viewBox="0 0 760 210" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Dashboard sends jobs to Claude Code, which reads and writes the notes vault, passing the secrets guard and Approvals"><rect x="10" y="60" width="180" height="90" rx="12" fill="#121519" stroke="#5b9cf8" stroke-width="2"/><text x="100" y="100" fill="#e7eaee" font-size="18" text-anchor="middle" font-family="Segoe UI, sans-serif">Dashboard</text><text x="100" y="124" fill="#8b94a0" font-size="13" text-anchor="middle" font-family="Segoe UI, sans-serif">your buttons</text><rect x="290" y="60" width="180" height="90" rx="12" fill="#121519" stroke="#5b9cf8" stroke-width="2"/><text x="380" y="100" fill="#e7eaee" font-size="18" text-anchor="middle" font-family="Segoe UI, sans-serif">Claude Code</text><text x="380" y="124" fill="#8b94a0" font-size="13" text-anchor="middle" font-family="Segoe UI, sans-serif">reads your rulebook</text><rect x="570" y="60" width="180" height="90" rx="12" fill="#121519" stroke="#3fbf7f" stroke-width="2"/><text x="660" y="100" fill="#e7eaee" font-size="18" text-anchor="middle" font-family="Segoe UI, sans-serif">Notes vault</text><text x="660" y="124" fill="#8b94a0" font-size="13" text-anchor="middle" font-family="Segoe UI, sans-serif">its memory</text><line x1="190" y1="105" x2="282" y2="105" stroke="#8b94a0" stroke-width="2"/><polygon points="282,99 292,105 282,111" fill="#8b94a0"/><line x1="470" y1="105" x2="562" y2="105" stroke="#8b94a0" stroke-width="2"/><polygon points="562,99 572,105 562,111" fill="#8b94a0"/><rect x="474" y="22" width="92" height="28" rx="6" fill="#181c21" stroke="#e3a33b"/><text x="520" y="41" fill="#e3a33b" font-size="12" text-anchor="middle" font-family="Segoe UI, sans-serif">Secrets guard</text><rect x="474" y="160" width="92" height="28" rx="6" fill="#181c21" stroke="#e3a33b"/><text x="520" y="179" fill="#e3a33b" font-size="12" text-anchor="middle" font-family="Segoe UI, sans-serif">Approvals</text><line x1="520" y1="50" x2="520" y2="98" stroke="#e3a33b" stroke-dasharray="4 3"/><line x1="520" y1="112" x2="520" y2="160" stroke="#e3a33b" stroke-dasharray="4 3"/></svg>

## How SkylerOS works

Here is Skyler's setup as it runs every day. Your kit builds the same core; the extras are examples of what you can add later.

1. **Everything starts in the vault.** Notes, rules, clippings and to-dos live as plain Markdown files. Claude is told to answer from the vault first, and to say plainly when the vault doesn't cover something instead of guessing.
2. **The dashboard is the front door.** Each button (Ask, Daily brief, Librarian, Process feedback, a free-text task) quietly starts Claude Code in the background with the right instructions.
3. **Claude follows the rulebook.** Before doing anything it reads `CLAUDE.md`: who Skyler is, how he likes answers (short, lead with the answer), and the hard rules (drafts only, never send or spend, never store secrets).
4. **Safety hooks check every step.** A small program looks at each file Claude is about to write and blocks anything that looks like a password, key or ID number. Riskier steps wait on an Approvals card for a yes or no.
5. **Corrections stick.** When an answer is wrong, a thumbs-down with a note goes to a feedback file. A "process feedback" run turns those notes into fixes in the right Rules note, so the same mistake doesn't come back.

Extras in SkylerOS that are **examples only, not in your kit**: work tools for Skyler's day job, a bot assistant on another platform that handles email and calendar handoffs, a stock-tracking money tab, a coding factory that works through a list of tasks, voice control, cheaper local AI models for simple jobs, a pause switch for gaming sessions, and automatic backups.

## The pieces

### The notes vault (raw → wiki → outputs)
A folder of plain notes you open in Obsidian. It has a simple flow:
- `raw/`: things you drop in as they are (clippings, pastes, transcripts). Never edited.
- `wiki/`: notes the AI writes up from what's in `raw/`.
- `outputs/`: finished work, like reports, plans and drafts.
- `Inbox/`: new things, your **To Confirm** list (questions it couldn't answer), feedback, and daily briefs.
- One folder per area of your life (Work, Gaming, Health...), each with a Hub note and a `Rules.md`.

### The rulebook (CLAUDE.md)
A plain text file in your OS folder that Claude Code reads first, every time. It says who you are, how you like answers, where your notes are, which helpers exist, and the hard rules. You can edit it yourself any time.

### Skills
Step-by-step instructions Claude follows for a job. Your kit includes three:
- **ask-notes**: answer only from your notes, cite the notes used, and log gaps to To Confirm.
- **save-fix**: put a correction in the right Rules note, with a dated change-log line.
- **daily-brief**: write today's short brief to `Inbox/Daily/`.

### Helper agents
One helper per area you pick, plus a **librarian** that keeps the vault tidy (sorts the Inbox, fixes broken links, merges duplicates, never deletes). Each area helper reads its area's Rules note first.

### The secrets guard
A small safety program that runs before every file write. If the text looks like a password, key, token or ID number, the write is blocked. It also blocks any folder you said it must never touch.

### Approvals
When a dashboard job wants to do something outside its lane (run a command, use the web, or write outside your notes), it doesn't just do it. It puts a card on the dashboard's **Approvals** tab and waits for you to press Approve or Deny. No answer in 10 minutes means no.

### The dashboard
A page in your browser at `http://127.0.0.1:8780/`, only reachable from your own computer. Tabs: **Home** (greeting, today's brief, To Confirm), **Ask**, **Agents**, **Vault**, **Approvals**, plus **My Setup** to change your answers later.

### The feedback loop
Every answer has 👍 and 👎 and a note box. Notes land in `Inbox/Harness Feedback.md`. **Agents → Process feedback** turns them into fixes in your Rules notes. This is how your OS gets better at being *yours*.

## What your kit builds

From your answers, the build makes:
- **Your OS folder** (default: your home folder, named after your OS) with the dashboard, safety hooks, self-tests, `Start` and `Stop` launchers, and a desktop shortcut on Windows.
- **Your rulebook**, written by Claude from your answers: who you are, how you like answers, your hard rules.
- **One helper per area**, plus the librarian.
- **Your vault**: a new one, or your existing one with its own folders added. Existing notes are never overwritten or deleted. If you don't allow edits to your existing notes, it only writes in its own folders and asks first anywhere else.
- **A build report** (`BUILD-REPORT.md`) saying what was built, how to start it, and anything that needs a fix.

The safety parts (secrets guard, Approvals, and "never send messages, never spend money, never delete files") are always on. You can add rules, but you can't take these away.

## Before you start

You need these on your computer. The setup page checks which ones you already have.

| Program | Why | Where to get it |
|---|---|---|
| Claude plan (Pro or Max) | Runs every build and every dashboard job | https://claude.com/pricing |
| Claude Code | The engine your OS runs on | https://code.claude.com/docs/en/setup |
| Git for Windows (Windows only) | Claude Code on Windows needs it | https://git-scm.com/downloads/win |
| Python 3 | Runs the setup page and your dashboard | https://www.python.org/downloads/ |
| Obsidian | Reads and edits your notes vault | https://obsidian.md/download |
| Syncthing (optional) | Free sync of your notes to a phone or second PC | https://syncthing.net/downloads/ |

After installing Claude Code, open a terminal, type `claude`, and log in with your Claude account once. The setup page has a **Test Claude** button to check it worked.

When installing Python on Windows, tick **"Add python.exe to PATH"** on the first screen.

## Your first day

1. Open Obsidian, choose **Open folder as vault**, and pick your vault folder.
2. Add a few notes to each area folder, or drop things into `raw/`. Even five short notes make a difference.
3. On the dashboard, try **Ask**: "What are my rules for Work?" It will answer from your notes and show which notes it used.
4. Press **Write today's brief** on the Home tab.
5. When an answer is off, press 👎 and say what was wrong. Then run **Agents → Process feedback**.
6. Check **To Confirm** now and then. Answering those questions (as notes) is the fastest way to make it smarter.

## Add-ons for later

None of these are in the kit. Each is a project you can add once the basics feel natural:
- **Email and calendar**: read mail and write drafts; your brief can include today's events. Drafts only.
- **Voice**: talk to your OS and hear answers.
- **Money tracker**: a tab that watches the stocks or accounts you care about.
- **Bot-team bridge**: talk to your OS from a chat app.
- **Coding factory**: let it work through a list of coding tasks in their own folders.
- **Local or free AI models**: cheaper models for simple jobs like sorting and labeling.
- **Skill finder**: find, safety-check and install new skills.
- **Phone access**: reach your dashboard from your phone over a private network.
- **Scheduled runs**: the daily brief written automatically every morning.

## Questions

**What does it cost?** The kit is free. Everything runs on your own Claude plan (Pro or Max). Bigger jobs use more of your plan's usage; simple questions use little.

**Is my stuff private?** Everything stays on your computer. The dashboard only listens to your own machine. The kit never asks for passwords or keys, and the guard blocks them from being saved.

**Where do my files live?** Your OS folder (default: in your home folder) and your vault (where you chose). Both are plain folders you can open and back up.

**How do I start and stop it?** Start: the desktop shortcut or `Start.cmd` in your OS folder. Stop: `Stop.cmd`. On a Mac, use `Start.command` and `Stop.command`.

**How do I change my answers?** Press **My Setup** on the dashboard, change anything, then **Rebuild** on the Review page. Files you edited are kept (the new version is saved next to them as `.new`), and notes are never overwritten.

**How do I update to a newer kit?** Unzip the new kit, double-click **Start Here**, and use **Update it** on the first page. Only the core (dashboard, safety hooks, tests) changes.

**It says something about Claude not being logged in.** Open a terminal, type `claude`, log in, then press **Finish build** (or try again).

**Does it work on a Mac?** It should, but Mac support is untested. If double-clicking `Start Here.command` says you don't have permission, open Terminal in that folder and run `chmod +x *.command`.
