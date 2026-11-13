---
name: onboard
description: Create or refresh the jaiminho project adapter (<plans dir>/PROJECT.md) for the current repository - detect the stack, prove the read-only verification commands, ask what cannot be detected, write the adapter and lint it. Use when the user runs /jaiminho:onboard or asks to onboard a project to jaiminho.
argument-hint: "[--dry-run <dir>] [--unattended]"
# The leading "/" makes the Read rule absolute: it expands to "//<plugin root>/**".
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/**)
  - Bash(git branch --show-current)
  - Bash(date +%F)
  - Bash(printenv CLAUDE_CONFIG_DIR)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/plans-dir.sh:*)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/exclude-plans-dir.sh:*)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/doctor.sh:*)
  - Bash(python3 ${CLAUDE_PLUGIN_ROOT}/bin/adapter-lint.py *)
  - Edit(//**/.ai_plans/**)
  - Edit(//**/.ai_plan/**)
---

# jaiminho onboard

Arguments: `$ARGUMENTS`

You write one file, the project adapter, from the template
`${CLAUDE_PLUGIN_ROOT}/templates/PROJECT.md`, in four passes: detect, prove, ask, write. Then you
lint it. Stack knowledge lives in stack packs: `${CLAUDE_PLUGIN_ROOT}/stacks/<id>.md`, with
`${CLAUDE_PLUGIN_ROOT}/stacks/_generic.md` for any stack no pack describes.

Options:

- `--dry-run <dir>`: write the adapter to `<dir>/PROJECT.md` instead of the project, and change
  nothing in the project (no plans dir, no `info/exclude` entry). `<dir>` must resolve outside both
  `root` and `main` of pass 0 (`realpath -m <dir>`); if it does not, stop and say so.
- `--unattended`: do not ask; see pass 3. A session without the AskUserQuestion tool (every
  `claude -p` session) is unattended too.

## Safety rules (binding in every pass)

The project, its containers and its databases are read-only for you.

1. Run only commands this skill or the chosen pack lists as read-only, exactly as written, one
   command per tool call (no `;`, `&&`, loops, `cd` or `git -C`; git finds the repository from the
   working directory). A pipe is allowed only where the command is written with one here. Never
   redirect output to a file and never print `$?` yourself: a command whose result proves a row
   runs through `probe` (pass 2), which captures the output and prints the exit status.
2. Never start, stop, restart or rebuild containers or services. Never import or export
   configuration or databases. Never clear caches. Never install dependencies, build, format,
   fix, deploy, sync, seed or migrate. Run a test command only as pass 2 allows it (the pack
   marks it as writing only to git-ignored paths, and its environment is up). Never push, commit, create branches or change git
   config. Never call a tool that creates, edits, transitions, comments, deletes or posts.
3. Never write inside the project, except the adapter itself, the one `info/exclude` line of
   pass 4 (run before the first probe of pass 2), the probe captures in `<plans dir>/.probes/`,
   and the git-ignored files a test command of pass 2 writes; none of them in dry-run mode
   (dry-run runs no test command and keeps its captures in the dry-run directory). Never edit the project's settings (`.mcp.json`,
   `.claude/settings*.json`), not even to fix a problem you record.
4. When you are unsure whether a command writes or changes state, do not run it: record it
   `not-run` with the reason. If the local environment is down, say so and leave it down.
5. If a command is denied by the permission system, do not retry it another way: record `not-run`
   with `denied by permissions`.
6. If a command is not in a pack and you judge it read-only (for example `ls`, `find` without
   `-exec` or `-delete`, `git log`), you may run it; say why in Notes when it proves a row. A grep
   you compose follows the grep rule of "Secrets" like every grep written here.

## Secrets

**Read-only probes never open files that hold credentials.** No Read, cat, grep, jq, sed, head,
tail or any other command opens: `.env`, `.env.*` other than the templates named below, `*.env`
(`docksal.env`, `docksal-local.env`, `secrets.env` included), `settings*.php`, `.mcp.json`, `.claude.json`, `.credentials.json`,
`.claude/settings.local.json`, `auth.json`, `.npmrc`, `.netrc`, private keys, database dumps
(`*.sql`, `*.sql.gz`), or a config file that stores a credential (for example Drupal Shield's
`shield.settings.yml`). Environment templates (`.env.example`, `.env.sample`, `.env.dist`,
`.env.template`) hold no values: Read them with the Read tool. What you would look for in the
other files comes from elsewhere:

- Project MCP server names, their scope and the file that defines them: the `mcp_servers` lists
  of the doctor JSON (pass 1, step 7). The doctor reads those files and prints names only.
- Environment variable names: the templates; otherwise `unknown`.
- Where a credential lives: the file path (found with `find`) and the key names the tool or
  module documents, never read from the file.

**grep rule.** A single known file is read with the Read tool, not searched with grep. A grep
that opens files (a search across a tree) carries, in this order: the `--include` list of the
probe (`--include='*.md'`, `--include='*.yml' --include='*.yaml'`, `--include='*.php'`,
`--include='*.json'`, as written in the command), then this exclude list, written in full:

```
--exclude-dir=worktrees --exclude-dir=node_modules --exclude-dir=vendor --exclude-dir=.git --exclude='.env' --exclude='.env.*' --exclude='*.env' --exclude='settings*.php' --exclude='.mcp.json' --exclude='.claude.json' --exclude='.credentials.json'
```

The excludes come after the includes because GNU grep applies the last matching option, so
`settings.local.php` stays out of an `--include='*.php'` search and `.mcp.json` out of an
`--include='*.json'` one. Every grep in this skill and in the packs is written this way; write
any grep you compose the same way. A grep that reads only a pipe (after `|`) opens no file and
takes no lists.

The adapter never contains a secret, a one-time login link, or a value read from those files. For
access, write where the credential lives (file and key names, a vault, a person), never the value.

## Pass 0: locate

**Plans dir.** Run `bash ${CLAUDE_PLUGIN_ROOT}/bin/plans-dir.sh` on its own (no `cd`, no
chaining). It prints `key=value` lines: `root`, `main`, `linked`, `main_known`, `plans_dir`,
`name`, `checkout`, `exists`, `adapter`, `shadowed`. Its rule, the same for every jaiminho skill,
the doctor and the hook: MAIN is the parent of the git common dir when that ends in
`/.git`, otherwise the top level of the current checkout (ROOT). The plans dir is the
first that exists of `MAIN/.ai_plans`, `MAIN/.ai_plan` and, only inside a linked
worktree, `ROOT/.ai_plans`, `ROOT/.ai_plan`. When none exists (`exists=no`), it is
`MAIN/.ai_plans`, created in MAIN. One plans dir serves every worktree of the repository.
Use the printed paths; never rename a plans dir and never create one anywhere else. If
the script exits non-zero, stop and report its line. Look inside the plans dir with the
Glob and Read tools, not Bash `ls` or `find`: from a linked worktree it is outside the
current checkout, and the default permission mode refuses those commands there.

**Tracked plans dir.** Run, on its own, with the printed `checkout` and `name`:

```
bash ${CLAUDE_PLUGIN_ROOT}/bin/exclude-plans-dir.sh --check <checkout> <name>
```

It changes nothing. `TRACKED` (exit 3): the team repository tracks the plans dir. Stop here,
before any other pass and before writing anything (dry-run included), and report that line
verbatim: it carries the fix, the same text the doctor shows. Any other non-zero exit: stop
and report its line. `IGNORED` or `NOT-IGNORED`: go on.

Then run these, each in its own call:

```
git branch --show-current
date +%F
printenv CLAUDE_CONFIG_DIR
```

- **Repository root** = `main`, the main checkout, written as that absolute path. The adapter serves
  every worktree of the repository. Detection reads the files of the current checkout (`root`);
  when `linked=yes`, say in the report that onboarding ran from a linked worktree.
- **Project name** (front matter `project`) = the directory name of `main`.
- **Today** = the `date +%F` output. Use it for every date you write.
- **Profile**: `CLAUDE_CONFIG_DIR` unset or `$HOME/.claude` = `work`; ending in `/.claude_personal`
  = `personal`; anything else = unknown (leave every Tools row as it is and add a pending question).
- **Plans dir** = `plans_dir`, front matter `plans_dir` = `name`. An existing `.ai_plan` is kept.
  Worktree-local plans dirs that the main one shadows, in any worktree of the repository, are
  recorded from the doctor JSON (pass 1, step 7).
- **Layout**: `board` when the plans dir holds a `TODO/`, `IN-PROGRESS/` or `DONE/` directory,
  else `flat`.
- **Mode**: if the `adapter` file exists, Read it. With `schema: 1` front matter it is an
  adapter: refresh mode. Without it, it is someone else's file: stop and report; never overwrite it.
  In dry-run mode with no project adapter, an adapter already at `<dir>/PROJECT.md` is the base for
  a refresh preview.

## Pass 1: detect (no questions, no execution beyond reads)

1. **Pick the stack pack.** Glob `${CLAUDE_PLUGIN_ROOT}/stacks/*.md`. Read the "Detection" section
   of each pack other than `_generic.md` (shipped: `drupal-docksal.md`). The first pack whose
   required signals all hold is the pack; otherwise Read `_generic.md`. Read the chosen pack in full
   and follow it for the rest of the run. Front matter `stack` = the pack id (`generic` for
   `_generic.md`).
2. **Project rows**, from git and files (one command per call):
   ```
   git symbolic-ref --short refs/remotes/origin/HEAD
   git for-each-ref --count=200 --sort=-committerdate '--format=%(refname:short)' refs/heads refs/remotes
   git log -n 40 --no-merges --format=%s
   git log -n 15 --merges --format=%s
   git remote
   ```
   - Default branch: `origin/HEAD`; else the branch the docs name as the main branch; else `main`
     or `master`, whichever exists.
   - Branch naming and commit convention: the pattern most branches and subjects follow, with one
     real example each. A documented rule (CLAUDE.md, CONTRIBUTING) wins over the pattern; cite it.
   - PR target and tool: `.github/` plus `gh repo view --json nameWithOwner,url,defaultBranchRef`
     (GitHub, `gh`); `.gitlab-ci.yml` (GitLab merge request); merge subjects
     (`Merge pull request #N from ...`). Never print a remote URL (it can carry credentials).
   - AI configuration: CLAUDE.md, AGENTS.md, GEMINI.md, `.claude/` (list skills, agents and
     commands by name; `.claude/worktrees/` holds other checkouts, not configuration), project MCP
     server names (entries with scope `project` in the doctor JSON `mcp_servers` of step 7, with
     the file that defines each; never open `.mcp.json`), `.cursor/`, `.windsurfrules`,
     `.github/copilot-instructions.md`, `.specify/`, `.taskmaster/`, `.beads/`.
3. **Tracker and design links**: keys matching `[A-Z][A-Z0-9]+-[0-9]+` in branch names, commit
   subjects and the plans dir folder names (Glob); a no-ticket marker such as `NT`; the tracker
   host and the design files from links in the Markdown files of the current checkout (one
   command per call; no output means no match):
   ```
   grep -rhoEs '[a-z0-9-]+\.atlassian\.net/browse/[A-Z][A-Z0-9]+-[0-9]+|linear\.app/[a-z0-9-]+/issue/[A-Z][A-Z0-9]+-[0-9]+|github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/[0-9]+' --include='*.md' --exclude-dir=worktrees --exclude-dir=node_modules --exclude-dir=vendor --exclude-dir=.git --exclude='.env' --exclude='.env.*' --exclude='*.env' --exclude='settings*.php' --exclude='.mcp.json' --exclude='.claude.json' --exclude='.credentials.json' . | sort | uniq -c | sort -rn | head -n 20
   grep -rnoEs 'figma\.com/(file|design|proto|board)/[A-Za-z0-9]+' --include='*.md' --exclude-dir=worktrees --exclude-dir=node_modules --exclude-dir=vendor --exclude-dir=.git --exclude='.env' --exclude='.env.*' --exclude='*.env' --exclude='settings*.php' --exclude='.mcp.json' --exclude='.claude.json' --exclude='.credentials.json' . | head -n 20
   ```
   A link in a skill or agent example (`.claude/skills/`, `abc123`-like ids) is not the project's.
4. **Stack facts**: everything the pack's detect section lists (sites, URLs, hosting, test and lint
   tooling, access, design paths).
5. **Documented commands**: collect every command in CLAUDE.md, AGENTS.md, README*, `docs/*.md`
   code blocks, and the manifest scripts. Check each against the files it needs (pack section
   "Documented but broken"). Each one that cannot run is a Known gap: `- <today>: \`<command>\` is
   documented in <file>:<line> but <what is missing>.`
6. **Tools** for the current profile, from the tool names visible in this session (your tool list).
   Do not call a tool to find out.
   - Browser automation: tools named like `mcp__<server>__browser_navigate` (Playwright and similar),
     `mcp__claude-in-chrome__*`, `mcp__Claude_Browser__*`.
   - Tracker: Jira, Atlassian, Linear or GitHub-issue tools, e.g. `mcp__<server>__getJiraIssue`.
   - Design: Figma or similar, e.g. `mcp__<server>__get_figma_data`, `get_design_context`.
   Provider = the tool prefix and where it comes from: `mcp__plugin_<plugin>_<server>__` is a
   plugin, `mcp__claude_ai_<name>__` a claude.ai connector, a prefix whose server has scope
   `project` in the doctor JSON of step 7 is the project (name the file it lists), one with scope
   `local` is local configuration, anything else is user configuration. Several providers:
   list them separated by `;`. None visible: `none`. Source `detected`, Checked today. The rows
   of the other profile stay as they are (`unknown` / `unknown` / `-` in a new adapter). Rows
   that say `not used` with Source `user` are the user's answer to the profile question (pass 3):
   keep them, for the current profile too, and say in the report that this profile is marked
   not used. A row becomes `proven` only in pass 2.
7. **Duplicate providers**, reported, never changed. Run once:
   ```
   bash ${CLAUDE_PLUGIN_ROOT}/bin/doctor.sh --in-session --json
   ```
   It is read-only and prints JSON. For each entry of `checks` whose `id` ends in `.duplicate`
   (`capability.browser.duplicate` is Browser automation, `capability.design.duplicate` Design,
   `capability.tracker.duplicate` Tracker), add a Known gap:
   `- <today>: <Capability> has two providers in the <profile> profile: <message>. Fix, not applied: <fix> (/jaiminho:doctor, <id>).`
   Copy `message` and `fix` as printed. Do not apply the fix and do not edit any settings file:
   the user decides. For each entry with `id` `plans.shadowed` (the doctor checks every worktree
   of the repository), add a Known gap:
   `- <today>: <message>. Fix, not applied: <fix> (/jaiminho:doctor, plans.shadowed).`
   The `mcp_servers` lists of the same JSON give the project server names of step 2. If the
   command fails or prints no JSON, add nothing and say so in the report.

## Pass 2: prove (read-only execution)

Run the pack's "Commands to try" in its order, each candidate once, and the driver checks below.
Record every candidate verification command in Run and verify, including the ones you do not run.

**One probe per command.** Every command whose result proves or fails a row (Run and verify,
Sites and URLs) runs through the plugin's probe script, one probe per tool call. In this skill and
in the packs, `probe <label> -- <command>` stands for:

```
bash ${CLAUDE_PLUGIN_ROOT}/bin/probe.sh <label> -- <command>
```

Write the command after `--` exactly as the pack lists it, as separate words; a command with a
pipe is one single-quoted argument. The Command cell of the row holds that command without the
`probe <label> --` wrapper. The script runs it with `bash -o pipefail -c`, keeps the full
output in `<plans dir>/.probes/<time>-<label>.log` (inside the git-ignored plans dir; never in the
system temp dir), and prints `output:`, `exit:`, `duration:` and the last 15 lines. Its exit
status is the command's. The `exit:` line is the exit status you record: never infer one from
the output text. A non-zero exit is a result to record, not a reason to retry another way. A
line starting `probe: REFUSED` means nothing ran: record the row `not-run` with that line.

Before the first probe, unless this is a dry run, run the exclude command of pass 4 ("Where to
write") now, once: the captures live in the plans dir, which must be ignored first. probe.sh
refuses to run while it is not. Dry run: add `--out <dir>` (the dry-run directory) before the label; captures go to
`<dir>/.probes/` and nothing is written in the project.

**Test commands.** A test command runs once, here, when all of these hold; otherwise it is
`not-run` with the reason (`environment down`, `writes <path>, which git does not ignore`,
`the pack does not list what it writes`, `dry-run`):

1. Not a dry run, and the project's own configuration names the runner (a manifest script,
   a config file, a CI step).
2. The pack lists the command under "Test commands that may run", with the paths it writes.
3. Its precondition holds (the environment it needs is up, for example the containers).
4. Each path it writes is ignored: `git check-ignore -q <path>` exits 0 for every one, run
   one per call. A path that is not ignored: `not-run`, `writes <path>, which git does not ignore`.

Before it, run `git status --porcelain --ignored` and keep the output; after it, run the same
and compare (the plans dir, where the probe captures go, is already listed as ignored). Notes:
the result (`exit 0, 42 tests`) and every path that appeared
(`created .phpunit.result.cache, ignored`). A new path that `git status --porcelain` shows
(not ignored): Status `failing`, Notes `wrote <path> outside the ignored paths`, a Known gap,
and leave the file for the user; never delete or revert anything in the project.

- Status `proven`, Source `proven`, Checked today: it ran and did its job. Notes: the exit status
  that probe printed, the observed result in a few words and the capture file name
  (`exit 0; HTTP 200; .probes/<file>`, `exit 0; 3 containers Up`, `exit 1; 12 errors in 3 files`).
- Status `failing`, Checked today, Source where the command came from (`detected`, `user`):
  it ran and could not do its job. Notes: the printed exit status and what happened. Add a
  Known gap.
- Status `not-run`, Checked `-`, Source where the command came from: not executed. Notes: why
  (`environment down: no containers for <project>`, `writes the PHPUnit result cache`,
  `denied by permissions`, `cannot run: project/tests/behat.yml does not exist`).
- Sites and URLs: Source `proven` with Checked today only for a URL whose probe answered; Notes =
  the HTTP status. Otherwise keep `detected` and Checked `-`.
- Tracker read, once: if a tracker tool is visible and a ticket key appears in the current branch
  or the last commits, fetch that one issue with a read tool (a get-issue tool) of one provider.
  A provider is `proven` only after one successful call in this session. It answered: the "Read
  through (<profile> profile)" row and the Tools row are `proven`, Checked today, and name that
  one provider only (its tool prefix, or its CLI); the other providers seen stay out of the row
  (step 7 records duplicates under Known gaps). Add a changelog line:
  `- <today>: proved <Capability> (<profile> profile) through <provider>: <tool> answered for <KEY>.`
  It failed: Notes in the Tracker row, Known gap, and the Tools row stays `detected` with every
  provider seen. "Can post comments": `detected` from the tool list (a comment tool is visible or
  not); never post to find out. It is a fact about the tracker only: the workflow reads from
  trackers and never posts, comments, transitions or edits anything, whatever the row says.
  Design and browser rows stay `detected`: onboarding calls no
  design or browser tool.

## Pass 3: ask

Collect what passes 1 and 2 could not settle: the pack's "Questions that cannot be detected", then
these Workflow options, each with a default derived from the repository (a row of an older
adapter that is not in this list, such as `Max tickets in parallel`, is dropped in refresh mode,
with a changelog note; the optional rows `Trivial path` and `Largest size without asking` are
not in this list and are never dropped):

| Option | Default |
|---|---|
| Language of the plan documents | English |
| Worktree per ticket | yes when the project ships worktree tooling (a `worktree` command, a worktree setup script), else no |
| Plan review by an independent agent (step 2) | yes |
| Tracker comment draft (after step 7) | no |
| Wait for automated PR review | yes when a review bot is configured (`.coderabbit.yml`, a review workflow), else no |
| Max wait for automated PR review | 10 (whole minutes the workflow waits for the review bot once the PR is open) |
| Push and open the PR | yes (after the user approves the implementation, the workflow pushes the ticket branch and opens the PR; `no` when the push and the PR are the developer's in this project) |
| Validate on dev after deploy | yes (the ticket closes only after the merged change is checked on dev; `no` when the project has no dev environment the workflow can reach) |

"Tracker comment draft" `yes` means the workflow writes `06-tracker-comment.md`, a draft the user
pastes into the tracker; the workflow never posts it and never writes to a tracker. Say so when
you ask the question.

Ask "Push and open the PR" and "Validate on dev after deploy" as one question about the
project's flow: "After you approve the implementation, the workflow pushes the branch, opens
the PR, waits for the review bot, and after your merge validates the change on dev. Is that
this project's flow?" The workflow never merges and never deploys; say so. With "Validate on
dev after deploy" `yes` and no Sites and URLs row whose Environment is `dev`, ask for the dev
address of each site in scope and write it as a row with Source `user`; with no answer, write
a Pending questions row: the workflow asks again at step 10. Unattended: both rows `yes`,
Source `assumed`, and a Pending questions row.

Never ask about, and never write, the optional rows `Trivial path` (default `yes`) and `Largest
size without asking` (default `trivial`): absent, they mean their defaults, and a new adapter
leaves them out. In refresh mode, copy them unchanged when they exist (a `user` row, like every
`user` row, character for character).

Then the profile question, unless the Tools rows already hold the user's answer (`not used`
rows with Source `user`): "Which profiles do you use in this project? (work, personal, both)",
default `both`. Answer `both`: nothing changes. Answer `work` or `personal`: every Tools row of
the profile not chosen (also when it is the current one) becomes `not used`, Source `user`,
Checked today; the doctor then skips that profile. Unattended: write it under Pending questions with Default in use `both` and change no row.

Never ask for a secret value; ask where it lives.

**Attended** (AskUserQuestion is available and `--unattended` was not passed): at most two rounds,
at most four questions per round, most valuable first. Each question offers two to four options;
the first is the detected or default value, labelled `<value> (detected)` or `<value> (default)`.
An answer makes the row Source `user`. Anything still open after round two is handled as below.

**Unattended**: do not ask. Write each question under Pending questions (Question, Default in use,
Asked on = today), use the default in the row, Source `assumed`. Continue: nothing in onboarding
waits for an answer.

Every row left with Source `assumed`, in any table, has its question under Pending questions,
including each Workflow option.

## Pass 4: write

Read the template and fill it. Keep its section order, table headers, required rows and comments.

- Every cell has a value: `unknown`, `none` or `-` instead of blank. Escape `|` inside a cell as
  `\|`. Put commands and paths in backticks. One row per purpose in Run and verify.
- Front matter: flat `key: value` lines only. `onboarded` = today for a new adapter.
  `last_checked` = today.
- Changelog: a new adapter gets `- <today>: created by /jaiminho:onboard (<profile> profile, <stack>; <N> proven, <N> failing, <N> not-run; <N> pending questions).`,
  then the `proved` lines of pass 2.
- Known gaps: newest first, each `- <today>: <text with its source>`.

**Refresh mode** (an adapter existed):

- A row with Source `user` is copied unchanged, character for character, and its command is not
  run. This holds in every table. When detection contradicts a `user` row of a single-value
  table (Project, Tracker, Design, Workflow options, Tools), never add a second row for the same
  field: write a Known gap `- <today>: detected <value> for <field>, the user row says <value>
  (<source>).` and a Pending questions row asking the user which one holds. In the multi-row
  tables (Sites and URLs, Run and verify, Access) a detected row may be added next to it.
- A row with Status `proven` (or a URL with Source `proven`) is re-proved: run the same command
  again under the same preconditions. Still good: update Checked and Notes. Now failing: Status
  `failing`, Source `detected`, Notes `<what happened>; was proven on <old date>`, add a Known gap.
  Preconditions not met (environment down): Status `not-run`, Notes with the reason and
  `last proven <old date>`.
- Other rows are re-detected and updated when the facts changed. Drop a row only when its subject
  no longer exists (a removed site), and say so in the changelog line.
- Tools: replace only the current profile's rows; keep the other profile's rows. Rows with Source
  `user` (`not used` included) are kept in both profiles.
- Pending questions: keep the ones still open with their Asked on date; remove the ones whose rows
  are now `user`; add new ones.
- Known gaps: keep the old bullets; remove one only when this run proves it resolved, and say so in
  the changelog line.
- Front matter: keep `onboarded`, `plans_dir` and `layout`; set `last_checked` = today.
- Add one changelog line at the top (after it, the `proved` lines of pass 2), keep the old ones:
  `- <today>: refreshed by /jaiminho:onboard (<profile> profile): re-proved <N> rows (<N> proven, <N> failing, <N> not-run), <N> detected rows changed, <N> user rows kept.`

**Where to write**:

- Dry-run: Write `<dir>/PROJECT.md`. Nothing else.
- Otherwise: first keep the plans dir out of git with this exact command, on its own, with the
  `checkout` and `name` values of pass 0 (pass 2 already ran it before its first probe; run it
  here only if pass 2 ran no probe):
  ```
  bash ${CLAUDE_PLUGIN_ROOT}/bin/exclude-plans-dir.sh <checkout> <name>
  ```
  It prints one line. `TRACKED` (exit 3): the team repository tracks the plans dir; nothing
  changed; stop without writing the adapter and report the line verbatim. `IGNORED`: already
  ignored, nothing changed. `ADDED`: it appended `/<name>/` to the repository's shared
  `info/exclude`, which applies to every worktree. Anything else, or another non-zero exit: stop
  and report it. Never edit `.gitignore` or `info/exclude` any other way. Then Write the
  `adapter` path from pass 0 (in the main checkout unless a legacy worktree-local plans dir is
  in use; the Write tool creates the directory).

## Lint

```
python3 ${CLAUDE_PLUGIN_ROOT}/bin/adapter-lint.py <adapter path>
```

Exit 0: clean. Exit 1: fix each reported line in the adapter and run it again, at most three runs
in total. Exit 2 or the script is missing: report the message; do not guess a result.

## Report (chat)

Lead with the result, then at most these lines:

```
Adapter: <path> (<created | refreshed>[, dry-run])
Stack: <id>; profile: <work | personal>; plans dir: <plans_dir> (<layout>)
Run and verify: <N> proven, <N> failing, <N> not-run
Known gaps: <N>, e.g. <the most important one>
Pending questions: <N>
Exclude: <the line exclude-plans-dir.sh printed | dry-run: the --check line>
Lint: <clean | N errors left: first error>
```

When `/jaiminho:workflow` follows this procedure inline, it skips this report and continues
with its own steps.
