# Steps and validation checklists

Every step has the same shape: **Brief** (template in `briefs.md`), **Demand** (what the
subagent must return), **Re-check yourself** (what the judge runs, not reads), **Record**
(what the judge writes), **Next**. `doc-check` is `python3 ${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py`.

Common to every step:

- Before the first brief, collect the shared context once: the ticket file verbatim, the
  tracker issue (title, description, acceptance criteria, comments) fetched through any
  tracker tool this session has, the adapter rows the step needs, and today's date
  (`date +%F`). If the tracker cannot be read, say so in the brief and in the document.
- Size (rule 11): decide it once, before the first brief, as `documents.md` (Size) defines
  it, and put the size, its reason and, for a small ticket, the budgets in every brief. A
  `small` ticket gets one verifier round per review, a further round only for an accepted
  BLOCKING finding. Nothing is skipped: every step, gate, check and re-check still runs.
- If the ticket's "Tools for this ticket" names a bundled skill (pragmatic-mode,
  golden-rule, drupal-expert), read `${CLAUDE_PLUGIN_ROOT}/skills/<name>/SKILL.md` and paste
  the parts that apply to the role into the brief.
- Every brief is one new blocking Agent call (SKILL.md section 3). Every report must contain
  the report block from the agent definition. A report without evidence rows for its claims
  fails validation.
- After each subagent: `doc-check folder <ticket folder> --size <size>`; a small ticket's
  `over=yes` goes back to the author with the number to reach. Then `git status --porcelain`
  in the repository: before step 4 it shows nothing the subagent created, from step 4 only the
  files the plan names. Anything else goes back to the subagent that made it.
- After each step, write the adapter facts the subagent reported (rule 8): the row with
  Source and Checked, plus a Changelog bullet `- YYYY-MM-DD: <change> (<KEY> step <n>)` at
  the top of Changelog. A verification command becomes a `proven` row only when the project's
  own configuration backs it (rule 7). A correction to a `user` row of a single-value table
  (Project, Tracker, Design, Workflow options, Tools) is a Known gaps bullet plus a Pending
  questions row, never a second row; Sites and URLs, Run and verify and Access may gain rows.
  Then lint the adapter, as `${CLAUDE_PLUGIN_ROOT}/skills/onboard/SKILL.md` documents it:
  `python3 ${CLAUDE_PLUGIN_ROOT}/bin/adapter-lint.py <adapter path>`. Exit 1: fix what you
  wrote until it exits 0; a finding in a row you did not touch goes to the final report.
  Exit 2: report its message.

## Step 1: Functional analysis (analyst)

**Brief**: "Analyst, step 1" with the outline of `01-functional-analysis.md`.

**Demand**:
- The requirement quoted verbatim from the tracker and from the ticket's User comments.
- Every functional requirement and acceptance criterion cites the ticket line it comes from.
- Every design detail the ticket or design specifies is listed (element, property, value,
  source). A required size or state with no design frame has a derived value and the
  measurement that derived it.
- Current behaviour is measured, each row with evidence.
- Observations, out of scope: present (may be empty). Open questions: each with the
  default in use, none resolved by the analyst.
- Observed and inferred kept apart. Small ticket: under the budget.

**Re-check yourself**:
- Open three or more `file:line` citations and run three or more of the commands or URLs
  the report lists as "Claims to re-check". Record matches and mismatches.
- Compare the quoted requirement with the tracker text and the ticket file, word for word.
- For each FR and AC, find the ticket line. One without a line moves to observations (sent
  back to the analyst: you do not edit the body).
- Look for decisions disguised as observations, and observations disguised as scope.
- If the ticket names one environment, check that nothing reports on another.

**Record**: a `Judge verification` section at the end of the document (what you re-ran,
corrections made through the analyst). Front matter `status: final`.

**Next**: step 2.

## Step 2: Technical analysis, feasibility and plan (analyst, then verifier)

**Brief**: "Analyst, step 2" with the outline of `02-technical-plan.md`, the final `01`,
and the adapter's Run and verify rows.

**Demand**:
- A verdict per requirement (feasible, feasible with risk, not feasible) with evidence.
- The current implementation described with `file:line`.
- Options: a small ticket gets exactly one, unless the ticket asks for alternatives; a
  standard ticket lists the options considered. The chosen design, and an ordered plan in
  which every step maps to an FR. No step without an FR. The plan names every file it
  changes.
- A test plan that covers every AC, using `proven` adapter commands, and naming the
  widths and states to check in a browser when the ticket touches a page.
- Deploy, cache and cross-site or cross-module effects, and rollback.
- Decisions for the user: only items that map to a ticket line.
- Front matter `approval: pending`, Approval section at the top.

**Re-check yourself**:
- Three or more claims re-run, as in step 1. Every "feasible" verdict must rest on
  evidence, not on the analyst's confidence.
- Each plan step maps to an FR, and each FR to a ticket line.
- Every AC has a check in the test plan that would fail if the change were missing.
- The plan does not change anything the ticket's User comments put out of scope.

**Plan review** (when the adapter option "Plan review by an independent agent (step 2)" is
`yes`, or the ticket asks for it): brief "Verifier, plan review". Save the verifier's report
verbatim as `03-plan-review.md` and add a `Judge disposition` section: each finding
accepted or rejected, with the reason and evidence. Send accepted BLOCKING, RISK and LOOSE
findings to the analyst in a new Agent call ("Analyst, revision"), then re-check the changed
sections. The analyst records the outcome in section 10 of `02`.

**Record**: `Judge verification` section in `02`. Front matter `status: final`.

**Next**: step 3.

## Step 3: User approval of the plan (gate)

Runs only when `02` has no recorded approval (`doc-check doc` prints `approval_check=match`
when it has one). With one, the gate is already passed: status `implementation`, go to step 4.

Before asking, re-run two or three of the plan's key facts yourself and list them in the
Approval section ("Re-checked before asking").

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

**Brief**: "Implementer, step 4" with the approved `02`, the decisions from its Approval
section, and the outline of `04-implementation-report.md`.

**Demand**:
- Every plan step implemented, or reported as not done with the reason.
- Tests added or updated, including at least one edge case, and their output.
- The `proven` adapter checks for the touched files, with their output.
- Each AC with its own evidence (before and after when measurable).
- Browser checks at every required width and state when the ticket touches a page, with
  the measured viewport.
- The regression checklist answered item by item.
- Deviations from the plan: none, or each one reported. A deviation that changes scope or
  design goes back to the user at step 5; it is never accepted silently.
- `git status --porcelain` showing only the files the plan names.

**The plan is wrong.** When the implementer stops because the plan is wrong or incomplete,
do not patch the plan and do not let the implementer go on. Write in the Approval section of
`02` a line `- Plan change needed (implementer, step 4, <date>): <finding, verbatim>`, set
`02` to `approval: changes-requested` with `approved_on` and `approval_sha256` empty, and go
back to step 2 ("Analyst, revision" with that finding), then gate 3. Step 4 starts again after
the new approval.

**Re-check yourself**:
- `git status --porcelain` and `git diff --stat <base>`: every changed file maps to a plan
  step. Any other file, an untracked cache or script included, is a defect.
- Re-run the test command and at least two AC checks yourself.
- Confirm that each new test fails without the change when the report claims so (ask the
  verifier to prove it if you cannot).

**Independent verification**: brief "Verifier, implementation". Append the report verbatim
to `04` as section "Independent verification", then a `Judge disposition` per finding.
Send accepted BLOCKING findings and accepted fixes to the implementer in a new Agent call
("Implementer, fix round"), then a new verifier round on the changed parts. At most three
rounds (a small ticket: one, plus one for an accepted BLOCKING finding); after that, record
what is still open and go to the gate.

**Record**: `Judge verification` in `04`, front matter `status: final`,
`approval: pending`, `branch`, `base`, `head` (HEAD now), `files` (the plan's files, comma
separated, exactly as `git status` names them).

**Next**: step 5.

## Step 5: User approval of the implementation (gate)

Runs only when `04` has no recorded approval. With one, the gate is already passed:
status `commit`, go to step 6.

Before asking, re-run yourself: the test command, `git diff <base> -- <files>` (the full
diff, not only `--stat`), and one or two AC checks. List them in the Approval section of `04`.

Attended: show what was delivered, the open findings, and deviations; ask. Record as in
step 3, in `04`, and on approve also `tree_sha256`: what `doc-check tree <repository> --
<files>` prints for the working tree the user just approved.

- `approved`: status `commit`, go to step 6.
- `changes-requested`: fix round with the user's requests verbatim, then a verifier round,
  each a new Agent call. After you validate them, set `approval: pending` and empty
  `approved_on`, `approval_sha256` and `tree_sha256` (the earlier words stay), then this gate
  again.
- `rejected`: `ticket_sha256` and ticket status `rejected` as in step 3; stop and report.

Unattended: record the pending items, keep `approval: pending`, status
`implementation-approval`, and stop.

## Step 6: Commit (implementer)

**Before the brief**: `doc-check tree <repository> -- <files of 04>` must print the
`tree_sha256` recorded at gate 5. A different value means the files changed after the user
approved them: do not commit; set `04` to `approval: pending` with `approved_on`,
`approval_sha256` and `tree_sha256` empty, say why, and run the step 5 gate again.

**Legacy `04`** (written without front matter, approved at the gate this run or before): when
`git status --porcelain -- <the plan's files>` shows them modified, commit them as below;
otherwise they are already committed: record the current `git rev-parse HEAD` as `commit` and
`head`, and skip the brief.

**Brief**: "Implementer, commit" with the message and the file list. The message follows
the adapter's "Commit message convention", is in English, and describes what the approved
report says was delivered. The file list is exactly `files` from `04`.

**Re-check yourself**:
- `git log -1 --format='%H%n%B'` and `git show --stat HEAD`: exactly the approved files,
  nothing from the plans dir, the message is the one you sent.
- `git diff <base> HEAD -- <files>`: the full diff, compared with the one you showed at gate 5,
  and `doc-check tree <repository> --rev HEAD -- <files>` printing the recorded
  `tree_sha256`: the commit holds exactly the approved content.
- `git status --porcelain` is clean for the touched files.

**Record**: in `04` front matter `commit` and `head` (both the new commit hash), and a
"Commit" section with the hash, the message and the `--stat`. Pushing and opening the PR are
the user's actions unless the user asks for them in this session.

**Next**: step 7.

## Step 7: PR title and description (analyst)

**Brief**: "Analyst, PR text" with the outline of `05-pr.md`, the final `04`, the commit
hash and the adapter's "PR target and tool".

**Re-check yourself**: every statement in the PR text maps to evidence in `04` or to the
diff. Open items that the documents record as not accepted by the user stay open in the
"For QA" section; a recorded failure is never presented as accepted.

**Record**: `05-pr.md`. Status `pr`.

**Next**: options, then close.

## Options (adapter Workflow options, or ticket Overrides)

- **Tracker comment draft (after step 7)**: brief "Analyst, tracker comment"; validate like
  step 7; save as `06-tracker-comment.md`. Post it only if the tracker tool can post comments
  and the user approves the text in this session.
- **Wait for automated PR review** (`yes`): applies only once the PR exists (the user opened
  it, or asked you to). In chat this is "automated review", never a step number: the steps are
  1 to 7. You write the Automated review section of `05-pr.md` (outline in `documents.md`).
  - **Find the PR** with the PR tool the adapter names, for the ticket branch (for example
    `gh pr list --head <branch> --state open --json number,url`, or
    `glab mr list --source-branch <branch>`), or take the URL that section already records.
    No PR yet: write `State: pending, no PR yet, <date>` in that section and go on to Close.
  - **Wait, attended or unattended.** This is the one permitted wait (SKILL.md section 3):
    with the option on and a PR open you wait for the reviewer, and you never stop to ask
    the user before the budget is spent. The budget is the ticket's Overrides line
    `Max wait for automated PR review: <minutes>`, else the adapter's Workflow options row
    `Max wait for automated PR review`, else 30 minutes. Each wait is one foreground Bash call
    with `timeout: 600000` (never in the background, never with sleep or Monitor):
    `bash ${CLAUDE_PLUGIN_ROOT}/bin/wait-review.sh <PR number or URL> --max-minutes <m>`,
    adding `--reviewer <login>` when the bot is not CodeRabbit (`coderabbitai[bot]`, the
    default). `m` is 9 while at least 9 minutes of the budget remain, then the rest: 30
    minutes is 9, 9, 9 and 3. Repeat the call until it exits 0 or the budget is spent.
  - **Exit codes.** 0: the review is posted; the output lists the review state, the counts and
    the URLs. 3: this call's time ran out with the review still pending; call again while
    budget remains. 2, 4 or 5 (usage, no `gh`/`glab`, the PR cannot be read): write
    `State: failed, <date>` and the script's line in the section, keep `status: pr`, and stop
    as below with the fix in "Needed from you".
  - **Review posted (exit 0).** Read the review comments with the PR tool the adapter names
    (for example `gh api` on the PR's reviews, review comments and issue comments; the URLs
    the script printed). Record each comment, and a verdict on it (accepted or declined, with
    the reason), in the Automated review section, with `State: done, <date>`. Fixes go
    through the user first, then "Implementer, fix round" and a verifier round; record the
    follow-up commit hash in the section. Then Close.
  - **Budget spent.** Write `State: pending, review not posted, <date>`, the minutes waited
    and the script's `last observed` line in the section; keep the ticket at `status: pr`; and
    stop with the template of SKILL.md section 6: `<KEY>: stopped at automated review.` with
    the minutes waited, and "Needed from you" naming the exact resume command,
    `/jaiminho:workflow <KEY>`, to run once the reviewer has posted (a later run waits again
    with a full budget).

## Close

Status `done`. Layout `board`: move the ticket folder to `DONE/`. Report the documents and
the commit hash, in the template of SKILL.md section 6.
