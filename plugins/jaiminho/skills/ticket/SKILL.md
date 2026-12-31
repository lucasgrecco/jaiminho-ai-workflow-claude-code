---
name: ticket
description: Create the jaiminho ticket file <plans dir>/<KEY>/<KEY>.md from the bundled template, asking only for what is missing. Run as /jaiminho:ticket [KEY or tracker URL] [comments].
argument-hint: "[KEY or tracker URL] [comments]"
disable-model-invocation: true
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/**)
  - Bash(git branch --show-current)
  - Bash(date +%F)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/plans-dir.sh:*)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/exclude-plans-dir.sh:*)
  - Edit(//**/.ai_plans/**)
  - Edit(//**/.ai_plan/**)
---

# jaiminho ticket

Creates one ticket file. It never overwrites an existing ticket, never renames a plans
directory, and never changes files tracked by the project.

Arguments: `$ARGUMENTS`

## 1. Attended or unattended

The session is **attended** when the `AskUserQuestion` tool is in your tool list. Otherwise
it is **unattended**: do not ask, use the default named in each step, and record each
question you could not ask in the ticket's `## Pending questions` table (question, default
in use, today's date). A question that got no answer (the call returned nothing, was
dismissed or failed) is handled the same way: from then on the session is unattended. Never
invent an answer the user did not give.

## 2. Key and comments

- A tracker URL: the key is the first token in it that matches `[A-Z][A-Z0-9]+-[0-9]+`
  (for example `browse/ABC-123` or `selectedIssue=ABC-123`). Keep the URL exactly as given,
  query string included, as `tracker_url`. A GitHub issue URL (`.../<repo>/issues/<n>`)
  has no such token: its key is `<REPO>-<n>`, the repository name in upper case with every
  character other than `A-Z` and `0-9` removed.
- A key: accept `PROJ-123`, and `NT-<slug>` for work without a ticket.
- No argument: look for a key in `git branch --show-current`. Attended: ask the user to
  confirm it or type another. Unattended: use the branch key and record it as assumed. No
  key anywhere: stop and say that a key is required.
- **Valid key.** The key must match `^[A-Z][A-Z0-9]+-[A-Za-z0-9][A-Za-z0-9-]*$`. Anything
  else (lower case, spaces, `/`, `..`, an empty slug) stops here, before any file is written,
  with the reason: a key looks like `ABC-123` or `NT-<slug>`.
- Any text after the key or URL is the user's comment. Keep it verbatim.

## 3. Where the file goes

Run each command on its own, not chained with `;` or `&&`.

1. **Plans dir.** Run `bash ${CLAUDE_PLUGIN_ROOT}/bin/plans-dir.sh` on its own (no `cd`, no
   chaining). It prints `key=value` lines: `root`, `main`, `linked`, `main_known`,
   `plans_dir`, `name`, `checkout`, `exists`, `adapter`, `shadowed`. Its rule, the same for every jaiminho skill,
   the doctor and the hook: MAIN is the parent of the git common dir when that ends in
   `/.git`, otherwise the top level of the current checkout (ROOT). The plans dir is the
   first that exists of `MAIN/.ai_plans`, `MAIN/.ai_plan` and, only inside a linked
   worktree, `ROOT/.ai_plans`, `ROOT/.ai_plan`. When none exists (`exists=no`), it is
   `MAIN/.ai_plans`, created in MAIN. One plans dir serves every worktree of the repository.
   Use the printed paths; never rename a plans dir and never create one anywhere else. If
   the script exits non-zero, stop and report its line. Look inside the plans dir with the
   Glob and Read tools, not Bash `ls` or `find`: from a linked worktree it is outside the
   current checkout, and the default permission mode refuses those commands there.
2. **Tracked plans dir.** Run, on its own, with the `checkout` and `name` values printed above:
   `bash ${CLAUDE_PLUGIN_ROOT}/bin/exclude-plans-dir.sh --check <checkout> <name>`. It changes
   nothing. A `TRACKED` line (exit 3) means the team repository tracks the plans dir: stop
   here, before writing anything, and report that line verbatim; it carries the fix. Any other
   non-zero exit: stop and report its line.
3. Read the adapter, the printed `adapter` path, if it exists. Use its `layout`, its
   Sites and URLs table and its Tracker table. Without an adapter: layout `flat`, no site
   list, and say in the final report that `/jaiminho:onboard` has not run yet.
4. The ticket folder is `<plans_dir>/<KEY>/` for layout `flat` and
   `<plans_dir>/TODO/<KEY>/` for layout `board`.
5. If a ticket file for this key already exists (flat: `<plans_dir>/<KEY>/<KEY>.md`; board:
   `<KEY>.md` in a folder named `<KEY>` or `<digits>-<KEY>` under `TODO/`, `IN-PROGRESS/`
   or `DONE/`), do not write anything. Report its path and stop, and say that a ticket that
   came back runs again, as a new round, with `/jaiminho:workflow <KEY> reopened: <what came back>`. If such a
   folder exists
   without `<KEY>.md` (documents written before the ticket file), it is the ticket folder:
   write the ticket file into it, and touch nothing else in it.

## 4. Title from the tracker

If this session has a tool that reads an issue from the project's tracker (an MCP tool
that gets an issue by key, or the `gh` CLI for GitHub issues), fetch the issue: title,
canonical URL. Use the tracker named in the adapter when there is one. If no such tool
exists, or the call fails or is denied, say which in the final report and continue.

`tracker_url`: the URL from the argument, else the URL the tool returned, else the
adapter's tracker base URL joined with the key in that tracker's issue URL form, else
`none`.

## 5. Ask only for what is missing

Collect everything that is still missing in one `AskUserQuestion` call:

- **Title**, only if the tracker did not give one. Unattended default: the key.
- **Site**, only if the adapter lists more than one site in scope. Options: the adapter's
  sites, plus `n/a`. One site in scope: use it without asking. No adapter or no sites:
  `n/a`. Unattended default: `n/a`.
- **User comments**, only if the arguments had none. Offer `None` as an option.
  Unattended default: none.

## 6. Keep the plans dir out of git, then write the file

First run this exact command, on its own, with the `checkout` and `name` values that
`plans-dir.sh` printed in section 3:

`bash ${CLAUDE_PLUGIN_ROOT}/bin/exclude-plans-dir.sh <checkout> <name>`

It prints one line. `TRACKED` (exit 3): the team repository tracks its plans dir; nothing
changed; stop without writing and report the line verbatim. `IGNORED`: the project's ignore
rules already cover it, nothing changed. `ADDED`: it appended `/<plans dir name>/` to the
repository's `info/exclude` (the shared one, also inside a linked worktree) and shows the rule
that now matches. Any other non-zero exit: stop and report it. Do not edit `.gitignore` or
`info/exclude` any other way. Quote the line in the final report.

Then read `${CLAUDE_PLUGIN_ROOT}/templates/ticket.md` and write `<ticket folder>/<KEY>.md` from it:

- Front matter: `ticket`, `title`, `tracker_url`, `site`, `created` (from `date +%F`),
  `status: todo`, `round: 1`, and `size`, `size_reason`, `size_set_by` left empty (the workflow sets
  them).
- Heading `# <KEY>: <title>`.
- Source of truth: the tracker URL, plus any design URL, path or file the user named.
  Remove the placeholder line when there is nothing to add.
- Tools for this ticket and Overrides: leave the comments in place, add only what the user
  stated.
- User comments: the user's text verbatim, under the comment line.
- Pending questions: one row per question from section 1, or leave the table empty.

## 7. Report

Reply in at most five lines, in the user's language: the path written, the title source
(tracker or user or key), the site, what the exclude command printed, and the number of
pending questions. End with the next command: `/jaiminho:workflow <KEY>`. When the ticket has
no requirement text (no tracker text and no User comments), say so: the workflow stops before
step 1 until one is added.

When `/jaiminho:workflow` follows this procedure inline, it skips this report and continues
with its own steps; when this procedure stops, the workflow stops with the same line.
