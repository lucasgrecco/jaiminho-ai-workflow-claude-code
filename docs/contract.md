# jaiminho-ai-workflow: build contract

This is the interface between the parts of the plugin. Each part has one owner. If you need a
change outside your paths, do not make it: report it in your hand-back.

Verified plugin mechanics (install, update loop, bundled file paths, env expansion) are in
`docs/plugin-mechanics.md`. Read it before writing anything.

## 1. Purpose and non-goals

The plugin `jaiminho` packages a ticket workflow so it behaves the same in every project and in
both Claude Code profiles of the user (`~/.claude` = work, `~/.claude_personal` = personal).

It was designed against friction measured in real sessions:
1. MCP servers for design and tracker missing or broken in a project.
2. Verbose chat output.
3. The workflow text copy-pasted into every ticket file, with stale paths and examples.
4. The user having to explain how to test and which URL to open.
5. Workflow rules living in per-project, per-profile memory.

Non-goals: permission allowlists (every profile runs in auto mode), spend limits, team distribution.

## 2. Vocabulary

- **Plans dir**: `.ai_plans/` at the repository root. If a project already has `.ai_plan/` and no
  `.ai_plans/`, use the existing one and record it in the adapter (`plans_dir`). Never rename it.
- **Adapter**: `<plans dir>/PROJECT.md`. Project facts with provenance. Template:
  `plugins/jaiminho/templates/PROJECT.md`. Local to the developer: the plans dir is ignored
  through `.git/info/exclude` when the project's own ignore rules do not already cover it.
  Team repositories are never modified by the plugin.
- **Ticket file**: `<plans dir>/<KEY>/<KEY>.md`. Template: `plugins/jaiminho/templates/ticket.md`.
  Layout `board` (adapter front matter `layout: board`) places ticket folders under
  `TODO/`, `IN-PROGRESS/`, `DONE/` and moves them as the status changes. Layout `flat` is the default.
- **Round**: one pass of a ticket through the workflow. A ticket that comes back (a QA return, a reopened
  issue) runs as the next round of the same ticket file (section 18).
- **Stack pack**: `plugins/jaiminho/stacks/<id>.md`. Detection hints, verification recipes and
  onboarding questions for one stack. `_generic.md` drives the interview for an unknown stack.
- **Provenance**: `detected | proven | user | assumed | unknown`, as defined in the adapter template.

## 3. Skills (plugin `jaiminho`)

| Skill | Invoked as | Job |
|---|---|---|
| workflow | `/jaiminho:workflow <KEY> [what came back]` | Runs the 7 steps for one ticket, and again for one that came back. Stack-neutral. |
| ticket | `/jaiminho:ticket [KEY or tracker URL]` | Creates the ticket file. Asks for what is missing. |
| onboard | `/jaiminho:onboard` | Creates or refreshes the adapter: detect, prove, ask, write. |
| doctor | `/jaiminho:doctor` | Runs the preflight check and explains each failure and its fix. |
| golden-rule | `/jaiminho:golden-rule` | The evidence rule, as a standalone reminder. |
| pragmatic-mode | `/jaiminho:pragmatic-mode` | The user's pragmatic-mode skill, unchanged. |
| drupal-expert | auto | Third-party Drupal skill, bundled with its provenance. |

## 4. The canonical workflow (owned by the workflow skill)

Seven steps. The orchestrating session is the **judge**: it delegates every step to subagents and
validates what they return against evidence. It does not execute steps itself, except steps 6 and
7: it commits through `commit-approved.py` only, and writes the PR text. The ticket closes only once
its PR exists (section 15).

| Step | What | Output in the ticket folder |
|---|---|---|
| 1 | Functional analysis | `01-functional-analysis.md` |
| 2 | Technical analysis, feasibility, implementation plan. Optional independent review of the plan. | `02-technical-plan.md`, `03-plan-review.md` |
| 3 | **User approval gate** | decision recorded at the top of `02-technical-plan.md` |
| 4 | Implementation, with tests. Independent verification. | `04-implementation-report.md` |
| 5 | **User approval gate** | decision recorded at the top of `04-implementation-report.md` |
| 6 | Commit | commit hash recorded in `04-implementation-report.md` |
| 7 | Short PR title and description | `05-pr.md` |

Optional, driven by the adapter's Workflow options: tracker comment draft `06-tracker-comment.md`,
worktree per ticket, push and open the PR, wait for automated PR review. Evidence files go in
`evidence/`.

Rules the skill must carry (they used to live in ticket files and per-project memory):

1. **Golden rule.** Strong claims need strong evidence. Separate observed from inferred in every
   document. A cause, mechanism or "since version X" is a fact only with direct evidence produced
   in this run: code at `file:line`, command output, HTTP response, reproduced test.
2. **No omitted detail.** The agent does not decide what is unimportant in a design or requirement
   (borders, backgrounds, font sizes, spacing, icons). The user decides.
3. **Ticket scope.** Every decision maps to a line of the ticket. Anything else found along the way
   goes to an "Observations, out of scope" list. It is never a decision for the user and never adds
   code to the plan. Scope statements in the ticket's User comments are binding.
4. **Environment scope.** When asked to validate one environment, report on that environment only.
5. **Language.** Code, comments, commit messages and PR text are in English. The plan documents
   follow the adapter option "Language of the plan documents". Chat follows the user's language.
6. **Brevity in chat.** Lead with the result. Full detail goes in the documents, not in the chat.
7. **Verification uses the adapter.** Only `proven` commands count. A new command that works is
   added to the adapter; one that fails is recorded as failing. The user is not asked how to test
   when the adapter already answers it.
8. **Adapter upkeep.** A project fact learned during a ticket (a command that fails, a new URL, a
   correction from the user) is written to the adapter with its source and a changelog line.
9. **Missing design frame.** A required size or state without a design frame is still required:
   derive it, measure it in a real browser, and record how it was derived.
10. **Unattended sessions.** When the user is not there to answer, record the question under
    Pending questions (adapter) or at the approval gate, proceed only with work that does not
    depend on the answer, and never pass an approval gate without the user.

## 5. Subagents (plugin `agents/`)

All run on Opus at xhigh effort, set in the agent definition so it does not depend on memory. The one
exception is the trivial brief, whose call passes `effort: medium` (section 17).

| Agent | Role |
|---|---|
| `jaiminho:analyst` | Steps 1 and 2. Reads, measures, writes the analysis documents. No code changes. |
| `jaiminho:implementer` | Step 4. Writes code and tests inside the approved plan. |
| `jaiminho:verifier` | Reviews a plan or an implementation adversarially. Findings only, never edits. |

## 6. Onboarding (owned by the onboard skill)

1. **Detect** without asking: stack, local environment, sites and URLs, test tooling that exists on
   disk, tracker keys in branch names, hosting, existing AI configuration, existing plans dir.
2. **Prove**: run each candidate verification command once. Non-disruptive only: never start, stop
   or rebuild containers, never import databases, never write to the project. If the environment
   is down, record `not-run` with the reason.
3. **Ask** only what cannot be detected, with the detected value as the default option. At most
   two rounds of questions. Unattended: write them under Pending questions and use the default.
4. **Write** the adapter from the template, then run the adapter lint.

Re-running onboarding refreshes `proven` rows and keeps `user` rows untouched.

## 7. Preflight (owned by doctor)

`bin/doctor.sh [project dir]` checks, for the current profile: plugin installed and current,
required MCP capabilities reachable (browser, tracker, design) through any provider, secrets file
present with the variables each enabled server needs (names only, never values), plans dir
ignored by git, adapter present and lint-clean, adapter older than 30 days. Exit code 0 only when
nothing blocks the workflow. Output: one line per check, `OK | WARN | FAIL`, with the fix.
The SessionStart hook runs a fast subset and prints at most three lines, only when something fails.

## 8. Secrets

Secrets live in one file outside every repository: `~/.config/jaiminho/secrets.env`, mode 600.
MCP servers that need a secret are started through a wrapper script shipped in the plugin, which
loads that file and then execs the server. This must work in sessions that did not inherit an
interactive shell (IDE, daemon, background jobs). Tokens never appear in tracked files. Prefer
passing them to the server as environment variables rather than command-line arguments.

## 9. File ownership

| Paths | Owner |
|---|---|
| `plugins/jaiminho/skills/{workflow,ticket,golden-rule,pragmatic-mode,drupal-expert}/`, `plugins/jaiminho/agents/`, `plugins/jaiminho/references/`, `plugins/jaiminho/templates/ticket.md` | core |
| `plugins/jaiminho/skills/onboard/`, `plugins/jaiminho/stacks/`, `plugins/jaiminho/templates/PROJECT.md`, `bin/adapter-lint.py` | onboarding |
| `.claude-plugin/`, `plugins/*/.claude-plugin/`, `plugins/jaiminho/.mcp.json`, `plugins/jaiminho/hooks/`, `plugins/jaiminho/bin/`, `plugins/jaiminho/skills/doctor/`, any second plugin, `bin/doctor.sh`, `bin/install.sh`, `bin/metrics/`, `secrets.env.example`, `README.md` | infra |
| `docs/contract.md`, `docs/plugin-mechanics.md` | judge (read-only for everyone else) |

## 10. Definition of done for every part

- `claude plugin validate` passes.
- The part is proven in a scratch repository in **both** profiles with deterministic evidence
  (CLI output, the `init` event of `claude -p --output-format stream-json --verbose`, files written).
- Everything is in English. No secrets, no absolute paths to the developer's home in shipped files
  (use `${CLAUDE_PLUGIN_ROOT}`, `$HOME`, or paths relative to the project).
- No commits. Leave changes in the working tree for the judge.

## 11. Constraints proven by the feasibility spike

Details and evidence: `docs/plugin-mechanics.md`. These are binding on every part.

- **Two plugins in one marketplace.** `jaiminho` (skills, agents, hooks, browser and design MCP)
  is installed at user scope in both profiles. `jaiminho-jira` (tracker MCP) is installed in the
  personal profile only: the work profile reads the tracker through its account-level Atlassian
  connector. Gating a server on an unset variable does not work.
- **Sessions read the plugin live from this repository.** The repository path is load-bearing.
  There is no build step and no version bump needed for a change to be seen by a new session.
- **During development the plugin is not installed in the real profiles.** Test with
  `--plugin-dir` against each profile. The judge performs the real install at the end with
  `bin/install.sh`. Do not run install commands against `~/.claude` or `~/.claude_personal`.
- **Entry points are user-typed slash commands.** They work in every permission mode with no
  settings rule. A skill that reads files shipped in the plugin declares
  `allowed-tools: Read(/${CLAUDE_PLUGIN_ROOT}/**)` in exactly that form. Do not rely on the model
  starting a plugin skill by itself: in the default permission mode that needs a settings rule.
- **Subagent definitions are self-contained.** They do not read files shipped in the plugin; the
  judge passes what they need in the brief.
- **Test matrix.** Both profiles, and both `default` and `auto` permission modes. Real workflow
  sessions run in `auto` mode in both profiles.
- **MCP servers.** An unset `${VAR}` reaches the server as literal text, so every server that
  needs a secret starts through the wrapper script (section 8), which fails fast with a clear
  message when a variable is missing. Servers are de-duplicated against project servers by
  command and arguments, not by name. Six existing projects define
  `npx @playwright/mcp@latest --headless --vision --isolated`: the plugin uses exactly that
  command so the project copy wins and no duplicate browser server starts.
- **SessionStart hook.** Runs in every session in every directory on the machine. It must be
  fast, exit 0 always, and print nothing unless the current directory is inside a git repository
  that has a plans dir and a check fails. In a terminal session it waits for the trust dialog.
- **PostToolUse hook.** `hooks/show-size.py` shows the user the size line after `doc-check size`, because sessions
  skip an instruction to print it. Its `if` filter keeps it off most other commands; on the rest it prints nothing.
  It exits 0 always and never blocks a call.
- **Output style.** `bin/install.sh` sets the built-in `"outputStyle": "Concise"` in each
  profile's user `settings.json`, with a backup and a flag to skip it; uninstall restores the
  previous value. The plugin does not ship a forced output style.
- **Permissions.** `bin/install.sh` never writes permission rules unless an explicit opt-in flag
  is passed by the user.
- **Session cost.** Everything in the plugin loads in every session. Keep the hooks cheap and the
  MCP list to what the workflow needs: browser and design in `jaiminho`, tracker in `jaiminho-jira`.

## 12. Amendments after the first build (binding, override earlier sections where they differ)

1. **One plans dir per repository, in the main checkout.** MAIN is the parent of the git common
   dir when it ends in `/.git`; otherwise the top level. Resolution order, first that exists:
   `MAIN/.ai_plans`, `MAIN/.ai_plan`, then, only inside a linked worktree that already has its
   own, `ROOT/.ai_plans`, `ROOT/.ai_plan`. A new plans dir is always created in MAIN. The
   adapter, the ticket folders and the exclude entry therefore serve every worktree of the
   repository. Workflow, ticket, onboard, doctor and the hook all use this rule, implemented
   once and shared where a script can do it.
2. **Shared scripts live inside the plugin.** `plugins/jaiminho/bin/adapter-lint.py` (a thin shim
   stays at `bin/adapter-lint.py`) and `plugins/jaiminho/bin/exclude-plans-dir.sh` (used by both
   ticket and onboard; an Edit of `.git/info/exclude` is refused as a sensitive file in the
   default permission mode). Nothing shipped in the plugin refers to
   `${CLAUDE_PLUGIN_ROOT}/../..`.
3. **drupal-expert ships without `references/`.** The copy's reference files are notes about one
   project, not upstream material. With them gone the skill needs no `allowed-tools` rule and can
   be started by the model in every permission mode.
4. **Rule 11, proportion.** Documents, evidence and review rounds are sized to the ticket
   (section 17). No step is skipped and no gate is passed for the sake of speed, except on the
   trivial path, but nothing is padded. A section that does not apply is left out. Every subagent
   brief carries this rule.
5. **Duplicate capability providers are reported, never changed.** When a project defines its own
   server for a capability the plugin also provides, the doctor warns with the exact fix and
   onboarding records it under Known gaps. Neither edits the project's settings.
6. **Persisted approvals.** A gate is passed by the user in a session. Once recorded in the
   document front matter (`approval: approved`, `approved_on`, the user's words), a later
   session resumes after that gate without asking again.

## 13. Fix round decisions

1. Delegation is blocking: one fresh Agent call per brief, no messaging to running agents, no
   background agents; the judge's turn ends only at a stop of the resume table.
2. A ticket without requirement text stops before step 1. Requirements are never inferred from
   branch or file names.
3. Every size has word caps that count the whole document (documents.md). The judge enforces them,
   not the subagents: one send-back, then the excess is recorded and the ticket goes on.
4. An approval records the sha256 of the approved document body; a changed body is not approved.
5. Corrections to single-value adapter rows marked user go to Known gaps and Pending questions,
   never to a second row.
6. A missing secret starts a stub MCP server with one setup_required tool instead of failing,
   so Claude Code's 15-minute failure cache never applies.
7. The doctor trusts the adapter's Tracker, Design and Tools rows for capability checks.
8. Subagents run only adapter or plan commands and leave the working tree clean except the
   plan's files. A verification command is recorded as proven only when the project's own
   configuration supports it.

## 14. Pilot round decisions

1. The doctor and the hook resolve MCP servers the way Claude Code does, as measured on
   2.1.319: project .mcp.json files from the session directory and every parent directory,
   nearest file first; local-scope servers only from the main checkout's entry in the profile's
   state file; a sibling worktree does not load the main checkout's .mcp.json.
2. Read-only probes never open files that hold credentials. Every prescribed grep carries
   include and exclude lists; .env, *.env, settings*.php, .mcp.json, .claude.json and
   .credentials.json are never matched.
3. A proven Run and verify row records the exit code printed by plugins/jaiminho/bin/probe.sh,
   never one read from output text. Probe output lives under <plans dir>/.probes/, never /tmp.
4. A Tools row may say not used for a profile; the doctor then skips that profile.
5. A proven Tools row names exactly one exercised provider.

## 15. The PR and its automated review

1. With the option on and a PR that holds the ticket's last commit, the session waits for the
   automated reviewer through plugins/jaiminho/bin/wait-review.sh, polling until the review is posted
   or the budget (10 minutes by default, adapter or ticket override) is spent. Only then does it stop and
   name the resume command. This is the one permitted wait; waiting on subagents stays
   forbidden.
2. A ticket closes only when an open or merged PR of its branch contains its last commit and, with the
   wait on, its review is done: every accepted comment has its follow-up commit, which must be in the PR
   too, with no second wait. Until then it stays at `pr`. Exceptions: no file changed, and the user's own
   statement about the PR (for that commit) or the review, recorded verbatim with its date.
3. The push and the PR happen only through `pull-request.py open`, when "Push and open the PR" is `yes`
   (adapter or ticket override, `no` when absent), and are covered by the approval of the
   implementation, with no gate of their own. It pushes exactly the approved commit, never forced, and
   refuses commits the approval does not cover, except those the open PR of the branch already holds (an
   earlier round, for example).

## 16. Golden rule enforcement

1. The golden rule binds every agent, the judge included. The workflow reads the golden-rule
   skill at the start of every run and every brief carries its text verbatim.
2. Every factual statement in a workflow document, in the tracker comment draft and in
   the chat output is backed by evidence produced in this run and referenced in
   the text, or is marked as inferred. A statement with neither is not written.
3. A verifier audits finished text claim by claim, the judge's own sections included, and reports
   only what fails. A false claim about the code, the plan or an acceptance criterion is blocking.
   Any other unsupported statement, wording, format or citation defect is fixed by its author and
   confirmed by `doc-check claims`, with no new round. A review has one round at every size, and one
   more only after an accepted blocking finding.
   The PR text is exempt from inline references and from this audit (approved by the user on
   2026-12-22). It states only what the approved report or the diff shows, within the caps of
   `doc-check pr`, and the judge checks it once against the diff.
4. The workflow never writes to a tracker. The tracker comment is a draft for the user.

## 17. Sizes

1. Step zero: the judge classifies every ticket as trivial, small or standard before the first brief,
   after a read-only look at the code of at most 6 calls, and records the class and its reason in the
   ticket file. The expected diff and its risk decide, never the ticket's length, wording or file
   count, and doubt picks the lighter class. The user sees both: a hook shows the line that `doc-check size`
   writes, and every stop and gate question names the class. Trivial is a mechanical, revertible,
   checkable change in any number of repository files, never a deploy or update hook or database content.
   Small is contained logic, a choice between local fixes included (the user settles it at the plan gate), or
   a ticket with no repository change, which ends after the second gate with no commit and no PR
   text. Standard needs a named risk: architecture, a data or schema migration, access or security, a
   new or upgraded dependency, or a choice that changes architecture, a contract other code depends
   on, or data.
2. A trivial ticket runs a short path: one implementer call at medium effort, one document, two
   re-checks by the judge (the diff and the one check), one approval gate, commit, short PR text. This
   is the one exception to the rule that no step is skipped.
3. The class changes up from trivial to small on an unexpected file that is not the same mechanical
   change, a failed check, a target that is not what the ticket says, or a risk; from small to
   standard on a risk. It goes down once, from standard to small, before the plan gate, when no
   risk is confirmed and the adapter allows it. The user overrules it with one word or a ticket
   override, and the judge never changes a class the user set.
   The adapter's rows `Trivial path` and `Smallest size without asking` bound every class the judge sets,
   in every round and on a resume; a ticket override of the same name wins over the row. `doc-check size`
   prints the allowed classes and fails on a recorded one outside them; an invalid value allows the least, and a
   near-miss name is reported and takes trivial out.
   The user's own class is never refused.
4. The golden rule and the approval gate before a commit hold for every size. The judge commits
   only through `commit-approved.py`, which refuses without a recorded approval of exactly that
   document and those files, and refuses the first commit of a trivial change when these rows do not
   allow trivial and the user did not decide it. A later review fix belongs to that change.

## 18. Rounds

1. The user decides that a ticket is reopened. The tracker (status, history, comments, or being unreadable) and the
   ticket's own records only inform: they never open a round, and never prevent or question one. Text after the key
   that says that the ticket is reopened opens a new round, also on a ticket stopped for good (rejected, or its
   trivial change failed). Only a later round that is neither delivered nor stopped for good can take it instead: the
   same words again resume that round, and before its first document new words join it. Any other text counts as no
   text when it is already in the ticket file, unless the ticket is finished or stopped for good; opens a round on a
   delivered ticket (finished, older than this workflow, or, with nothing pending, its commit recorded or approved
   with no file changed); is the request before the first document; and otherwise is a question to the user, which an
   unattended session leaves open, naming both commands. The session only says whether the words say "reopened";
   `new-round.py check` decides the rest, and its `--help` has the exact rule.
   Without text, an attended session always asks on a finished ticket, an unattended one never opens a round,
   and any other ticket resumes. What to do comes from the user's words or the tracker's comments, never from
   inference.
2. The current round is at the top of the ticket folder. `new-round.py open` archives the earlier one whole
   and unchanged in `round-<n>/`, all or nothing, so its approvals still match. Nothing edits it later. A run
   of it that was killed is marked (`round-<n>.partial/`), and completed before anything else.
3. The section `## Round <n>` of the ticket file is the round's only requirement. The original description and
   the earlier rounds are context, never evidence. The size is set again: an earlier `Size:` Override
   stays with its round (`Size (round <n>):`) and a new one wins. Both gates, the review, the commit and the PR
   hold as in round 1.
4. The branch depends on the previous PR: merged, a new `<branch>-r<n>` from the PR target, which must contain the
   merge; open, the same branch and PR; no file changed before, a new branch; anything else, the user
   decides. It is set before step 1, so the analysis and the change use the same code.
