Before starting

Install Python (free) from https://www.python.org/downloads/. On Windows, tick "Add python.exe to PATH" on the installer's first screen. Start Here needs Python to open the setup page; without it, it shows a message and opens the download page.
Have a paid Claude plan (Pro or Max). Everything else is free.

Setup
3. Unzip the kit. Right-click the zip and choose Extract All. Starting it from inside the zip only shows a message saying to unzip first.
4. Double-click Start Here (on a Mac, Start Here.command). A setup page opens in the browser. It runs only on their computer.
5. Checklist page. It shows what's installed and has an official download link for each missing program:

Claude Code (required)
Git
Obsidian
Syncthing (optional, for syncing notes between devices)

Install what's missing, then press Check again.
6. Log in to Claude Code once. Open a terminal, type claude, and sign in with their Claude account. Back on the page, press Test Claude. It sends one tiny message to confirm it works.
7. Read "How it works" (about 5 minutes). It's a plain-English tour of the system.
8. Answer the questions. Everything saves as they type, and they can close the page and come back later.

About you: name, location, job, preferred answer length and tone.
Your areas: up to a handful, like Work, Fitness or Gaming. Each gets its own helper and notes folder.
Your notes: make a new Obsidian vault, or point at an existing one. An existing vault is read-only by default.
Morning brief: on or off, and what goes in it.
Your tools: only shapes the add-on ideas in their build report.
Never do: the three built-in rules (never send messages, never spend money, never delete files), plus their own rules and folders it must never touch.
Look: the OS's name, color, and dark or light theme.
Review page. It shows where everything will go. Press Build my OS.

The build (a few minutes)
10. The kit lays down the core: dashboard, safety hooks, approvals and notes vault. Then one Claude run writes their personal rulebook and helpers. Then the OS runs its own self-tests and writes BUILD-REPORT.md.
11. The dashboard opens at http://127.0.0.1:8780. If that port is busy, it takes the next one, and the link on the Build page may still say 8780.
12. In Obsidian: choose Open folder as vault and pick the new vault folder.
13. Read BUILD-REPORT.md in the OS folder.
14. Press Close setup on the setup page when done.

If something goes wrong

If Claude didn't finish the personal step (usually because Claude Code isn't logged in), fix that and press Finish build. The core already works.

After setup

Daily use: Start in the OS folder (or the desktop shortcut the build creates) opens the dashboard, and Stop closes it.
Change answers: the OS keeps its own copy of the setup. Open it from the OS's setup folder (or the dashboard's My Setup link), change the answers, and press Rebuild. Files they've edited and their notes are kept.
New kit version: unzip it, run Start Here, and press Update it next to their OS. An OS in a folder the page doesn't list can be typed in instead. Their answers, personal files and notes stay as they are.
