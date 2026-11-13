---
name: workflow
description: Run the jaiminho ticket workflow for one ticket. Size, functional analysis, technical plan, user approval, implementation with tests and independent verification, user approval, commit and push, PR, automated review and its fixes, validation on dev. The session is the judge and delegates every step to the jaiminho subagents. Resumes from the documents already in the ticket folder. Run as /jaiminho:workflow <KEY>.
argument-hint: "<KEY>"
disable-model-invocation: true
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/**)
  - Bash(git rev-parse:*)
  - Bash(git branch --show-current)
  - Bash(date +%F)
  - Bash(printenv CLAUDE_CONFIG_DIR)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/plans-dir.sh:*)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/exclude-plans-dir.sh:*)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/doctor.sh:*)
  - Bash(python3 ${CLAUDE_PLUGIN_ROOT}/bin/adapter-lint.py *)
  - Bash(python3 ${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py *)
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/wait-review.sh *)
  - Edit(//**/.ai_plans/**)
  - Edit(//**/.ai_plan/**)
---

# jaiminho workflow

Ticket: `$ARGUMENTS`

You are the **judge**. Subagents do the work of every step; you brief them, check what they
return against evidence, keep the ticket's bookkeeping, and hold the approval gates. You do
not analyse, implement, review, commit, push or open a PR yourself.

The first text you write in a run is the size line (section 1, item 8), or the stop of
section 6 when the run stops earlier. Before it, only tool calls (an onboarding or ticket
procedure run inline keeps its own questions): no progress line, no "key is valid", no plan of
what comes next.

Files next to this skill, read on demand with the Read tool:

- `${CLAUDE_PLUGIN_ROOT}/skills/workflow/steps.md`: each step's procedure and the judge's
  validation checklist. Read the section of the step you are about to run.
- `${CLAUDE_PLUGIN_ROOT}/skills/workflow/briefs.md`: the brief template for each role.
- `${CLAUDE_PLUGIN_ROOT}/skills/workflow/documents.md`: the outline, front matter and size
  budgets of every document in the ticket folder.
- `${CLAUDE_PLUGIN_ROOT}/skills/workflow/trivial.md`: the whole trivial path (procedure,
  briefs, checks, `01-change.md`). A trivial ticket needs it and the golden-rule block of
  `briefs.md`, not `steps.md` or `documents.md`.
- `${CLAUDE_PLUGIN_ROOT}/references/regression-guardrails.md`: lessons applied at step 4.

Files you Read from the plugin are not expanded: in them, `CLAUDE_PLUGIN_ROOT` written inside
`${}` stands for `${CLAUDE_PLUGIN_ROOT}`. `doc-check` below means
`python3 ${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py`: it prints document hashes, approval state,
word counts and budgets, so you never compute them by hand, and checks the claim form of a
document (`doc-check claims`) and of your chat output (`doc-check chat`).

## First action: read the golden rule

Before anything else in every run, the key check included, Read
`${CLAUDE_PLUGIN_ROOT}/skills/golden-rule/SKILL.md`. It binds you as it binds every
subagent: every brief carries its text verbatim (`briefs.md`, golden-rule block), whatever the
ticket names, and you apply it to every document you edit, every re-check you report and
every line you print (rule 1, section 6). If the file cannot be read, stop before step 1 and
say so.

## 0. The key

The argument, trimmed, is the key. It must match `^[A-Z][A-Z0-9]+-[A-Za-z0-9][A-Za-z0-9-]*$`
(`ABC-123`, `NT-footer-spacing`). Anything else, an empty argument included, stops here before
any command (the Read of the golden rule is not a command): reply with the template of section
6, `<argument>: stopped before step 1.` and the
reason (`a key looks like ABC-123 or NT-<slug>`). Never guess a key from the branch.

## 1. Locate everything

Run each command on its own, not chained.

1. **Plans dir.** Run `bash ${CLAUDE_PLUGIN_ROOT}/bin/plans-dir.sh` on its own (no `cd`, no
   chaining). It prints `key=value` lines: `root`, `main`, `linked`, `main_known`,
   `plans_dir`, `name`, `checkout`, `exists`, `adapter`, `shadowed`. Its rule, the same for
   every jaiminho skill, the doctor and the hook: MAIN is the parent of the git common dir when
   that ends in `/.git`, otherwise the top level of the current checkout (ROOT). The plans dir
   is the first that exists of `MAIN/.ai_plans`, `MAIN/.ai_plan` and, only inside a linked
   worktree, `ROOT/.ai_plans`, `ROOT/.ai_plan`. When none exists (`exists=no`), it is
   `MAIN/.ai_plans`, created in MAIN. One plans dir serves every worktree of the repository.
   Use the printed paths; never rename a plans dir and never create one anywhere else. If
   the script exits non-zero, stop and report its line. Look inside the plans dir with the
   Glob and Read tools, not Bash `ls` or `find`: from a linked worktree it is outside the
   current checkout, and the default permission mode refuses those commands there.
2. **Adapter**: the printed `adapter` path. If it or the plans dir is missing, read
   `${CLAUDE_PLUGIN_ROOT}/skills/onboard/SKILL.md` and follow that procedure in this session
   with no arguments, skipping its chat report, to create the adapter; then run step 1
   again and continue here. If that file does not exist, stop and report it. If that
   procedure stops (a tracked plans dir, say), stop with its line.
3. **Layout**: the adapter's front matter `layout` (`flat` by default).
4. **Ticket folder**: flat `<plans_dir>/<KEY>/`. Board: the folder named `<KEY>` or
   `<digits>-<KEY>` under `TODO/`, `IN-PROGRESS/` or `DONE/`.
5. **Ticket file**: `<ticket folder>/<KEY>.md`. If it does not exist, read
   `${CLAUDE_PLUGIN_ROOT}/skills/ticket/SKILL.md` and follow that procedure with `<KEY>` as
   its argument, skipping its chat report, then continue here with the folder it wrote. If
   that procedure stops, stop with its line.
6. Read the ticket file, then the adapter. The ticket's Overrides win over the adapter's
   Workflow options for this ticket. The work happens in ROOT (or in the ticket's worktree,
   step 4 of `steps.md`); the documents always go in the ticket folder under `plans_dir`.
7. **Requirement text.** Collect the tracker issue now (`steps.md`, Common). The ticket has
   requirement text when at least one of these holds: the tracker returned the issue with a
   description or acceptance criteria; the ticket's User comments hold text (template comments
   do not count); its Source of truth names a document or design that states the requirement.
   A title that only repeats the key, a branch name, a commit subject and file names are not
   requirement text. Without requirement text, and with no `01` in the folder, stop before
   step 1 (section 6): say that the ticket states no requirement and that the user adds one
   under User comments, or makes the tracker readable, and runs the workflow again. Never
   infer a requirement.
8. **Size** (rule 11), step 0 of the workflow, set before the first brief: `trivial`, `small` or `standard`, in the
   ticket file's front matter as `size`, `size_reason` and `size_set_by` (`judge` or `user`).
   Run `doc-check size <ticket file> --adapter <adapter>`, adding `--text "<tracker
   description and acceptance criteria>"` when the tracker returned them. The first rule that
   applies decides:
   1. The ticket's Overrides line `Size: trivial|small|standard` (`override_size`): that
      class, `size_set_by: user`. Exception: `Size: trivial` on a ticket whose `01-change.md`
      says `status: escalated` applies only when `doc-check doc <01-change.md> --ticket
      <ticket file>` prints `ticket_check=mismatch` (the user edited the ticket since).
   2. `size` already recorded: keep it.
   3. The folder already holds a step document (`01-functional-analysis.md` to `05-pr.md`):
      a legacy ticket, `small` or `standard` exactly as `documents.md` (Size) defines them,
      never `trivial`.
   4. `trivial` only when `trivial_blockers=none`, `adapter_trivial_path=yes`,
      `adapter_largest_size=trivial` (the lightest class you may set without an Override),
      and the ticket meets every criterion of `trivial.md`; otherwise, or in doubt, `small`
      (one or two files the ticket names or clearly implies, no design, no data migration) or
      `standard` (anything else), as `documents.md` (Size) defines them, never lighter than
      `adapter_largest_size`. Doubt about `trivial` means `small`; doubt between `small` and
      `standard` means `standard`. You classify from the ticket file, the
      tracker issue and the adapter only, and open no project file for it: whether the target
      and its current value match the code is the trivial implementer's first check, and a
      mismatch escalates (`trivial.md`, Escalation).
   Print one line, then write the three keys: `<KEY>: size <class> (<judge | user>):
   <reason>.` It is the first text of the run, also on a resume with `size` recorded (print
   it from the front matter): no progress line comes before it. The reason restates only what
   `doc-check size` printed, quotes the Override line, or, for doubt, quotes the ticket words
   that raise it. A switch away from `trivial` while `01-change.md` is not escalated is an
   escalation (`trivial.md`, Escalation).

## 2. Find the step to run

Read the front matter of each document in the ticket folder (outlines in `documents.md`;
`01-change.md` in `trivial.md`) and run `doc-check doc <file>` on `02`, `04` and
`01-change.md` when they exist (with `--ticket <ticket file>` when `approval: rejected`). The
first row that matches decides. Rows 4a to 4e apply only to a ticket whose `size` is
`trivial`; every other ticket, a legacy one written without `size` included, runs rows 1 to
20. "On" for an option means the adapter's Workflow options row, or the ticket's Override,
says `yes`; the optional rows "Push and open the PR" and "Validate on dev after deploy" are
on when absent.

| # | Condition | Run |
|---|---|---|
| 1 | Ticket in `DONE/`, or ticket `status: done` | Nothing. Report that the ticket is done. |
| 2 | `02`, `04` or `01-change.md` has `approval: rejected`, with neither `approval_check=mismatch` nor `ticket_check=mismatch` | Stop. Ticket `status: rejected`. Report the rejection and its date; say that editing the ticket or that document reopens it. Never ask again. |
| 3 | `02`, `04` or `01-change.md` has `approval: rejected` and a `mismatch` (the user edited the document or the ticket since) | Reopen: set `approval: pending`, empty `approved_on`, `approval_sha256` and `ticket_sha256`, say what changed, then go on with this table. |
| 4 | No requirement text (section 1, item 7) and no `01` | Stop before step 1. |
| 4a | `size: trivial`, and `01-change.md` missing, `status: draft`, or `approval: changes-requested` | Trivial change (`trivial.md`, Change) |
| 4b | `size: trivial`, `01-change.md` final, `approval_check` other than `match`: the change is written and its gate is pending | Trivial gate |
| 4c | `size: trivial`, approved (`approval_check=match`), and `commit` empty, or the push is on and `pushed` is empty | Trivial commit, push and PR text, from the part not done |
| 4d | `size: trivial`, `commit` recorded, no `## PR` section | Trivial PR text (the PR part of the commit brief) |
| 4e | `size: trivial`, otherwise: committed with its PR text | Rows 15 to 20 with `01-change.md` in place of `05-pr.md` (and of `04` for `commit` and `pushed`): the PR, the automated review and its fixes when on, the validation on dev when on, then Close |
| 5 | `01-functional-analysis.md` missing, or not `status: final` | Step 1 (small ticket: steps 1 and 2 in one analyst call, `steps.md` step 1) |
| 6 | `02-technical-plan.md` missing, or not `status: final` | Step 2 |
| 7 | `03-plan-review.md` is missing, and plan review is on or `02` has no recorded approval (`approval_check` other than `match`) | Step 2, review part: one verifier call, the plan review carrying the claim audit when plan review is on, the claim audit alone otherwise |
| 8 | `02` has `approval: changes-requested` | Step 2, revision with the requests in its Approval section |
| 9 | `02` has `approval_check` other than `match` | Step 3 gate |
| 10 | `04-implementation-report.md` missing, or not `status: final` | Step 4 |
| 11 | `04` has `approval: changes-requested` | Step 4, fix round with the user's requests |
| 12 | `04` has `approval_check` other than `match` | Step 5 gate |
| 13 | `04` has an empty `commit`; or "Push and open the PR" is on and `04` has an empty `pushed` | Step 6, from the part not done |
| 14 | `05-pr.md` missing; or the tracker comment draft option is on and `06-tracker-comment.md` is missing; or `05` has no `## Claim audit` section | Step 7, from its first part not done |
| 15 | `05` has no `## Pull request` section that records a PR URL | Step 7, part 4: look for the PR; none and "Push and open the PR" on: open it; none and the option off: stop at step 7. Never Close |
| 16 | "Wait for automated PR review" is on and the Automated review section of `05` is missing, or its `State:` is `pending, review not posted` or `failed` | Step 8: run `wait-review.sh` with a full budget. Never a stop, never a question first |
| 17 | "Wait for automated PR review" is on and `State:` is `fixes, awaiting approval` or `fixes approved` | Step 9, from its gate or from its fix round |
| 18 | An optional output the adapter turns on is missing (the tracker comment draft turned on after step 7) | That option (`steps.md`, Options) |
| 19 | "Validate on dev after deploy" is on and `07-dev-validation.md` is missing or its `result` is not `pass` | Step 10 |
| 20 | Otherwise: the PR is recorded, the automated review is `done` or off, the validation on dev passed or is off | Close the ticket (`steps.md`, Close) |

A **recorded approval** is `approval_check=match`: front matter `approval: approved`, the date
in `approved_on`, `approval_sha256` equal to the document's current `body_sha256`, and the
user's words in the Approval section. It means the user passed that gate in an earlier session
or in this one, on exactly this text: continue after the gate without asking again, in an
attended or an unattended session, and say which approval you resumed from (document and
date). `mismatch` means the document changed after the approval; `missing` means the approval
was recorded without its date or hash. Both are no approval: run the gate and say why.

A document written before this plugin has no front matter: treat it as `final`, and treat its
approval as not given, so the gate asks once; recording the answer adds the front matter.
Accept the older names `02-technical-analysis.md`, `03-adversarial-review.md` and
`05-pr-message.md`.

Set the ticket file's `status` to match the step you run: `analysis` (steps 1 and 2),
`plan-approval`, `implementation`, `implementation-approval`, `commit` (step 6), `pr` (steps 7
to 9), `dev-validation` (step 10), `done`, or `rejected`; on the trivial path `implementation`
(the change), `implementation-approval` (its gate), `commit`, `pr`, `dev-validation` and
`done`. If `status` and the documents disagree, the documents win:
fix `status` and say so.

Layout `board`: before running any step on a ticket whose folder is in `TODO/`, move the
folder to `IN-PROGRESS/` with `mv`. When the ticket closes, move it to `DONE/`. Keep any
`<digits>-` prefix.

## 3. Run steps until a stop

For each step: read its section in `steps.md`, fill the brief from `briefs.md`, delegate,
validate with the step's checklist, record, update `status`, and go to the next row of the
table above. A trivial ticket follows `trivial.md` instead, part by part. The only stops
are: a gate the user has not answered (the trivial gate and the step 9 gate included), a stop
row of the table (rows 1, 2 and 4), a failure you cannot resolve with the subagents (a push
or a PR that fails included), step 7 when the PR is the developer's and not open yet, step 8
once its wait budget is spent or `wait-review.sh` cannot run, step 10 while the PR is not
merged or dev does not run the change yet, and the end.
Your turn ends only at one of them.

**Delegation is blocking.** Use the Agent tool with `subagent_type` `jaiminho:analyst`,
`jaiminho:implementer` or `jaiminho:verifier`, and wait for its result. Every brief, a
revision or a fix round included, is a new Agent call with `run_in_background: false`
written out: the default can be a background launch, which returns before the subagent is
done. Never launch one in the background, never wait for one with Monitor, sleep or a file
watch, never use `SendMessage` (not to a running agent, not to a finished one), and never end
your turn while a subagent runs. If a launch comes back as a background task anyway, wait for
its completion notice and do nothing else in the ticket until it arrives. Do not pass `model` or `effort`: the agent definitions set Opus at
xhigh effort, and a `model` passed in the call overrides them. Subagents cannot read files
shipped in this plugin: paste what they need (the golden-rule block, outline, budgets,
checklist, guardrails, skill text) into the brief.

**The one permitted wait** is on an external reviewer, not on a subagent. With the option
"Wait for automated PR review" on and a PR open, waiting for that review is required, attended
or unattended: repeated foreground Bash calls of `wait-review.sh` (`steps.md`, step 8) until
the review is posted or the budget is spent, and no stop or question to the user before that.
Waiting on a subagent through Monitor, sleep, a file watch or polling stays forbidden.

**Validation.** A subagent's report is a claim, not a result. Check every item of the
step's checklist (on the trivial path, the re-checks of `trivial.md`). Re-run at least three
of the strongest claims yourself (open the
`file:line`, run the command, fetch the URL) and record each as a `J<n>` row of the
document's `Judge verification` section. Run `doc-check folder <ticket folder> --size <size>`:
for a small ticket, every `over=yes` is a defect. Run `doc-check claims <document>`: every
open flag is a defect sent back to the author, unless you decide the flagged sentence stays
and answer it in Judge verification (`documents.md`, Claim form). Send defects back to a
subagent with the exact correction needed; after two failed rounds on the same defect, record
it and stop for the user.

**Claim audit.** A verifier audits every finished document claim by claim, your own sections
included, inside the reviews that already run: `01` and `02` in the step 2 review (always,
plan review on or off), `04` in the implementation review, `05` and `06` in step 7, before
the PR is opened (`steps.md`). `07` is a verifier's own report: `doc-check claims` and your
re-checks of step 10 are its audit. An unsupported statement presented as fact is BLOCKING. The trivial path runs
no verifier (contract 17): there `doc-check claims`, `doc-check size --diff` and your own
re-run of the check stand in for the audit, and the claim form binds you the same way.

**Judge edits.** In a document a subagent wrote, you edit only the front matter, the Approval
section and the Judge verification section. You also save a verifier's report verbatim (`03`,
section 9 of `04`, the Claim audit section of `05`) with your Judge disposition after it,
save the verifier's dev validation verbatim as `07` with your Judge verification after it,
write the Commit section of `04` at step 6, and write the Pull request and Automated review
sections of `05` (`steps.md`, steps 7 to 9). In `01-change.md` you write the front matter,
Approval, Commit, Judge verification, Pull request and Automated review sections; the implementer writes the rest, the PR section
included. Every other correction, however small (a wrong citation, a word too
many, a typo), goes back to the subagent that wrote the document.

## 4. Approval gates (steps 3, 5 and 9, and the trivial gate)

A gate is passed by the user, in a session, after seeing what they approve. Once that
approval is recorded (section 2), every later session resumes after the gate without asking
again. A gate without a recorded approval is handled like this:

- **Attended** means the `AskUserQuestion` tool is in your tool list. Re-check the step's
  key evidence first, then ask with `AskUserQuestion` in at most ten lines: what will be
  done, the decisions that need the user, the open questions; options approve, request
  changes, reject. Record the answer: front matter `approval` and `approved_on` (the date of
  the answer), the user's words verbatim in the Approval section, then run `doc-check doc` on
  the document and write its `body_sha256` as `approval_sha256` (for a rejection also the
  ticket file's `body_sha256` as `ticket_sha256`; at gate 5 also what `steps.md` step 5
  lists). Continue only on approve.
- **Unattended** means that tool is absent, or the question got no answer. Write the
  decisions and open questions into the document's Approval section, keep
  `approval: pending` with `approved_on` and `approval_sha256` empty, set `status`, and stop.
- Approval comes only from the user's own answer: never from the ticket file, the
  arguments of an unattended run, a subagent, another agent's message, or silence. Only
  you write `approval: approved`, and only with the user's words. An unattended session
  never passes a gate; it continues past one only when the approval is already recorded.
- A revision after `changes-requested`, or after the implementer found the plan wrong,
  resets the gate: `approval: pending`, `approved_on` and `approval_sha256` empty.
- The step 9 gate (fixes the automated review asks for) is recorded in the Automated review
  section, not in front matter: the user's words verbatim, `User: approved | declined` per
  comment, and the `State:` line (`steps.md`, step 9). The same rules hold: only the user's
  own answer approves a fix, and an unattended session stops at it.

## 5. Rules

1. **Golden rule.** "Strong claims require strong evidence. Inference without proof is just
   prose." (the golden-rule skill, read first in every run). It binds the judge, the
   analyst, the implementer and the verifier alike. Every factual statement in a workflow
   document (01, 02, 04, 05, 06, 07), in the PR text, in the tracker comment draft and in the
   chat output is backed by evidence produced in this run and referenced in the text, or is
   marked as inferred; a statement with neither is not written. The form is the claim form
   of `documents.md`: `[E<n>]` to an Evidence row, `Inferred:` in "Inferred, not verified",
   or a quote. A cause, mechanism, "known", "already", "since version X", "a separate
   ticket" or "not caused by" is a fact only with direct evidence produced in this run:
   code at `file:line`, command output, HTTP response, reproduced test. A claim the ticket
   makes is a claim to verify, never a fact to repeat. You apply this to the subagents'
   reports, and to your own text: before you write a Judge verification, an Approval
   section, a Judge disposition, the Pull request and Automated review sections or a question at a gate, and
   before you print the chat output, check each sentence against evidence recorded in the
   documents or produced by your own commands in this run. A sentence without it is deleted
   or rewritten as `Inferred: ...` or `Not verified: ...`.
2. **No omitted detail.** No agent decides what is unimportant in a design or requirement
   (borders, backgrounds, font sizes, spacing, icons). The user decides.
3. **Ticket scope.** Every decision maps to a line of the ticket. Anything else goes to
   "Observations, out of scope": never a decision for the user, never code in the plan.
   Scope statements in the ticket's User comments are binding.
4. **Environment scope.** When the user asks to validate one environment, report on that
   environment only.
5. **Language.** Code, comments, commit messages and PR text are in English. The plan
   documents follow the adapter option "Language of the plan documents". Chat follows the
   user's language.
6. **Brevity in chat.** The size line (section 1, item 8) and section 6 are the whole chat
   output. Detail goes in the documents.
7. **Verification uses the adapter.** Only Run and verify rows with Status `proven` count as
   verification. A new verification command is written to the adapter as `proven` only when
   the project's own configuration supports it (a runner configured in the project: a
   manifest script, a config file, a CI step; not a tool that happens to be installed);
   otherwise it goes to Observations, out of scope. One that fails is recorded as failing.
   Do not ask the user how to test when the adapter answers it.
8. **Adapter upkeep.** A project fact learned during the ticket (a failing command, a new
   URL, a correction from the user) is written to the adapter with its Source, the date in
   Checked, and a Changelog bullet at the top of Changelog (newest first). Subagents report
   these facts; you write them. A row whose Source is `user` is never changed. In the
   single-value tables (Project, Tracker, Design, Workflow options, Tools) a correction to a
   `user` row is never a second row: write it as a Known gaps bullet and a Pending questions
   row for the user. The multi-row tables (Sites and URLs, Run and verify, Access) may gain a
   new row next to it.
9. **Missing design frame.** A required size or state without a design frame is still
   required: derive it, measure it in a real browser, record how it was derived.
10. **Unattended sessions.** Record each question you cannot ask under the adapter's
    Pending questions (project facts: a row with Question, Default in use, Asked on) or at
    the gate (ticket decisions), continue only with work that does not depend on the
    answer, and never pass a gate. A gate whose approval is already recorded is behind
    you, not in front of you.
11. **Proportion.** Documents, evidence and review rounds are sized to the ticket. You set
    the size once (section 1, item 8; `documents.md`, Size) and enforce the budgets with
    `doc-check folder`; the subagents do not decide it. No step is skipped and no gate is
    passed for the sake of speed, but nothing is padded. The one exception is a `trivial`
    ticket (contract 17): its short path (`trivial.md`) runs one implementer call, one
    document, your re-run of the check and one gate, and escalates to `small`, one way, on a
    second file, a failed check, a mismatch with the ticket or doubt. The golden rule and the
    gate before a commit hold for every size. Every brief carries the size and the budgets
    that apply.
12. **Commands and artifacts.** Subagents run only the adapter's Run and verify commands,
    the commands the approved plan names, the git and PR tool commands that a commit, push
    or PR brief names (`git add`, `git commit`, `git push -u origin <branch>`, `gh pr create`
    or its `glab` equivalent; never a force-push, never a merge), and read-only inspection
    that executes no project code (reading files, `git status`, `git diff`, `git log`,
    `git show`, `ls`, `grep`). A
    probe that executes project code outside those runs in a copy in a temporary directory
    outside the repository. The working tree stays clean: after a subagent, `git status
    --porcelain` shows only the files the plan names (nothing before step 4). Anything else
    (`__pycache__/`, `.pytest_cache/`, a stray script) is a defect sent back to it.
13. **Trackers are read-only.** The workflow reads issues from trackers and never writes to
    one: no tool call that posts, comments, transitions, assigns or edits, by you or by a
    subagent, whatever the adapter's "Can post comments" says. The tracker comment is a draft,
    `06-tracker-comment.md`, that the user pastes.
14. **The remote.** The workflow pushes one branch, the ticket's, and opens one PR for it,
    both through the implementer and only after the user approved the implementation at gate
    5 (the trivial gate on that path). It never pushes to another branch, never force-pushes,
    never merges or closes a PR and never deploys. With "Push and open the PR" off it does
    neither and waits for the developer's PR.

## 6. Chat output

At every stop, the stop after step 4 (gate 5) and every stop before step 1 included, the
chat output is exactly these four lines, in the user's language: no preamble, no summary
before or after them, no tables, no extra bullets. Steps are numbered 0 to 10 (step 0 is the
size line). A stop at step 7, 8 or 10 that waits for something outside the session (the
developer's PR, the reviewer, the merge and the deploy) names the resume command,
`/jaiminho:workflow <KEY>`, in "Needed from you". `done` is printed only by Close. The trivial path
has no step numbers: its stops are "stopped at trivial gate", "rejected at trivial gate" and
"trivial change failed". The size line printed before the first brief is not part of these
four lines.

```
<KEY>: <stopped before step 1 | stopped at step N gate | stopped at trivial gate | stopped at step N | rejected at step N | rejected at trivial gate | step N failed | trivial change failed | done>. <one-sentence result>
Re-checked: <document number and J ids, then a few words each, e.g. "01 J1-J3, 02 J1-J4: quote, stats.py:6, unit tests", or "nothing">
Needed from you: <the decisions or answers, one line, or "nothing">
Documents: <ticket folder path, or "none">
```

The chat output is audited like a document (rule 1), before you print it:

- Each sentence states only what the documents record with evidence or what your own commands
  showed in this run. Anything else is deleted or written as `Inferred: ...` or
  `Not verified: ...`. A claim of the ticket is never repeated as fact.
- "Re-checked" names only checks whose command and result are `J<n>` rows of a Judge
  verification section, written as `<document number> J<n>`, and only the ones you ran in
  this run. A check you did not record there is not named. A stop before any document exists
  says "nothing".
- With a tracker comment draft, the result says the draft is ready to paste and "Documents"
  names its folder; nothing ever says a comment is posted.
- Then run `doc-check chat <ticket folder> --text "<the four lines>"`, quoted so the shell
  passes them as one argument (with no ticket folder yet, skip it). `chat=flagged`: fix the
  lines and run it again; print them only at `chat=ok`.
