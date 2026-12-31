# Steps and validation checklists

Every step has the same shape: **Brief** (template in `briefs.md`), **Demand** (what the
subagent must return), **Re-check yourself** (what the judge runs, not reads), **Record**
(what the judge writes), **Next**. `doc-check` is `python3 ${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py`.

Common to every step:

- Before the first brief, collect the shared context once: the ticket file verbatim, the
  tracker issue (title, description, acceptance criteria, comments) fetched through a read
  tool of any tracker tool this session has, the adapter rows the step needs, and today's date
  (`date +%F`). If the tracker cannot be read, say so in the brief and in the document. Never write
  to a tracker (SKILL.md rule 13).
- Size (rule 11): the class, its reason and the caps go in every brief. A `trivial` ticket runs
  `trivial.md` instead of these steps. A `small` ticket gets one analyst call for steps 1 and 2.
  `small` and `standard` run every other step, gate, check and re-check. After steps 1 and 2,
  look at the class again (SKILL.md section 1, item 8, Changing the class).
- **Verifier rounds**: one per review, at every size. One more, on the changed parts, only after
  an accepted BLOCKING finding is fixed; its report goes after the first. Then record what is
  still open and go on to the gate. A LOOSE finding is fixed by the author and confirmed by
  `doc-check claims`, never by a round. Findings on your own sections you fix yourself.
- If the ticket's "Tools for this ticket" names another bundled skill (pragmatic-mode,
  drupal-expert), read `${CLAUDE_PLUGIN_ROOT}/skills/<name>/SKILL.md` and paste the parts that
  apply to the role into the brief.
- Every brief is one new blocking Agent call (SKILL.md section 3). Every report must contain
  the report block from the agent definition. A report without evidence rows for its claims
  fails validation.
- After each subagent: `doc-check folder <ticket folder> --size <size>`. `over=yes` on a document
  it just wrote goes back to its author once, with the number to reach; still over, record it in
  Judge verification and go on. `doc-check claims` on each document it wrote: every open flag goes
  back to the author with the flag line, unless you decide it stays, and then you answer it in
  Judge verification (`documents.md`, Claim form). Then `git status --porcelain` in the
  repository: before step 4 it shows nothing the subagent created, from step 4 only the files the
  plan names and the user's untracked ones. Anything else goes back to the subagent that made it.
- **Your own text** (SKILL.md rule 1): Judge verification, Approval, Judge disposition, Automated
  review and the question at a gate are written in the claim form. Each re-check you run is a
  `J<n>` row (Kind, Source, Result, Verdict); each of your sentences cites `[E<n>]` or `[J<n>]`,
  or starts with `Inferred:` or `Not verified:`, or is deleted. Run `doc-check claims` last, after
  your final edit, and record its verdict only (`claims=ok`, or the flags and how each is
  answered), never row or word counts. An open flag in your own text is yours to fix.
- After each step, write the adapter facts the subagent reported (rules 7 and 8), each with a
  Changelog bullet `- YYYY-MM-DD: <change> (<KEY> step <n>)`. Then lint the adapter:
  `python3 ${CLAUDE_PLUGIN_ROOT}/bin/adapter-lint.py <adapter path>`. Exit 1: fix what you wrote
  until it exits 0; a finding in a row you did not touch goes to the final report. Exit 2: report
  its message.

## New round (resume row 1)

A ticket came back: a QA return, a reopened issue. The current round is always at the top of
the ticket folder; an earlier one is archived whole in `round-<n>/`. The new round runs the same path,
gates included, on what came back only. `new-round` is
`python3 ${CLAUDE_PLUGIN_ROOT}/bin/new-round.py`; when it exits 3 or 4, stop with its reason. Every stop
here prints the four lines of SKILL.md section 6 and nothing else.

### Part 1: whether

The user decides. `new-round check` says what their words do (`action=`, SKILL.md section 1, item 6); the
tracker (its status, history or comments, or that it cannot be read) never opens a round, and never prevents or
questions one.

**What the tracker shows**: a comment newer than `since` that asks for something or reports a defect (the user's
own delivery note does not), or a status that says, by name or history, that it was sent back. One that is only
not "done" does not say so: a ticket closes here before QA. `new-round check` prints `since` before the round
opens; `unknown`: use the `approved_on` of its last document; without one, the newest date that its documents
state; without any, every comment counts.

- **Text that opens a round, or a new round chosen for work in progress**: `new-round open <ticket folder>
  --reopened`, attended or not, then part 2. The current round is archived as it is; one that holds nothing only
  moves the number on. Opening is not an approval: the gates still come.
- **No text, on a finished ticket, attended**: always one question, with options open round <n + 1>, or leave it
  done. It quotes what came back, with author and date, or says that the tracker shows nothing, or that it cannot
  be read. A yes runs the same `open --reopened`, then part 2; otherwise the stop is `done`.
- **No text, on a finished ticket, unattended**: never open. The stop is `stopped before step 1` with what came
  back, or `done` and that the tracker shows nothing or cannot be read. "Needed from you" is always
  `/jaiminho:workflow <KEY> reopened: <what came back>`.

### Part 2: what came back

Right after `open`, add to the end of the ticket file (the words that item 6 adds later go in
the same section):

```
## Round <n> (<YYYY-MM-DD>)

> <each tracker comment that came back, verbatim>   (comment <id>, <author>, <date>)

> <the user's words, verbatim>   (user, <date>)

1. <one item per thing asked>
```

Only what came back, with no item that no quote states: it is the whole requirement of the round.

Words that only say that the ticket is reopened ("reopened", "QA returned it"), or none (a session died after
`open`), do not say what to do. Unless the section already does, that comes from the tracker comments of part 1.
Without one, never infer it.
Attended: ask the user what came back, and quote the answer. Unattended: write no section and stop before
step 1; "Needed from you" is the command with what came back.

The automated review of the earlier round is archived with its `05-pr.md`: its open comments are not items of
this round. On the same PR, this round's own wait (Options) reads them again.

### Part 3: branch and base

Before the size look and step 1, so that the analysis, the measurements and the change run on the same
code. Again at step 4 or the trivial Change, unless `04` or `01-change.md` records `branch`. Safe to
repeat: a branch of the round that exists is switched to, not created.

`new-round check` prints `last` and `last_branch`. Then `git fetch origin` and
`python3 ${CLAUDE_PLUGIN_ROOT}/bin/pull-request.py find <last> --repo <repository>`:

| Earlier work | Branch of the round |
|---|---|
| `state=merged` | New: `<last_branch>-r<n>` (it replaces an `-r<m>` ending), `git switch --no-track -c <branch> origin/<the adapter's PR target>`. That target must contain `merge_commit` (`git merge-base --is-ancestor <merge_commit> origin/<target>`), or stop |
| `state=open` | The same branch and PR: `git switch <last_branch>`, then `git merge --ff-only origin/<last_branch>` |
| `last=none`, and the earlier rounds say `commit: none` | New, as step 4 names it, from `origin/<target>` |
| Anything else: closed, no PR, no commit recorded (`last=none`: an older ticket, a round archived in progress, or one with nothing to archive), a command failed | Stop before step 1 and ask where the earlier work is and which branch to start from. The answer goes in `## Round <n>` as a quote, and settles it on a resume |

- **Base**: the branch's HEAD before the round's first commit, so every diff shows this round only.
- **Uncommitted work**, while the round has no `01` or `01-change.md`, and before every switch. In the checkout
  to switch, and in an earlier round's worktree: tracked files with changes (`git status --porcelain
  --untracked-files=no`), or an untracked file that `files` of the round just archived names. Stop before step
  1, name them and touch nothing. "Needed from you": commit them on their branch, and say whether this round
  continues from it, or put them away (`git stash push -u -- <files>`); then run the command without text.
- Worktree per ticket on, in place of the first and third row's switch: the adapter's `proven` worktree
  command when it can take this branch; otherwise (none, or one that names the branch itself) `git worktree
  add --no-track -b <branch> ../<repo>--<KEY>-r<n> origin/<target>`. Then, in that worktree and in this
  order, or stop: it is on this branch, `git merge --ff-only origin/<target>`, its HEAD is
  `origin/<target>`. When the merge moved HEAD, what the command built or imported comes from old code:
  run those steps again, by the adapter's rows. For an open PR, the worktree that holds the branch (`git
  worktree list`), or a new one for it.
- **Work directory**: the checkout that holds the round's branch, ROOT or that worktree (on a resume, `git
  worktree list` names it). The size look, the `Repository:` line of the briefs, the measurements and
  `git status` use it.

## Step 1: Functional analysis (analyst)

**Brief**: "Analyst, step 1" with the outline of `01-functional-analysis.md`. A small ticket whose
`02-technical-plan.md` does not exist yet: "Analyst, steps 1 and 2" instead, one call that writes
`01` and then `02`. Validate `01` with this step's checklist, record its Judge verification and
set it final, then validate `02` from step 2's Demand on. A ticket escalated from trivial
(`01-change.md` with `status: escalated`): the brief also carries, under "Evidence from the trivial
attempt", the ticket's `size_reason` and the Evidence table of `01-change.md`, verbatim.

**Demand**:
- The requirement quoted verbatim from the tracker and from the ticket's User comments; a long
  one goes whole to `evidence/`, and `01` quotes the lines its FRs rest on.
- Every functional requirement and acceptance criterion cites the ticket line it comes from.
- Every design detail the ticket or design specifies is listed (element, property, value,
  source). A required size or state with no design frame has a derived value and the
  measurement that derived it.
- Current behaviour is measured, each fact with `[E<n>]` and its Evidence row.
- Every factual claim the ticket and its User comments make is in "Claims in the ticket",
  quoted, with a verdict (confirmed, refuted, unverified) and the evidence produced in this
  run; an unverified claim is never restated as fact anywhere else.
- Observations, out of scope, and open questions, when there are any: each question with the
  default in use, none resolved by the analyst.
- The claim form throughout (`documents.md`): `doc-check claims` clean, or each remaining flag
  one you decide to keep. Under the cap.

**Re-check yourself**:
- Open three or more `file:line` citations and run three or more of the commands or URLs
  the report lists as "Claims to re-check". Record matches and mismatches.
- Compare the quoted requirement with the tracker text and the ticket file, word for word.
- For each FR and AC, find the ticket line. One without a line moves to observations (sent
  back to the analyst: you do not edit the body).
- Look for decisions disguised as observations, and observations disguised as scope.
- Look for a ticket claim repeated as fact: in the requirement or comments, "known",
  "already", a cause, another ticket. It belongs in "Claims in the ticket" with its verdict.
- If the ticket names one environment, check that nothing reports on another.

**Record**: a `Judge verification` section at the end of the document: the `J<n>` table of
what you re-ran, the `doc-check claims` result, each flag you keep answered, corrections made
through the analyst. Front matter `status: final`. Its claim audit runs at step 2 with 02's.

**Next**: step 2.

## Step 2: Technical analysis, feasibility and plan (analyst, then verifier)

**Brief**: "Analyst, step 2" with the outline of `02-technical-plan.md`, the final `01`,
and the adapter's Run and verify rows. When `02` came from "Analyst, steps 1 and 2" (step
1), this brief is not sent; the Demand, the re-checks and the review part below run as
written.

**Demand**:
- A verdict per requirement (feasible, feasible with risk, not feasible) with evidence.
- The current implementation described with `file:line`, each fact with `[E<n>]`.
- Options: a small ticket gets exactly one, unless the ticket asks for alternatives; a
  standard ticket lists the options considered. The chosen design, and an ordered plan in
  which every step maps to an FR. No step without an FR. The plan names every file it
  changes.
- A test plan that covers every AC, using `proven` adapter commands, and naming the
  widths and states to check in a browser when the ticket touches a page.
- Deploy, cache and cross-site or cross-module effects, and rollback.
- Decisions for the user: only items that map to a ticket line.
- Front matter `approval: pending`, Approval section at the top. The claim form throughout.

**Re-check yourself**:
- Three or more claims re-run, as in step 1. Every "feasible" verdict must rest on
  evidence, not on the analyst's confidence.
- Each plan step maps to an FR, and each FR to a ticket line.
- Every AC has a check in the test plan that would fail if the change were missing.
- The plan does not change anything the ticket's User comments put out of scope.

**Judge verification first**: write the Judge verification section of `02` (J table, `doc-check
claims` result, flags answered) before the review below, so the review audits it.

**Review part**, always one verifier call, which audits the claims of `01` and `02`, the judge's
sections of both included:
- With the adapter option "Plan review by an independent agent (step 2)" `yes`, or a ticket that
  asks for it: brief "Verifier, plan review", which carries the claim audit. Otherwise: brief
  "Verifier, claim audit" on `01` and `02`.
- Paste the `doc-check claims` output of both documents into the brief. Save the report verbatim
  as `03-plan-review.md` and add a `Judge disposition` section: each finding accepted or rejected,
  with the reason and evidence. Send the accepted findings on the analyst's text, for `01` and
  `02` together in one call, to the analyst ("Analyst, revision"), then re-check the changed
  sections and run `doc-check claims` again. The revision records in the Change log of `02` how
  the plan changed. With no accepted finding on the analyst's text, no revision runs.

**Record**: `Judge verification` in `02`, updated with the re-checks of the revision (each a
`J<n>` row). Front matter `status: final`.

**Next**: step 3.

## Step 3: User approval of the plan (gate)

Runs only when `02` has no recorded approval (`doc-check doc` prints `approval_check=match`
when it has one). With one, the gate is already passed: status `implementation`, go to step 4.

Before asking, re-run two or three of the plan's key facts yourself, add each as a `J<n>` row
of Judge verification, and cite them in the Approval section ("Re-checked by the judge before
asking: [J4] ..."). Then `doc-check claims` on `02`: the Approval section and the question are your
text (Common).

Attended: show the summary and ask, as in SKILL.md section 4. Record in `02`:
`approval: approved | changes-requested | rejected`, `approved_on` (the date of the answer),
the user's words verbatim in the Approval section, each decision the user made (D-1, D-2,
...), and, for approved or rejected, `approval_sha256` (the `body_sha256` that `doc-check doc`
prints after you wrote the Approval section; the front matter and judge sections are not part
of it).

- `approved`: status `implementation`, go to step 4.
- `changes-requested`: go back to step 2 with the user's requests verbatim, in a new Agent
  call ("Analyst, revision"). After you validate the revision, set `approval: pending` and
  empty `approved_on` and `approval_sha256` (the user's earlier words stay in the Approval
  section): the revised plan goes through this gate again.
- `rejected`: also write `ticket_sha256` (the ticket file's `body_sha256`), ticket status
  `rejected`; stop and report. Later runs stop at the same place (SKILL.md section 2, row 2)
  until the user edits the ticket or `02`.

Unattended: write the pending decisions and questions into the Approval section, keep
`approval: pending`, status `plan-approval`, and stop.

## Step 4: Implementation with tests (implementer, then verifier)

**Before the brief**:
- Read `${CLAUDE_PLUGIN_ROOT}/references/regression-guardrails.md`. Paste its section
  "Before declaring a risky change done" into both the implementer and the verifier briefs,
  and the numbered lessons that apply to this change.
- Branch: follow the adapter's "Branch naming". Worktree per ticket (adapter option): use
  the adapter's `proven` worktree command if it has one, otherwise
  `git worktree add -b <branch> ../<repo>--<KEY> <default branch>`. The plans dir stays in
  the main checkout (`plans-dir.sh`); the documents keep going to the ticket folder there.
- Note the base commit (`git rev-parse HEAD` on the base branch).
- From round 2 on, branch, worktree and base come from New round, part 3, not from the two items above.
- `git status --porcelain --untracked-files=no` in the work directory prints nothing, or only files
  the plan names when an earlier attempt left them (`04` exists, or `02` records a "Plan change
  needed" line). Anything else is the user's uncommitted work: stop, `step 4 failed`, and name the
  files, touching nothing.
- The user's untracked files (`untracked:` of `04` on a resume, else `untracked=` of `doc-check size
  <ticket file> --diff --repo <work directory>`, less what an earlier attempt created) are never
  edited, put in `files` or committed. A plan that needs one is the same stop.

**Brief**: "Implementer, step 4" with the approved `02`, the decisions from its Approval
section, and the outline of `04-implementation-report.md`.

**Demand**:
- Every plan step implemented, or reported as not done with the reason.
- Tests added or updated, including at least one edge case, and their output.
- The `proven` adapter checks for the touched files, with their output.
- Each AC with its own evidence (before and after when measurable).
- Browser checks at every required width and state when the ticket touches a page, with
  the measured viewport.
- The regression checklist answered item by item; items that do not apply share one line.
- Deviations from the plan: none, or each one reported. A deviation that changes scope or
  design goes back to the user at step 5; it is never accepted silently.
- The claim form throughout, and the clean tree of the brief.

**The plan is wrong.** When the implementer stops because the plan is wrong or incomplete,
do not patch the plan and do not let the implementer go on. Write in the Approval section of
`02` a line `- Plan change needed (implementer, step 4, <date>): <finding, verbatim>`, set
`02` to `approval: changes-requested` with `approved_on` and `approval_sha256` empty, and go
back to step 2 ("Analyst, revision" with that finding), then gate 3. Step 4 starts again after
the new approval.

**Re-check yourself**:
- `git status --porcelain` and `git diff --stat <base>`: every changed file maps to a plan step.
  Any other file, `untracked:` aside, is a defect.
- Re-run the test command and at least two AC checks yourself.
- Confirm that each new test fails without the change when the report claims so (ask the
  verifier to prove it if you cannot).

**Judge verification first**: write the Judge verification section of `04` (J table, `doc-check
claims` result, flags answered) before the verifier brief, so the review audits it.

**Independent verification**: brief "Verifier, implementation", which carries the claim audit of
`04`, its Judge verification included, with the `doc-check claims` output of `04` pasted in. Append
the report verbatim to `04` as section "Independent verification", then a `Judge disposition` per
finding. Send the accepted findings on the code or the implementer's text to the implementer in
one new Agent call ("Implementer, fix round").

**Record**: `Judge verification` in `04` updated with the re-checks after the review, front
matter `status: final`, `approval: pending`, `branch`, `base`, `head` (HEAD now), `files` (the
`diff_file=` names of `doc-check size <ticket file> --diff --repo <work directory> --ignore
"<untracked>"`, comma separated, not `git status` ones). No file changed: `files` empty and, only
when `commit` is empty, `commit: none`, which a later change empties.

**Next**: step 5.

## Step 5: User approval of the implementation (gate)

Runs only when `04` has no recorded approval. With one, the gate is already passed:
status `commit`, go to step 6.

Before asking, re-run yourself: the test command, `git diff <base> -- <files>` (the full
diff, not only `--stat`), and one or two AC checks. Add each as a `J<n>` row of Judge
verification and cite them in the Approval section of `04`, then `doc-check claims` on `04`.

Attended: show what was delivered, the open findings, and deviations; with "Push and open the PR"
on, say that approving also pushes the branch and opens the PR; ask. Record as in step 3, in
`04`, and on approve also `tree_sha256`: what `doc-check tree <repository> -- <files>` prints for the
working tree the user just approved.

- `approved`: status `commit`, go to step 6. `files` empty: no `tree_sha256`. `commit: none`: no
  step 6 or 7; run the options that apply, then Close.
- `changes-requested`: fix round with the user's requests verbatim, then a verifier round on the
  changed parts, each a new Agent call. After you validate them, record as in step 4 and empty
  `approved_on`, `approval_sha256` and `tree_sha256` (the earlier words stay), then this gate
  again.
- `rejected`: on a review fix (`commit` recorded, `State: fixes pending`) never write it: Fixes
  pending, part 3 (Options). Otherwise `ticket_sha256` and ticket status `rejected` as in step 3;
  stop and report.

Unattended: record the pending items, keep `approval: pending`, status
`implementation-approval`, and stop.

## Step 6: Commit (judge, one script)

`python3 ${CLAUDE_PLUGIN_ROOT}/bin/commit-approved.py <04> --repo <repository or worktree>
--message "<message>"`. No brief and no subagent. The message follows the adapter's "Commit
message convention", in English: one subject line, and a body only when that convention
requires one. A review fix adds `--follow-up`; Fixes pending (Options) answers its refusals first.

The script refuses unless the approval, the branch and `tree_sha256` still match, commits
exactly `files`, checks that the commit holds the approved content, and writes `commit`, `head`
and the Commit section of `04`. Its output is the check: re-run nothing.

- Exit 0: status `pr`, go to step 7 in the same turn.
- Exit 3 or 4 with a reason that says to run the gate again (the document or the files changed, a
  name in `files` is no file): correct what it names, set `04` to `approval: pending` with
  `approved_on`, `approval_sha256` and `tree_sha256` empty, say why, and run the step 5 gate again.
- Any other reason (another branch, other staged files, a rejected commit): stop, `step 6 failed`,
  with the script's reason. Never bypass a hook.

**Legacy `04`** (approved before `files` and `tree_sha256` existed): when `git status
--porcelain -- <the plan's files>` shows them modified, fill both keys (steps 4 and 5) at a new
step 5 gate, then commit as above; otherwise they are already committed: record the current
`git rev-parse HEAD` as `commit` and `head`.

## Step 7: PR text (judge)

1. **Write `05-pr.md`** yourself (outline in `documents.md`) from the approved `04` and the
   diff: a title, 1 to 3 bullets of what changed, the ticket link, and "For QA" only when someone
   must act (a deploy step, an open item the user has not accepted). No test report, no
   rationale, no evidence, no list of files.
2. **Check it once.** `doc-check pr <05> --size <size> --repo <repository> --rev <commit>` must
   print `pr=ok`. Then read the text once against `git show <commit>` and `04`:
   - Does each bullet match something in the diff?
   - Is a relevant change missing?
   - Is an open item of `04` that needs action missing, or a failure presented as accepted?
   Fix the sentence that is wrong and re-read only that sentence. There is no second round.
   **Not here:** no subagent, no test, no browser, no re-run of a command of `04`, no review of
   style. The code was verified at step 4 and the script proved the commit equals it. A doubt
   about the code itself is not settled in the PR text: stop, `step 7 failed`, and name it, so
   the user decides whether step 4 reopens.
3. **Tracker comment draft**, only with that option on (adapter Workflow options or ticket
   Overrides): brief "Analyst, tracker comment", then "Verifier, claim audit" on `06` alone,
   saved verbatim as its `## Claim audit` section with a `## Judge disposition`; accepted findings
   go back to the analyst once. It is a draft for the developer to paste. Never post it (SKILL.md
   rule 13).

**Record**: `05-pr.md`, and `06` when the option is on. Status `pr`.

**Next**: the PR, the options, then Close.

## The PR (resume row 15)

`python3 ${CLAUDE_PLUGIN_ROOT}/bin/pull-request.py <find | open> <04 or 01-change.md> --repo
<repository or worktree>`, GitHub only. "Push and open the PR" `yes`: `open`, with `--base <the
adapter's PR target>` and `timeout: 600000`; it pushes `head` and opens the PR with the text of step
7, or reuses the open one. Otherwise `find`. When the user asks you to push and open the PR, write
`Push and open the PR: yes` in the ticket's Overrides and run `open`.

- `contains_head=yes`: write `PR: <URL>` in the Automated review section of `05-pr.md` (on the
  trivial path, of `01-change.md`) and go on.
- Anything else: keep `status: pr` and stop, `stopped at PR`, with the script's reason or that no
  PR holds `head`. "Needed from you": push and open the PR, then the resume command, or say that this
  ticket has no PR.
- The user's own words, never yours, settle what the script cannot, for this `head` only: write
  `PR: <URL or none>, "<the user's words>", <date>, head <hash>` and go on. `none` has no wait.
- A new round whose `open` refuses and names commits of an earlier round, or whose `find` finds no PR when
  the round kept an earlier round's branch: run `find` on that round's document too (in the newest
  `round-<m>/` with a commit). `state=merged`: that PR was merged (squashed) in the meantime. The same
  stop, and never a rebase of yours. "Needed from you" is then: move this round's commits onto
  `origin/<target>` on a new `-r<n>` branch, push it, open the PR, then run the resume command and give
  the PR's URL when it stops here (the moved commit has another hash).
- A new round on a PR that was open already: the script leaves the PR's text alone, so the last stop asks
  the user to add this round's bullets of the PR text to it.

## Options (adapter Workflow options, or ticket Overrides)

- **Tracker comment draft (after step 7)**: part 3 of step 7. When the option is turned on
  after step 7 closed, run that part now. The draft is never posted; the chat says it is ready and
  where it is.
- **Wait for automated PR review** (`yes`): runs on the PR of the part above. In chat this is
  "automated review", never a step number. You write its lines in the Automated review section, in
  the claim form.
  - **Wait, attended or unattended.** This is the one permitted wait (SKILL.md section 3). The
    budget is the ticket's Overrides line `Max wait for automated PR review: <minutes>`, else the
    adapter's Workflow options row of that name, else 10 minutes. Each wait is one foreground Bash call
    with `timeout: 600000` (never in the background, never with sleep or Monitor):
    `bash ${CLAUDE_PLUGIN_ROOT}/bin/wait-review.sh <PR number or URL> --max-minutes <m>`,
    adding `--reviewer <login>` when the bot is not CodeRabbit (`coderabbitai[bot]`, the
    default). `m` is 9 while at least 9 minutes of the budget remain, then the rest.
    Repeat the call until it exits 0 or the budget is spent.
  - **Exit codes.** 0: the review is posted; the output lists the review state, the counts and
    the URLs. 3: this call's time ran out with the review still pending; call again while
    budget remains. 2, 4 or 5 (usage, no `gh`/`glab`, the PR cannot be read): write
    `State: failed, <date>` and the script's line in the section, keep `status: pr`, and stop
    as below with the fix in "Needed from you".
  - **Review posted (exit 0).** Read the review comments with the PR tool the adapter names
    (for example `gh api` on the PR's reviews, review comments and issue comments; the URLs
    the script printed). Record each comment, and a verdict on it (accepted or declined, with
    the reason), in the Automated review section, with `State: fixes pending, <date>`, or
    `State: done, <date>` when none is accepted.
  - **Fixes pending (resume row 14a).** While an accepted row lacks its follow-up commit:
    1. The Commit section of the document has a hash after the first that no row holds: write it,
       never `head`, in the rows it fixed.
    2. Else run step 6 with `--follow-up`, which commits the approved fix or records one already
       committed, then 1. A refusal that quotes a commit message: again, with exactly that message.
    3. It refuses with nothing to commit, no files, files changed or another branch: ask the user.
       - Yes: after `git switch <branch>`, if it was the branch, 2 again. Still refused: copy the
         document to `approved.md` beside it, "Implementer, fix round", a verifier round, the record of
         step 4, the step 5 gate, 2.
       - Rejected at that gate: put `approved.md` back over the document (`approval_check=match`
         again), then as No.
       - No: "Implementer, trivial restore" (`trivial.md`, Escalation) undoes a fix already made, then
         the row becomes declined, with the user's words.

    On the trivial path, Change, Gate and Commit of `trivial.md` replace those steps. Then
    `State: done, <date>` and the PR part for the new `head`, with no second wait.
  - **Budget spent.** Write `State: pending, review not posted, <date>`, the minutes waited
    and the script's `last observed` line in the section; keep the ticket at `status: pr`; and
    stop with the template of SKILL.md section 6, `stopped at automated review`, with
    the minutes waited, and "Needed from you" naming the exact resume command,
    `/jaiminho:workflow <KEY>`, to run once the reviewer has posted (a later run waits again
    with a full budget), or to say that no review will come: then write
    `State: done, "<the user's words>", <date>`.

## Close

Only when row 17 is reached. Status `done`. Layout `board`: move the ticket folder to `DONE/`.
Report the documents, the commit hash and the PR, if any, in the template of SKILL.md section 6.
