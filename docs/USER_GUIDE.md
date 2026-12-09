# User guide

Open **http://localhost:3010** after starting the app (see the README). The dot in the header
shows whether the server is connected.

## 1. Set up a project

1. **Projects → New project.** Only the name is required. Choose a lifecycle stage, priority,
   dates and the workstreams you actually need (you can change them later).
2. Use **“Add problem statement, scope, users, risks and more…”** to capture context. Leave
   unknowns blank; the Overview shows them as “Not yet defined” so gaps stay visible.

## 2. Break the work down

Inside a project:

- **Workstreams tab** — add, rename or remove workstreams (removing one keeps its tasks).
- **Milestones tab** — add milestones with due dates and deliverables. Warnings flag missing
  deliverables, missing tasks, tasks without acceptance criteria and overdue milestones. A
  milestone is only *Achieved* when you set it.
- **New task** — link it to a workstream and milestone; add an estimate, acceptance criteria and
  deliverables. Open any task to add **subtasks**, **dependencies** (“waits for”) and **updates**.

**Status and progress are separate.** Set status (To Do, In Progress, Blocked, In Review,
Completed, Cancelled) and progress % independently. Completing a task sets it to 100%; completing
all subtasks never completes the parent for you.

**How progress is calculated:** hover or focus any progress bar. Tasks are weighted by their
explicit *weight*, otherwise their estimated hours, otherwise equally. Cancelled tasks are left out.

## 3. Work the tasks

- **Board** — drag cards between columns, or use a card's **⋯** menu (keyboard friendly).
- **Backlog / My Tasks** — search, filter by status, priority, overdue or blocked; sort; select
  several tasks to change status or priority, or plan them for today, in one go.
- Click any task title to open its panel: quick status/priority/progress/planned-day controls,
  subtasks, dependencies, updates and full history. Archive keeps a task but hides it; Delete is
  permanent and asks for confirmation.

## 4. Plan your time

**Planner → Day**: tasks planned for the day, tasks **carried over** from earlier days (move one,
or “Move all”), tasks due but not planned, completed work, blockers and updates. Record the
day's objectives and **available hours** — capacity is only checked when you enter hours.

**Week**: drag tasks between days or from *Unscheduled*; see planned hours per day, deadlines,
upcoming milestones, and planned-versus-completed counts. **Month**: weekly planned-versus-completed,
milestones and deadlines, monthly objectives.

**Plan check** (project tab): missing acceptance criteria, estimates and deliverables; tasks due
before the work they depend on; bottlenecks; work past the target date; over-capacity days.

## 5. Record what happened

**Add daily update** (dashboard, project header or planner): choose *Progress update*,
*Decision*, *Blocker*, *Research*, *Unplanned work* or *Note*, optionally link a project and task,
and record hours. Updates appear on the project's **Decisions & updates** tab and in reports.

## 6. Report

**Reports** (or a project's Reports tab): choose daily, weekly or project, a date, an optional
project and a stakeholder or technical format, then **Generate**. The draft opens as a formatted
**Preview**: an *At a glance* summary, then sections grouped under one heading per project (weekly
achievements are dated by working day; weekend work counts on Monday). Status changes show first →
last; newly added tasks are counted rather than listed (listed in the technical format). Use the
**Edit** tab to change the text, then **Copy**, **Download**, **Word**, **PDF**, **Slides** or **Save**.
Reports contain only recorded data: sections with nothing recorded are left out and named in one
closing line (e.g. “No risks, decisions or research recorded this week”).

## 7. Keep and reuse knowledge

**Knowledge & Research → New item.** Choose a category (research, troubleshooting guide, decision,
runbook, lesson learned, template…) to get its structured fields. Set the **verification status**
honestly — items start as “Research — not yet applied”. Every save keeps the previous version;
restore any version from the history. On an item you can record its **origin project**, mark where
it was **reused**, link tasks, and link other items as **evidence for** a decision or as
**superseded** (the older item is then marked Outdated). On a project's **Decisions & updates**
tab, **Save to knowledge** turns a recorded decision or research note into a draft item.

## 8. Methodologies & playbooks

Browse the library (13 starter methodologies, including *Assessing an existing codebase*). Open
one to see its stages, activities, expected outputs and deliverables. **Adopt into a project** —
all stages or only some — to create a milestone per stage and a task per activity (existing tasks
with the same title are skipped). Track deliverables on the project's **Methodology** tab. Edit
**Details** or **Stages** to change a methodology (each change is versioned), **Publish** it when
ready, or **Duplicate** it to adapt it. When a project goes well, use **Save as reusable playbook**
(project Methodology tab) or **Create from a project** to turn its plan into a draft — then remove
anything project-specific or confidential before publishing.

## 9. Documents & artefacts

**Folders tab:** register a project folder by its full path, then **Scan and choose files** and
index the ones you want. The workspace only reads files: it never moves, edits or deletes them,
and it never lists or opens secret files such as `.env` or keys. **Documents tab:** filter and
search; add links to documents elsewhere or short notes; open a document to change its category,
status or project, preview text files, and link it to tasks. A project's **Library** tab shows its
knowledge and documents.

## 10. Voice & writing

**Record** (pause, resume, stop, play back, then **Transcribe**) or **type or paste** text. On the
note, edit the transcript, then use **Writing tools**: clean transcript, bullet points, structured
notes, meeting or research notes, a daily update or a task breakdown — **Save as update** to record
it. **Find suggestions** proposes tasks, blockers and decisions; edit, then **Create task** /
**Record update**, **Reject** or decide **Later**. Possible duplicates of existing tasks are flagged.
Outputs marked “needs AI” are not available until an AI provider is added — they are never faked.

Press **⌘K / Ctrl+K** anywhere to search everything.

## 11. Assistant (optional AI)

Turn it on in **Administration → AI assistant** (see DEVELOPMENT_SETUP). Then use **Assistant**:
**Ask** about one project or everything (quick questions included); **Write** an email reply,
weekly update, requirements, summary or rewrite using a project's context; **Notes → tasks** to
get suggested tasks with priorities, estimates and acceptance criteria to approve; **New project
from an idea** to get a draft brief that opens in the project form; **Research draft** to create a
research record saved as “AI suggestion — awaiting review”. Each answer shows the workspace
records it was given. AI also appears where you work: **Suggest with AI** for subtasks in a task,
AI outputs and **Find with AI** on voice notes, and **Add AI executive summary** in reports.
In copy-and-paste mode, each request opens a window with the prompt to copy into your chat and a
box to paste its answer.

## 12. Share with stakeholders

- **Project → Export:** status update (PowerPoint, PDF or Word), project brief (Word or PDF) or the
  full project report.
- **Reports:** export a draft or saved report as Word, PDF or slides.
- **Knowledge item → Export:** Word or PDF (unverified items carry a warning).
- **Assistant answers and drafts:** download as Word or PDF.

Exports are generated from what is recorded at that moment, and say so in their footer.

## 13. Connect codebases and Claude Code

On a project's **Codebase** tab, enter the project's folder and **Connect folder**. The workspace
shows commits (message and changed files), uncommitted changes and Claude Code session summaries,
and checks for new commits every few minutes (or **Sync now**). A commit like “Fix ISSUE-0001”
suggests marking that task done; suggestions appear under **Updates waiting for your review** on
the tab and on the dashboard — **Apply**, **Reject** or **Later** (or **Apply all**).

Claude Code progress is picked up with nothing to set up: the workspace reads the progress files
in the folder (PROGRESS.md, issue indexes, worklogs, backlogs, CHANGELOG) on this computer only.
Items marked done (“Done”, “Closed”, ✅, `- [x]`) next to a task ID or title become suggestions.
Edit the list of files under **Change settings → Progress files to read**. Optional direct Claude
tools are under **Administration → Claude Code**; they change Claude Code's settings and share
task data with Claude, so use them only if your organisation allows it (task sharing is off by
default). Add people's names under **Administration → Privacy** to have them masked.

### Project tracker (work done each day)

Each project keeps a tracker at `docs/project-management/PROGRESS-AND-PLAN-YYYY-MM-DD.md` (Claude
Code writes it; the newest date wins). On the project's **Tracker** tab, press **Refresh tracker**
(the background sync also does this). The workspace proposes, grouped by working day:

- **Work done** each day: matching tasks marked done, new done tasks, and one work-log entry per day.
- **Milestones** (`Week 1 milestone`, `M3: …`) with their status and due date, and the
  **milestone criteria** (Verified → Completed, In progress, Not started → To do).
- **The plan**: to-do tasks on their planned day under their milestone, or a new planned day for an
  existing task.

Working days are **Monday to Friday**: anything done on a Saturday or Sunday is counted on the
following Monday. Click **Edit** on any item to change its title, status, progress, milestone,
workstream or dates, then **Approve**, **Reject** or **Later**, or approve a whole day, section or
everything at once. Nothing changes until you approve. Items flagged “possibly the same as …”
probably already exist: reject them if so. Rejected items are not proposed again.

### Projects folder and discovery

Keep technical projects in one folder (set under **Administration → Projects folder**; here
`MY RESEARCH & WORK/Projects`). On **Projects**:

- **Discover projects** lists project folders there that are not connected yet; **Add** creates the
  project and connects its folder (read only).
- **Start a new project** creates the folder with a starter tracker and a `CLAUDE.md` telling
  Claude Code how to keep it. Nothing existing is overwritten.

For an existing project, copy the tracker instructions from **Administration → Projects folder**
into its `CLAUDE.md`.

### Keep AI answers (browser extension)

Use ChatGPT, Claude, Gemini or Copilot in your browser, signed in with your own account. With the
**Keep to DGS** extension installed (**Administration → Browser extension**), tick **Keep** on the
answers you want (or select text and press **Keep selection**). In the Keep bar, choose the project,
or **New project…**, and save as a note (it appears in the project's Library with a link back to the
chat) or as a progress update. On a code block, **Add to file** lets you choose the project and the
path, **Preview** the new file or the before/after, then **Write file**. Writing must first be
allowed in Administration, and only works inside the project's connected folder. Nothing else
from the chat is stored.

## 14. Repository analyzer

**Repository analyzer** (Knowledge group) turns a public GitHub link into a report.

1. Paste a link in the form `https://github.com/owner/repository` and choose **Analyse repository**.
   Private repositories, other hosts, branches and paths are refused. The page checks the shape of the
   link as a convenience; the server makes the final decision and its message is shown if it refuses
   (for example while another analysis is running, or if the analyzer is switched off).
2. Open the analysis from the history list. A progress line (queued, fetching, analysing, drafting, done
   or failed) updates by itself while it runs. A failure shows a short, safe reason.
3. The **Report** tab shows the commit analysed, folder structure (use the arrow keys, Enter to open or
   close folders), languages, frameworks, a searchable dependency table, CI, containers, tests,
   documentation, licence, entry points and **Rule-based** integration hints. A notice appears if the
   repository was too large and only part was examined.
4. The four written sections (problem statement, high-level architecture, technical architecture,
   adoption and integration) are labelled by source. **AI draft — awaiting review** is a draft to check,
   not a fact. **Prompt ready — paste the answer** (Copy and paste mode): choose **Copy prompt**, run it in your
   chat tool, paste the JSON answer into the box and choose **Use this answer**. **Not available — AI is off**
   links to Administration, where AI can be switched on; analyse the repository again afterwards.
5. **Delete** removes a stored analysis (not allowed while it is running).

Repository text is untrusted: it is shown as plain text and nothing in it is run. Excerpts leave this
machine only if you have chosen a remote AI service.

### Explore the code: Code map, Quests and Quiz

When the analysis is done, three more tabs sit beside **Report**. They are loaded only when you open
one. If an analysis was made before the code map existed, or the map could not be built, the tab says
so and gives the reason; analyse the repository again to get a map.

**Code map.** Folders, files and classes are drawn as boxes and start collapsed; use the arrow button
on a box to open it. At most about 300 boxes are drawn at once, with a “N more” box where there are
more, so large repositories stay readable. Drag to pan, scroll or use the controls to zoom, and use the
small overview to jump around. Links are drawn by type: **imports**, **inherits from**, **calls** and
**tests** (see the **Legend**). Links marked **approximate** (dashed) are matched by name only, so they
can be wrong; calls are always approximate. Search by name to jump to a box, and untick a kind to hide it.

- **Fog of war.** Boxes you have not opened are muted, dashed and labelled **Unexplored**. Opening a box
  (click it, press Enter, or choose it from search, a link or a quest) marks it **Explored**. The label
  and icon carry the state, not colour alone. Your visits are saved on the server after a short pause,
  so they survive a reload; if saving fails you see why and can choose **Retry saving**, and nothing you
  opened is lost meanwhile.
- **Detail panel.** Shows the kind, name, file and lines, signature, route, decorators, base classes, a
  rule-based explanation, and who **uses** it and what it **uses** (choose a name to jump there). The AI
  explanation is labelled **AI draft — awaiting review**, **Prompt ready** or **Not available**. In
  Copy and paste mode, copy the prompt above the map, run it in your chat tool and paste the answer back.
- **XP and levels.** You earn XP for opening boxes, finishing quest steps and quests, and answering quiz
  questions correctly first time. The server works out XP, level and quest progress; the page only shows
  them. Gains are announced politely to screen readers and animated only if your system does not ask for
  reduced motion.
- **Outline.** Choose **Outline** instead of **Map** for the same graph as a list you can walk with the
  keyboard (Tab, Enter) and read with a screen reader. Selection is shared with the map.

**Quests.** Short guided routes generated from the map (find the entry point, follow a request to the
data layer, meet the core classes, see how it is tested). A step is done when you open its box; choose
**Show on map** to go there. If the map cannot support a quest it is left out, and the tab says so when
none could be made.

**Quiz.** One question at a time with four answers, generated from the map (no AI involved). Submit to
see whether you were right and why. Only your first answer to a question scores; trying again shows the
result but earns nothing. A running score is shown, and a summary at the end.

**Privacy.** Names, signatures and first documentation lines leave this machine only if you have chosen
a remote AI service to write explanations; in Copy and paste mode they leave only when you paste the
prompt into your own tool. Function bodies and whole files are never stored or sent.

### Review a repository you have cloned (local folder, private repositories)

Use this for a repository on your own computer, including a private one. No GitHub token is needed
and nothing is cloned or copied: the folder is read in place and never changed or run.

1. On **Repository analyzer**, choose **Local folder** under **Source**, enter the full path of the folder
   and choose **Review folder**. The server refuses `/`, your home folder itself, system areas and anything
   that is not a readable folder; its reason is shown under the form. Symlinks are not followed and
   secret-looking files (such as `.env` and keys) are listed by name but never opened.
2. **Allow AI drafts for this run** is off by default. Off: no AI is used and the rest of the review is
   unchanged. On: names, signatures and first documentation lines — never code — go to the configured AI
   service. After you start the run a notice names the service that would receive them; a remote service
   gets a stronger warning. The notice stays at the top of the analysis page.
3. The history shows a **Local** badge and the folder's name only. The analysis page shows the full path
   (with a **Copy** button) and the note that it describes a private repository, so exports are marked
   Confidential. A local run has no fetching step; it shows queued, analysing, mapping, reviewing,
   drafting and done.
4. When the analysis is done, open the **Review** tab (it is loaded only then, and not refreshed by itself).
   It shows counts by severity and by category (there is **no overall score or grade**, so a serious issue
   cannot be averaged away), a list of findings you can filter by severity, category and confidence and
   search, and a **prioritised roadmap** (essential for release, important, desirable, post-release).
   Open a finding to see the rule, explanation, recommendation and `file:line` evidence (with a copy button;
   paths are plain text, never links). **Confirmed by rule** is a certain match; **Approximate — verify**
   is a heuristic a person should check. The roadmap is a proposal for you as the reviewer, not a decision.
   **Verdict.** Above the findings the review states a **verdict** in words and with an icon: **Fail** (an open
   defect that cannot be waived), **Review required** (an open policy item or a provisional defect that a
   person must decide on) or **Pass** (neither). It lists the rules that drove it. It is computed from the
   rules and is not a score; advisory findings never change it. A defect found only by pattern matching
   (marked Approximate) asks for review rather than failing outright. Each finding shows an **Effect**
   (defect, policy, signal or advice) and a **Tier** (gating, provisional or advisory).
   **Waiving.** Open a finding and choose **Waive…** to accept it. You must give a reason (at least 10
   characters); the owner is free text and defaults to "owner"; the date is today. A waived finding stays
   visible as **Waived**, is left out of the verdict, and **Remove waiver** undoes it. **Defects cannot be
   waived** (the button is disabled and says so): fix them. A waiver belongs to the repository and the
   finding, so it still applies when you review the same repository again. Waivers match by rule and file,
   not by line, so moving code inside a file keeps the waiver, while moving it to another file does not.
   **Since the previous review.** When the same repository (same GitHub link or same folder) was reviewed
   before, the tab shows how many findings are new, fixed, still open or waived, and the downloaded
   Word, PowerPoint and Markdown documents gain a **Changes since the previous review** section.
   **AI-agent setup.** The fifth category, **AI-agent setup**, looks at how the repository is set up for AI
   coding agents: instruction files (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.cursorrules`, Windsurf, Cline and
   Copilot instruction files), and for Claude Code also skills, agents, commands, settings, hooks, MCP
   configurations (`.mcp.json`) and plugin manifests. A panel above the findings lists the tools found and how
   far each was checked. Claude Code is checked fully; for the other tools the instruction files and MCP
   configuration are checked and the rest is shown as **detected, not evaluated**. The rules look for a missing
   or oversized instruction file, misspelt or missing skill and agent keys, descriptions that do not say when to
   use them, broken file references, hooks that point to a missing script, broad permissions (for example
   `Bash(*)`) and switched-off permission prompts, secrets in agent files, unpinned MCP servers and `:latest`
   images, prompt-injection phrases and hidden characters, and two cross-file checks (a deny rule that an
   instruction contradicts, and a rule written only in prose, such as "do not commit", that the agent's tools
   still allow). Limits: the files are only read, never run, so nothing says whether a hook or server works;
   prose rules are heuristics marked **Approximate**; settings kept outside the repository (your user-level
   or managed settings) are not visible; and a review made before this category existed shows no agent
   setup. Broad permissions, switched-off prompts, unpinned servers and floating images are policy items you
   decide on and can waive; a hook that points to a missing script is a defect and cannot be waived.
5. **What this review did not check** is shown at the top of the tab. It is a static review: nothing in the
   repository is executed (no tests, linters, builds or scripts), no vulnerability or advisory lookup is
   made, call and inheritance links are approximate, test coverage is judged by file naming only, secret
   hits show location and type but never the value, and it states whether AI was used. No findings does
   not mean no problems.
6. If AI drafts were allowed and a service is connected, an **AI commentary — not findings — awaiting
   review** panel may appear. It adds no findings and changes no counts.
7. **Download** the review as Word (.docx), PowerPoint (.pptx), PDF or Markdown from the Review tab or the
   **Download review** menu at the top. The buttons stay disabled, with the reason shown, until the
   analysis is done and the review is ready. Documents contain no source code and no secret values, name
   the commit (or the snapshot date), and for a local folder are marked **Confidential — describes a
   private repository** and contain file paths from the repository, so share them with care. The file is
   named after the folder (`<name>-repository-review.<ext>`), never its full path.

## 14a. Image to prompt

Open **Image to prompt** to turn a screenshot or photo into a ready-to-use prompt. Drop or paste an
image (PNG, JPEG, WebP, GIF or BMP, up to 10 MB), choose how to read it, add your own thoughts, pick
a template (Summarise, Explain, Rewrite, Extract structured data, Review code or config, Translate,
Custom) and copy the result into the AI tool you use.

- **Local text reading** (default) runs on this computer; the image never leaves it. Handwriting and
  dense tables read poorly; lines read with low confidence are marked. The first use is slower.
- **AI vision** sends the image to your configured AI service and can also describe it. The page
  names the service; a service that is not on this computer needs you to tick a confirmation.
  It is unavailable in copy-and-paste mode.
- **Refine with AI** gives a draft labelled *AI draft — awaiting review*; nothing is replaced until you accept it.
- A warning appears if the text looks like it contains a password, key or token (line and kind only).
  Always read the text before pasting it elsewhere; images can hold other people's data.
- Nothing is saved: the image and text are not stored, so copy your prompt before leaving the page.

## 14b. Design systems

Open **Design systems** (Knowledge group) to turn a design system written as Markdown into a theme you can
check. A local, rule-based reader (no AI, no network) does the reading.

1. Give it a name, paste the Markdown (up to 200 KB) and choose **Read design system**. Nothing is saved yet.
2. Check the preview: a coverage summary (how many values were stated and how many are defaults, with a bar
   and percentages), colour swatches with their values, fonts shown as sample text, the type scale, spacing,
   radii, shadows, breakpoints, component rules, a contrast table (AA and AAA pass or fail) and warnings
   with the source line. Every value is labelled **stated** (with its line) or **default**; a default
   is a neutral built-in value used where your text was silent.
3. Choose **Keep** to save it, or **Discard** to clear the paste and store nothing. The browser warns you
   if you leave the page with text you have not kept.
4. Under **Saved design systems** you can open one, rename it, edit its Markdown (you see the new preview
   before choosing **Save changes**) and **Delete** it at any time after a confirmation. Documents built
   from a design system (a later part of this feature) keep a frozen copy of the theme they last used.

If a font is not likely to be installed, the report says so; the preview falls back to a generic font.

### Prototype builder (Design documents)

Open **Prototype builder** (Knowledge group) to build a clickable prototype from your design system and download it
as one HTML file. Word output arrives in a later part.

**Start.** Choose the design system to use (or **Built-in defaults**), then **New from starter** (landing page,
dashboard, sign-up form, settings, list and detail) or **New blank prototype**. Nothing is stored yet. Under
**Saved prototypes** you can **Open**, **Duplicate** or **Delete** one (after a confirmation) at any time. A
prototype whose design system was deleted is marked **Detached**: it keeps its frozen theme, and when you open it a
note lets you **Re-attach** it to another design system.

**Edit.**
- **Screens:** add (name and id), rename, move earlier or later, duplicate and delete screens.
- **Outline:** the components on the current screen as a tree. Select one, then use **Add inside** or **Add after**
  (only components that are allowed there are offered), **Move up/down**, **Indent/Outdent**, **Duplicate** and
  **Delete**. With the keyboard: arrow keys move through the tree, Right and Left expand or collapse, **Delete**
  removes the selected item (it asks first only if it contains other items) and **Alt + arrow keys** move it.
- **Properties** and **Actions** (below the outline): a form for the selected item, with required markers, character
  counters, hints and the allowed values. Problems found by the server (checked a moment after you stop typing)
  appear next to the field they belong to, in the outline (a count on the item) and in a **problems** list with a
  **Go to it** button. Actions (go to screen, open dialog, show message and so on) are limited to the events the
  component supports.
- **Document:** the title, preview width preset, wireframe default, controls bar and **web fonts**. Turning web fonts
  on makes the saved file ask Google Fonts for the named fonts each time it is viewed (a network request); it is off
  by default and the in-app preview does not make that request.
- **JSON:** a read-only view of the spec with **Copy JSON**, and **Import JSON**: paste a spec, **Check JSON**, and
  only if it is valid can you choose **Replace the current prototype**.

**Preview.** The preview updates a moment after each change and stores nothing. It runs inside a locked-down frame
(scripts only; it cannot reach your workspace or its data), so buttons, dialogs, tabs and tables work. Choose
Desktop, Tablet or Phone width. Preview notes list things such as theme values that were mapped onto the scale. There
is no "open in new tab", because that would remove the lock. **Download HTML** saves the file (the saved version for
a kept, unchanged prototype; otherwise the current edits). **Download Word** is shown but disabled until the next part.

**Keep or Discard.** A new prototype is stored only when you choose **Keep** (give it a name). **Discard** leaves
without storing anything. A kept prototype shows **Save changes** and a "Unsaved changes" marker; the browser asks
before you close the tab, and the editor asks before you follow a link inside the workspace, while there are
unsaved changes. A prototype that uses a design system can be switched to another one, but not back to the built-in
defaults.

Colours in a document are always roles from the design system (primary, danger and so on), never typed values,
so changing the design system restyles every document.

### Pictures, Word, AI drafts and feedback pins in prototypes

These are all in the Prototype builder. Nothing is saved until you choose **Keep** (or **Save changes** on a kept prototype).

- **Pictures.** Select an **Image** component, then under Properties choose **Choose a picture** (or drop a file onto the
  box). PNG, JPEG, WebP, GIF (first frame) or BMP, up to 10 MB. The app checks it, removes hidden metadata, shrinks it to at
  most 1,600 pixels and stores its own copy (at most 2 MB); you then see a thumbnail, its size and its file size. Fill in
  **Alt text** (what the picture shows) or switch on **Decorative**; the editor reminds you if both are empty. **Replace**
  uploads another picture. **Remove** only takes the picture off this component; a separate **Delete the picture file**
  appears afterwards, and it refuses (with an explanation) while the saved prototype still uses the picture. A prototype can
  use up to 20 pictures and 8 MB in total; errors are shown on the component or at the top. Pictures stay in your local
  database. A picture from a prototype you discarded stays for 24 hours; **Tidy unused pictures** (at the bottom of the
  start page) removes those older than 24 hours now and tells you how many and how much space it freed.
- **Page setup for Word.** Under **Document**: Word page size (A4 or Letter), orientation and margins. They apply to the Word
  download only, not to the preview or the HTML file.
- **Word download.** Under the preview, choose **Editable charts** (real Word charts you can edit; the default) or
  **Pictures**, tick **Include export notes** if you want a final notes section, then **Download Word**. A kept prototype
  without unsaved edits is made from the saved copy; otherwise from what is in the editor (nothing is stored). Afterwards the
  app says how many things appear in a fixed form in Word (hover, tabs, sorting, form checks and similar) and **See what
  changes in Word** lists each one by component, plus any warnings. Opening the file in Microsoft Word has not been checked
  by the app, so look it over before sharing it.
- **Draft layout with AI.** On the start page, or in the editor under **Details > AI**, describe what you want (up to 4,000
  characters), choose a design system and screen size, and decide whether the full design-system text is included (off by
  default: only a summary is sent). The dialog names the AI service before anything is sent, and says plainly when it is not
  on this computer, so the text leaves it. In Copy and paste mode you are shown a prompt to copy into a chat tool and a box
  to paste its reply into. The result opens in the editor marked **AI draft — awaiting review**, with what the AI says it
  assumed (those components carry an "assumed" marker) and any warnings; it is not saved until you choose Keep. In the editor
  the draft is first shown as a proposal you can use or discard, and **Undo draft** restores your previous layout once. If
  the AI's layout is invalid, the first ten problems are listed with **Try again**; a busy service says to wait a minute.
- **Revise with AI.** Under **Details > AI**, write notes and/or import feedback pins, then **Revise with AI**. You get a
  summary (added, removed, changed, and the first changes), then **Use this revision** or **Discard**. **Undo revision**
  restores the previous layout once. Nothing is saved until you Keep or Save changes.
- **Feedback pins.** In the preview open **Prototype controls > Feedback**, click an element (or tab to it and press Enter)
  and write a comment of up to 500 characters; a numbered marker appears. Edit or delete pins, then **Copy feedback**. While
  Feedback is on, clicks add pins instead of using the prototype. Pins stay in that browser tab only, so copy them before you
  leave. Paste what you copied into **Import feedback pins** under Details > AI; invalid text is refused and each pin can be
  removed before you send.

## 14c. Project standards (review, preview, apply and undo)

**Project standards** (Knowledge group) reviews a project and shows what a coding agent would be given to bring it up to a
common standard. Reviewing and previewing **only read**; the project is changed only when you choose **Apply**, and **Undo** reverses it.

1. **Choose a project to review**: a project with a connected codebase folder, a registered folder, or a finished local
   analysis (its stored review is reused). Tick the **agent targets** (Claude Code, other agents) and choose **Run review**.
   A fresh review can take up to a minute for a large project.
2. Read the **detected stack** (language, framework, test runner, package manager, lint and format tools) and the
   **conventions the project already has**. Existing conventions are kept; recommendations are made only for gaps.
3. **Recommendations** are listed in the order the plan would run them: owner actions, protect behaviour first (tests),
   tooling and hygiene, then restructuring. Each shows effort (small, medium, large), risk (low, medium, high), the review
   rules behind it and the step it adds to the plan. Cheap hygiene items are ticked by default; restructuring is not. An
   **owner action** (for example rotating a leaked secret) is advice only: the plan tells the agent not to do it. Tick or
   untick as you like.
4. Choose the **standards folder name** (default `engineering-standards`; it must not already exist in the project) and, if you
   want them, the optional **pointer files** `CLAUDE.md` and `AGENTS.md` for the project root. A pointer file is offered only
   when it is absent; one that exists is never changed.
5. **Preview files** shows every file with its full text and SHA-256: `README.md`, `AGENT_INSTRUCTIONS.md`, `adoption-plan.md`,
   `target-structure.md`, `code-hygiene.md`, `collaboration.md`, `review-baseline.json` (locations and rule ids only),
   `check_standards.py` and `manifest.json`. If you change any choice afterwards, the preview is marked **stale** and Apply is
   disabled until you preview again.
6. **Apply** states what will happen: one new folder inside the project, the number of files, the pointer files added only if
   absent, no existing file changed, git not touched, and undo available. Tick **I have reviewed these files and want them
   written to (folder)**, then choose **Apply**. If the server refuses (the name already exists, the preview expired or the
   project folder is unsafe) a plain message says so, nothing is written, and you preview again or choose another name.
7. After a successful apply you see the files written (path, size, short SHA-256), anything skipped and why (for example a
   pointer file that appeared in the meantime), and **the sentence to give your agent**, with a **Copy** button. **Nothing is
   committed**: review the new files and commit them yourself.
8. **Undo a standards folder** (same project and folder name, with its own confirmation tick) removes only the files listed in
   the folder's `manifest.json` that are still exactly as written. Files you edited, files not in the manifest and links are
   **kept** and listed with the reason; files already gone are listed as missing. The folder is removed only if it ends up
   empty. If the folder or its manifest is missing or damaged, Undo refuses and removes nothing. Undo does not touch git and
   cannot restore a file you edited or deleted.

## 14d. AI governance reference library

**AI governance** (Knowledge group) is a read-only library of short summaries of chapters from a public AI governance playbook
(by cyberdudeuk, CC BY 4.0). The summaries are written in our own words; each has a **Use it here** note about this workspace.
It is not official guidance, and its scoring bands come from a UK public-sector playbook, not a standard for your organisation.

1. **Find an entry:** type words in **Search** (every word must appear), choose a **Group** or **Level**, or use **Clear filters**.
   The counter says, for example, "3 of 15 entries".
2. **Read it:** open an entry, or use **Expand all** and **Collapse all**. The **Contents** list jumps to an entry and opens it.
   Entries marked **Illustrative** or **Playbook grade: Proposed** say so in words.
3. **Display options** (Theme: Default or High contrast; Density: Standard or Comfortable) change only the AI governance pages and
   are remembered in this browser. High contrast uses black on white with a thicker focus ring.
4. **Credits and licences** lists the source, licences, what was and was not adopted, and how the owner updates the library.

Nothing is fetched while you read; the text is stored in the app. The playbook's font (Figtree) is not used yet.

## 14e. AI use register

**AI governance > AI use register** (`/ai-governance/register`) is where you record each AI use (for example "Claude Code on project X") and decide how closely it should be overseen. It is **advisory**: it records your judgements and enforces nothing in the AI features it describes. The tier bands come from a UK public-sector playbook; they are a starting point, not a standard for your organisation.

1. **Add an AI use:** choose **New AI use**, or **Start from a workspace template** to see drafts for this workspace's own AI features. A template is **not saved** until you choose **Keep**; it arrives unscored, so no tier is assumed.
2. **Score it:** open the AI use. Choose a **capability class** (the help text explains each) and an **autonomy level** (six levels, each with the named human role; the scale is this workspace's own, inspired by the playbook). Then score each of the ten **dimensions** from 1 to 5: the guide for the selected score is shown. For each, pick an **evidence label** and write a **reason**. The counter says, for example, "6 of 10 dimensions scored".
3. **Read the result:** the total and tier appear only when all ten are scored; until then it says "Incomplete: N to score". The result lists what drives the score (highest first), the **required controls and review** for that tier, and how many scores have **weak evidence** (labelled Unresolved or with no reason). Tiers are shown as an icon and words, never colour alone: Low (10 to 20), Moderate (21 to 30), High (31 to 40), Very high (41 to 50).
4. **Guardrails and override controls** are checklists ("3 of 7 in place"). Tick what is genuinely in place.
5. **Save assessment** to keep your changes. Until you save, the page says "Unsaved changes" and the browser warns before you leave. Links beside capability class, criticality and autonomy open the matching reference library entry.
6. **Record a decision** (Approve, Approve with conditions, Pilot, Restrict, Extend or Stop) with a reason; conditions are required for Approve with conditions and Restrict; the review date must be after the decision date. Each decision keeps the tier and score at that moment. The history is **permanent: decisions are never edited or deleted**. Until all ten dimensions are scored, only Pilot or Stop can be recorded. Decisions record the saved assessment, so save first.
7. **Summary strip** on the register: counts by tier (including Incomplete), AI uses without a decision, overdue reviews and weak-evidence totals.
8. **Delete AI use** asks for confirmation and states that its decision history is deleted too. This cannot be undone.

**Evidence from a repository review.** On an AI use, the **Repository review evidence** panel works only when the use is linked to a repository analysis that has a finished review. If it is not linked, the panel says so and offers a list of analyses to link (save your changes first). When linked, it shows suggestions grouped by scoring dimension. Each one says whether it raises concern or is informational (in words and with an icon), the rule ids with counts and up to five file paths ("and N more" for the rest). **Verified fact (rule-based)** means the review's rules found it in the repository files; it is not a judgement and not an AI opinion. **Suggestions only: no score is changed.** Nothing is scored automatically. Tick the suggestions you agree with and choose **Add selected as evidence**: the text is appended to that dimension's reason on the saved assessment (the button is disabled while you have unsaved changes), and the label changes to Verified fact only where it was Unresolved. The result lists what was added and what was skipped: a dimension you have not scored yet (score it and save first), evidence already added, no room left in the reason, and a warning if text was shortened. If the review is older than your last change to the AI use, the panel says so. Run the repository review again if the review is not ready or has no agent setup section.

**Downloads.** **Download assessment** (on an AI use) and **Download register summary** (on the register) produce a document in Word (default), Markdown, PDF or PowerPoint. The text is generated by rules from what is saved; it is not reviewed by AI, and unsaved changes are not included. Check the file in your own software before sharing it: this app has not opened it in Microsoft Word.

Do not paste prompts, code or secrets into the description or reasons.

## 15. Administration

**Administration** shows health, database version and size, record counts, backup commands and
the projects folder.

## Coming later

See the roadmap for what comes next.
