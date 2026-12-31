# jaiminho-ai-workflow for Claude Code

A Claude Code marketplace with two plugins that run the same ticket workflow in every project, in
one or both Claude Code profiles (`~/.claude` = work, `~/.claude_personal` = personal).

| Plugin | Installed in | Contents |
|---|---|---|
| `jaiminho` | the profiles you choose at install | Skills `/jaiminho:workflow`, `:ticket`, `:onboard`, `:doctor`, `:golden-rule`, `:pragmatic-mode`, and `drupal-expert` (third-party, unchanged upstream copy; the model starts it on Drupal work). Agents `analyst`, `implementer`, `verifier`. Two hooks: a preflight at session start, and one that shows the size of the ticket. MCP servers `playwright` (browser) and `figma` (design). |
| `jaiminho-jira` | personal only, when that profile is installed | MCP server `jira` (tracker). The work profile reads Jira through its claude.ai Atlassian connector. |

The build contract is `docs/contract.md`; the verified plugin mechanics are in `docs/plugin-mechanics.md`.

## Quick start

```bash
bin/install.sh --profile work          # or personal, or both (the default)
$EDITOR ~/.config/jaiminho/secrets.env # FIGMA_API_KEY; JIRA_* only for jaiminho-jira
```

Then, in a Claude Code session inside a project:

```
/jaiminho:doctor            # what is missing, with the fix for each item
/jaiminho:onboard           # once per repository: writes <plans dir>/PROJECT.md, asks what it cannot detect
/jaiminho:ticket ABC-123    # creates <plans dir>/ABC-123/ABC-123.md from the tracker and your comments
/jaiminho:workflow ABC-123  # runs the seven steps below, stopping at each approval gate
```

A typed `/jaiminho:workflow KEY` with no adapter or ticket file runs the onboarding and the ticket
step inline first. Re-running it resumes from the first step whose document is missing, not final,
or waiting for your answer. A ticket that came back runs again with the same command and what
came back (Reopened tickets, below). Figures from the pilot on small tickets: steps 1 to 3 take 6 to 9
minutes and about 2 to 3 dollars; onboarding a Drupal multisite takes 5 to 8 minutes and 2 to 3
dollars. A trivial ticket takes about 1.4 minutes and 0.9 to 1 dollar to its approval gate (one run
on one file, one on three), and about 40 seconds and 0.5 dollars after you approve (one run). Subagents run on Opus at xhigh effort, medium
on the trivial path; the session itself runs on your default model.

## Requirements

Claude Code 2.1.319 or later, `bash`, `python3` (standard library only), `git`, Node.js with `npx`
(tested with Node 20 and 24). The MCP servers are fetched by `npx` on first start.

## Install

```bash
bin/install.sh                      # both profiles
bin/install.sh --profile personal   # one profile
bin/install.sh --dry-run            # print what would change, change nothing
```

Per profile, the installer:

1. Adds this directory as the marketplace `jaiminho-ai-workflow` (`claude plugin marketplace add`).
2. Installs `jaiminho` at user scope, and `jaiminho-jira` in the personal profile only.
3. Sets `"outputStyle": "Concise"` in the profile's `settings.json` (skip with `--no-output-style`).
   The previous value, or its absence, is recorded so uninstall restores it exactly.
4. Creates `~/.config/jaiminho/secrets.env` from `secrets.env.example` with mode 600, if it does
   not exist. An existing file is never overwritten.

It backs up `settings.json` to `settings.json.jaiminho-backup-<timestamp>` before the first change,
records the pre-install state in `<profile>/jaiminho-install-state.json`, and prints every file it
created, modified or deleted. Re-running it changes nothing. If `settings.json` is not valid JSON,
that profile is skipped and the file is left as it is. A `settings.json` that is a symbolic link
stays a link: the installer writes the file it points at. `--dry-run` changes no file in any
profile; its `claude plugin validate` runs against a throwaway config dir.

It writes no permission rule unless you pass `--allow-skill-permission`, which adds
`Skill(jaiminho:*)` to `permissions.allow`. This is optional. Typed slash commands work in every
permission mode without it. It only lets the model start a jaiminho skill by itself in the
`default` permission mode.

Profile directories default to `~/.claude` and `~/.claude_personal`. Override them with
`JAIMINHO_PROFILE_WORK_DIR` and `JAIMINHO_PROFILE_PERSONAL_DIR`, for example to test against
throwaway directories.

## Secrets

All secrets live in one file outside every repository: `~/.config/jaiminho/secrets.env`, mode 600.

| Variable | Needed by |
|---|---|
| `FIGMA_API_KEY` | `jaiminho` figma server (both profiles) |
| `JIRA_BASE_URL`, `JIRA_USERNAME`, `JIRA_API_TOKEN` | `jaiminho-jira` (personal profile) |
| `JAIMINHO_EXTRA_PATH` (optional) | Directories, separated by `:`, to search for `npx`/`node` when a session has no login-shell `PATH` (figma and jira only, see Troubleshooting) |

The file holds `KEY=value` lines. It is parsed, not executed. Each server that needs a secret starts
through `bin/with-secrets`. The wrapper reads the file, exports only the variables that server needs,
and execs the server. A non-empty value in the file wins over an inherited one; an empty `KEY=`
line never replaces a non-empty inherited value. The wrapper needs no interactive shell, so it also
works in IDE, daemon and background sessions. It looks for `npx` and `node` in `PATH`, then in
`JAIMINHO_EXTRA_PATH`, nvm, volta, fnm, asdf, `~/.local/bin`, `/usr/local/bin` and
`/opt/homebrew/bin`. `JAIMINHO_SECRETS_FILE` points the wrapper at another file (used by tests).

If the file or a required variable is missing, the wrapper does not start the server. It starts
`bin/setup-stub.cjs` instead: a small MCP server, Node built-ins only, whose single tool
`setup_required` names the missing variables and the secrets file. The server therefore shows as
connected, Claude Code records no failed start, and the first session after you fill the file
starts the real server. Only when `node` itself cannot be found does the wrapper fail at once, with
one stderr line that names the variable.

Where each token ends up:

- **Figma** (`figma-developer-mcp@0.13.2`) reads `FIGMA_API_KEY` from its environment. The plugin
  passes `--env /dev/null`, because by default the package loads `<cwd>/.env` with override, so a
  project `.env` could replace the key. It also sets `FRAMELINK_TELEMETRY=off`, because the package
  sends usage telemetry to PostHog by default. It passes `--image-dir $HOME/.cache/jaiminho/figma`,
  so downloaded images land outside every repository; the server refuses paths outside that
  directory and creates it on the first download.
- **Jira** (`@timbreeding/jira-mcp-server@1.0.1`) only accepts its credentials as command-line
  arguments and prints its argument list to stderr on every start. `plugins/jaiminho-jira/bin/jira-launch.cjs`
  builds those arguments in memory, so the token is not in the OS process list (`/proc/<pid>/cmdline`).
  It also removes `LOG_FILE_PATH` and `DEBUG` and redacts the token from stderr.
  Remaining exposure: the token is in the server's environment (`/proc/<pid>/environ`, readable
  only by your user and root) and in its memory.

## How changes go live

Sessions read the plugin directly from this repository, not from the install cache. To ship a change,
edit the files here and start a new session, or run `/reload-plugins` in an open one. There is no
build step and no version bump. A bump, followed by `claude plugin update <plugin>@jaiminho-ai-workflow`,
only updates what `claude plugin list` shows.

## The repository path is load-bearing

The marketplace is registered by its directory path. Moving or deleting this repository breaks the
plugins in every session of both profiles, and the cache copy is not used as a fallback. To move it,
run `bin/install.sh --uninstall` first, then move it and run `bin/install.sh` from the new location.
`/jaiminho:doctor` reports a missing path as `plugin.marketplace`.

## Uninstall

```bash
bin/install.sh --uninstall            # both profiles
bin/install.sh --uninstall --profile work
```

Uninstall removes the plugins and the marketplace, then restores the previous `outputStyle` (only
if it is still `Concise`) and removes the optional permission rule. If nothing else changed in
`settings.json` since the install, the file is restored byte for byte from the backup. A
`settings.json` that did not exist before is deleted if it is now empty. The plugin cache and the
install record are deleted. The secrets file is kept: delete it by hand if you no longer need it.

## Onboarding a project

In the project, run `/jaiminho:onboard`. It detects the stack, local environment, URLs and test
commands, runs each candidate command once (non-disruptive only), asks for what it cannot detect,
and writes the adapter `.ai_plans/PROJECT.md`. The plans dir is kept out of the team repository
through `.git/info/exclude`. A project that already uses `.ai_plan/` keeps it. When the project
defines its own server for a capability the plugin also provides (two Figma or two browser
servers), onboarding records it under Known gaps with the doctor's fix; it never edits the
project's settings.

There is one plans dir per repository, in the main checkout, and it serves every linked
worktree: the adapter, the ticket folders and the exclude entry are shared. Run from a worktree,
every skill, the doctor and the hook use the main checkout's plans dir. A worktree that already
has its own plans dir keeps using it only while the main checkout has none. The rule is
implemented once, in `plugins/jaiminho/bin/plans-dir.sh`, which prints where the plans dir is:

```bash
bash plugins/jaiminho/bin/plans-dir.sh [dir]   # root, main, linked, plans_dir, name, checkout, exists, adapter, shadowed
```

Then use `/jaiminho:ticket <KEY>` to create the ticket file and `/jaiminho:workflow <KEY>` to run it.
`python3 bin/adapter-lint.py <path>` checks an adapter by hand (a shim for
`plugins/jaiminho/bin/adapter-lint.py`; exit 0 clean, 1 errors, 2 usage). It also fails when the
front matter `plans_dir` differs from the name of the directory the adapter sits in, for example
after `.ai_plan` was renamed to `.ai_plans`; the fix is to set `plans_dir` to that name.

Onboarding proves each verification command once through `plugins/jaiminho/bin/probe.sh
<label> -- <command>`, which keeps the full output in `<plans dir>/.probes/` (git-ignored with the
plans dir) and prints the real exit status that the adapter records. If you do not use one of the
two profiles in a project, answer the onboarding profile question: its Tools rows become
`not used` and the doctor skips that profile.

The workflow sizes its documents, evidence and review rounds to the ticket: every size has word caps
that count the whole document, measured with `plugins/jaiminho/bin/doc-check.py`, but no step or
approval gate is skipped; only a trivial ticket takes the short path (The workflow, Sizes), and it
keeps its approval gate. An approval you give at a gate is recorded in the document's front matter
with the sha256 of the approved text, and a later session resumes after that gate without asking
again, as long as the text is unchanged. A changed document is asked again; a rejected one stays
rejected until you edit it or the ticket. A ticket with no requirement text (no tracker text, no User
comments) stops before step 1.

## The workflow

The session is a judge: it delegates steps 1 to 5 to subagents, re-runs the three strongest claims of
each report itself, and records what it checked. After your
approval it commits through one script and writes the short PR text itself. Subagents are
`jaiminho:analyst`, `jaiminho:implementer` and `jaiminho:verifier` (the verifier cannot edit). The
ticket folder `<plans dir>/<KEY>/` holds one document per step; each carries front matter with
`status`, and the gates carry `approval`, `approved_on` and `approval_sha256`.

| Step | Who | Writes | Stops for you |
|---|---|---|---|
| 1 Functional analysis | analyst | `01-functional-analysis.md`: requirement verbatim, measured current behaviour, scope, FR-n, design details, AC-n | no |
| 2 Technical plan | analyst, then verifier (claim audit of 01 and 02, with the plan review when on) | `02-technical-plan.md`, `03-plan-review.md` | no |
| 3 Plan approval | you | `02` front matter | yes |
| 4 Implementation with tests | implementer, then verifier | code on the ticket branch, `04-implementation-report.md`, `evidence/` | no |
| 5 Implementation approval | you | `04` front matter | yes |
| 6 Commit | judge, through `commit-approved.py` | one commit with exactly the plan's files; `commit` recorded in `04` | no |
| 7 PR text | judge | `05-pr.md`: title, 1 to 3 bullets, ticket link (at most 40, 80 or 150 words by size); optional `06-tracker-comment.md` (a draft you paste, never posted) | no |
| Pull request | you, or the judge through `pull-request.py` when that option is on | the `PR:` line of `05-pr.md` | until a PR holds the ticket's last commit |

Rules the skills enforce, from `docs/contract.md`:

- **Golden rule, for every agent and the judge.** Each run starts by reading the golden-rule
  skill, and every subagent brief carries its text verbatim. Every factual statement in the
  documents, the tracker comment draft and the chat output cites a row of the
  document's Evidence table (`[E<n>]`: what was run or read in this run), or is marked
  `Inferred:` in an "Inferred, not verified" section, or is a quote; a statement with neither is
  not written. `plugins/jaiminho/bin/doc-check.py claims` checks the form and flags phrases such
  as "known", "already", "separate ticket" and "not caused by" that carry no evidence; a verifier
  audits every finished document claim by claim, the judge's own sections included, inside the
  reviews that already run. The PR text carries no references and is not audited: it states only
  what the approved report or the diff shows, and `doc-check.py pr` checks its form. Nothing in the ticket is dropped silently.
- **Scope.** Only the ticket's requirement; only the sites, environments and widths the adapter and
  the ticket name. A ticket with no requirement text stops before step 1.
- **Gates are never passed by the model.** Attended sessions ask through the question tool.
  Unattended sessions (`claude -p`) record `approval: pending` and stop. An approval is bound to
  the sha256 of the text you approved; an edited document is asked again; a rejected one stays
  rejected until you edit it or the ticket.
- **Proportion.** Every size has word caps measured by `doc-check.py`, a section that does not apply
  is left out, and a review has one verifier round, a second only after a blocking finding. No step
  or gate is skipped for speed, except on the trivial path (Sizes, below; contract 17), which keeps
  the golden rule and the gate before the commit.
- **Commands.** Subagents run only the adapter's Run and verify commands or those the approved plan
  names, and leave the working tree clean except the plan's files. The commit happens only at
  step 6, through `plugins/jaiminho/bin/commit-approved.py`, which refuses when the approval, the
  branch or the approved content no longer match.
- **Trackers are read-only.** The workflow reads issues and never posts, comments, transitions or
  edits anything in a tracker. The tracker comment is a draft you paste.
- **Chat output** at every stop is four lines: where it stopped, what was re-checked (only checks
  recorded in a Judge verification section), what is needed from you, where the documents are.
  It is checked with `doc-check.py chat` before it is printed.

Workflow options (language of the documents, worktree per ticket, independent plan review, tracker
comment draft, push and open the PR, wait for the automated PR review and its maximum wait) are rows
of the adapter's Workflow options table and can be overridden per ticket in the ticket file. The
tracker comment draft option writes `06-tracker-comment.md` after the PR text, a draft for you to paste into the
tracker; the workflow never posts it.

A ticket that changed files closes only when an open or merged PR contains its last commit. Until then
it stops at "stopped at PR": push the branch, open the PR with the text of `05-pr.md` and run
`/jaiminho:workflow <KEY>` again, or say in the session which PR it is or that there is none.

With the optional row `Push and open the PR` at `yes` (`no` when absent), your approval of the
implementation also covers the push and the PR, on GitHub: `pull-request.py --help` has the rules.

With "Wait for automated PR review" on, the session then waits for the review bot (CodeRabbit by
default) instead of stopping: it calls
`plugins/jaiminho/bin/wait-review.sh <PR number or URL>` in the foreground, at most 9 minutes per
call to stay under the Bash tool's 10-minute limit, until the review is posted, then assesses each
comment in the Automated review section of `05-pr.md`; the ticket closes once every accepted one is
fixed, through the same approval gate, or declined by you. The budget is 10
minutes unless set per project with the Workflow options row `Max wait for automated PR review` (whole
minutes) or per ticket with the Overrides line `Max wait for automated PR review: <minutes>`. Only
when it is spent does the session stop at "automated review", with the ticket at `status: pr`, and
name the command that resumes the wait. The script reads through `gh` or `glab` and exits 0 when
the review is posted, 3 when its time runs out, 4 when neither CLI is installed. This is the one
wait the workflow allows; it never waits on a subagent.

### Reopened tickets

You decide that a ticket is reopened: neither the tracker nor the ticket's own `status` opens or prevents a
round. Run it again and say so, in any language:

```
/jaiminho:workflow ABC-123 reopened: the footer link still opens in a new tab
```

This works on every ticket: also one stopped for good (rejected, or its trivial change failed), an older one or an
empty folder. The earlier round is archived unchanged in `<ticket folder>/round-1/`, even when it was still in
progress, the ticket leaves `DONE/`, and round 2 covers only what came back, from its own size to its own gates. Any
number of rounds works the same way. A `Size:` Override of the earlier round no longer applies; a new one does.

- Only "reopened": what to do is read from the newer tracker comments, or asked.
- The same command again resumes round 2, or a later one, until that round is delivered or stopped for good; then it
  opens the next one. Other words that say "reopened" open the next one at once, or join a round that has no document
  yet.
- Text that does not say "reopened" opens a round too on a delivered ticket: finished, older than this workflow, or,
  with nothing pending, its commit recorded or approved with no file changed. Before any step document exists it is
  the request itself. Otherwise, also on a ticket stopped for good, the session asks: a new round, or a change to this
  one; an unattended one stops and names both commands. Text that is already in the ticket file counts as no text, and
  the stop says so, unless the ticket is finished or stopped for good. `new-round.py --help` has the exact rule.
- No text: on a finished ticket the session asks whether to open the round and shows what the tracker has; an
  unattended one opens nothing and names this command. Any other ticket resumes.

When the earlier PR is merged, the round gets a new branch `<branch>-r2` and a new PR; when it is still open, the
same branch and PR, whose text you update. When no commit is recorded, the session asks where the earlier work is.
Uncommitted work is never touched: the session stops and names the files.

### Sizes

Before the first brief the judge takes a short read-only look at the code (at most 6 calls),
estimates the diff and classifies the ticket by that diff and its risk, never by the length or the
wording of the ticket. `doc-check.py size` lists what the text mentions as hints only. The class,
its reason and who set it are recorded in the ticket file, and a hook shows them, in the line that
`doc-check.py size` writes: `ABC-123: size small (judge): one template condition.` Every stop and
gate question names the class too: `ABC-123 (round 2, small): stopped at step 3 gate.` Overrule it with
one word at any stop, or with an Overrides line `Size: trivial|small|standard` in the ticket; the
judge never changes a class you set.

| Size | When | Path | Word caps |
|---|---|---|---|
| trivial | a mechanical change (CSS, copy, a configuration value, redirects or metadata held in repository files) in any number of files, revertible and checkable, with no risk below; never through a deploy or update hook, or to database content | one implementer call at medium effort makes the change and writes `01-change.md`; the judge re-checks the diff and the one check; one approval gate; then the commit and the PR text, with no subagent | `01-change.md` 200, its table of changes left out |
| small | contained logic, a choice between local fixes included; or a ticket with no repository change (a check, a package, a question) | the seven steps; steps 1 and 2 in one analyst call. With no file changed it closes after step 5, with no commit and no PR text | `01` 400, `02` 500, `03` 300, `04` 700 |
| standard | only with a named risk: architecture, a data or schema migration, access or security, a new or upgraded dependency, or a choice that changes architecture, a contract other code depends on, or data | the seven steps | `01` 500, `02` 800, `03` 600, `04` 800 |

In doubt the judge takes the lighter class, and the real diff escalates it: an unexpected change, a
failed check, a target that is not what the ticket says or a risk moves trivial to small, keeping its
evidence; a risk moves small to standard. A standard ticket whose risk is not confirmed goes down to
small before the plan gate, unless the adapter's `Smallest size without asking` forbids it.

Two optional Workflow options rows of the adapter control it: `Trivial path` (`yes` by default;
`no` turns the short path off) and `Smallest size without asking` (`trivial` by default; `small` or
`standard` is the lightest class the judge may set without you; the older name `Largest size without
asking` is still read). The same line in a ticket's Overrides wins for that ticket. `doc-check.py size`
turns them into the list of classes the judge may set and fails on a recorded class outside it;
`commit-approved.py` refuses the first commit of a trivial change they do not allow, unless the class is
yours. A line or row that means one of them under another name (`Trivial: no`, `Minimum size: small`,
`Ticket size: small`) is reported with the right form, in the size line too, and trivial is not taken
until it is corrected or you say so; `adapter-lint.py` rejects such a row. Onboarding never asks for them; a
missing row means the default. Tickets written before sizes existed run as before.

## Troubleshooting

Run `/jaiminho:doctor` in a session, or from a shell:

```bash
bin/doctor.sh [project dir] [--profile work|personal|both] [--json]
```

It is read-only and prints one line per check (`OK`, `WARN`, `FAIL`, `INFO`) with its fix. Exit 0
means nothing blocks the workflow; 1 means at least one FAIL. Secrets are reported by name only.
The SessionStart hook runs the fast checks. It prints nothing unless the session is inside a git
repository with a plans dir and a check fails, and then at most three lines.

| Symptom | Cause and fix |
|---|---|
| `figma` or `jira` has only the tool `setup_required` | The secrets file or a variable is missing (`secrets.*`). The tool's description names them. Fill the file and start a new session. |
| `figma` or `jira` shows `failed` in `/mcp` | The server itself failed to start (for example `node` or `npx` not found, or a package download error). Claude Code 2.1.319 then records it in `<profile>/mcp-needs-auth-cache.json` and skips it, without starting it, for 15 minutes; a later successful start or deleting the entry restores it. `mcp.failure-cache` shows the minutes left; the SessionStart hook reports it too. Fix the cause, then delete the entry or wait. The entry holds no secret. |
| Tools appear twice, e.g. two Figma servers | A project, local or user server provides the same capability with a different command (`capability.*.duplicate`; onboarding also lists it under Known gaps). Project servers come from the `.mcp.json` of the session directory and of every parent directory, so a worktree under `<main>/.claude/worktrees/` also gets the main checkout's; local-scope servers are those of the main checkout. Disable one as the fix line says; nothing changes it for you. A project server with the plugin's exact command replaces the plugin copy automatically. |
| A ticket made in a worktree is not found | The plans dir is in the main checkout. A worktree's own plans dir is used only while the main checkout has none (`plans.shadowed` names one that is no longer used). |
| `npx: not found` in IDE or background sessions | figma and jira start through `bin/with-secrets`: set `JAIMINHO_EXTRA_PATH` in the secrets file to the directory that holds `npx` (several: separate them with `:`). playwright does not use the wrapper: Claude Code starts its exact `npx @playwright/mcp@latest ...` command, which must stay identical for the de-duplication against project copies, so `JAIMINHO_EXTRA_PATH` does not reach it. Make `npx` visible to the process that launches Claude Code: start the IDE or daemon from a login shell, or add the Node `bin` directory to `PATH` in the file your desktop session reads (for example `~/.profile`), then restart it. |
| Warning `--vision option is deprecated` from playwright | Expected. The plugin uses exactly `npx @playwright/mcp@latest --headless --vision --isolated` so that projects defining the same command de-duplicate against it. |
| Ticket stays at `status: pr`, "stopped at PR" | No open or merged PR of the ticket branch contains the ticket's last commit, or `gh` could not say; the message gives the reason. Push the branch, review fixes included, open the PR and run `/jaiminho:workflow <KEY>` again. For a branch rebased by hand or a host other than GitHub, give the PR's URL in the session. |
| "stopped before step 1" in an unattended run with text after the key | Work is in progress or stopped for good, and the text did not say that the ticket is reopened, so it was not used. For a new round, run it again with `reopened: <what came back>`. For a change to the round in progress, run the same command in an interactive session: it asks, and takes the change at the right gate. |
| Session stopped waiting for the automated review | The wait budget (10 minutes by default) ran out before the bot posted its review; `05-pr.md` records the minutes waited and the last state seen. Run `/jaiminho:workflow <KEY>` again once the bot has posted (or right away, to wait again with a full budget). To wait longer, raise `Max wait for automated PR review` in the adapter or in the ticket's Overrides. Exit 4 from `wait-review.sh`: install and log in to `gh` (GitHub) or `glab` (GitLab). |
| `mcp.plaintext-credential`, `mcp.server-log-credential` | A project `.mcp.json` holds a token in plain text, or a project server writes it to a debug log. Move the token to the secrets file, delete the log, rotate the token. |

## Metrics

`bin/metrics/friction.py` measures workflow friction from the transcripts in both profiles: human
turns per session and per 100 tool calls, interruptions, question-tool calls, permission denials,
sessions with a failed MCP server, verbosity complaints and the longest unattended run. The
definitions are in the script header. It prints a table and, with `--json`, writes aggregates only:
no transcript text, no paths, no session ids.

```bash
python3 -I bin/metrics/friction.py --since 2026-10-07 --until 2026-11-06 --json /tmp/friction.json
```

Capture your own baseline before installing, with `--json ~/.config/jaiminho/metrics/baseline-<date>.json`
(aggregates carry project directory names, so keep the file out of the repository). To measure the
plugin's effect, run the script again with `--since` set to the install date. Sessions started with
`/jaiminho:workflow` count as new style. `--trigger wide` reproduces the session selection of the
earlier manual analysis.

## Layout

```
.claude-plugin/marketplace.json   marketplace (jaiminho, jaiminho-jira)
plugins/jaiminho/                 skills, agents, hooks, MCP servers, templates, stack packs
plugins/jaiminho/bin/             scripts the skills, the doctor and the hook share: plans-dir.sh,
                                  exclude-plans-dir.sh, adapter-lint.py, doc-check.py, commit-approved.py,
                                  pull-request.py, new-round.py, doctor.sh/doctor.py, probe.sh,
                                  wait-review.sh/wait-review.py, with-secrets, setup-stub.cjs
plugins/jaiminho-jira/            Jira MCP server, bin/jira-launch.cjs, bin/with-secrets and
                                  bin/setup-stub.cjs (identical copies)
bin/install.sh                    install, re-run, uninstall
bin/doctor.sh                     shim for plugins/jaiminho/bin/doctor.sh (also /jaiminho:doctor)
bin/adapter-lint.py               shim for plugins/jaiminho/bin/adapter-lint.py
bin/metrics/                      friction metrics script
secrets.env.example               template for ~/.config/jaiminho/secrets.env
```
