# Steps and validation checklists

Every step has the same shape: **Brief** (template in `briefs.md`), **Demand** (what the
subagent must return), **Re-check yourself** (what the judge runs, not reads), **Record**
(what the judge writes), **Next**. `doc-check` is `python3 ${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py`.

Common to every step:

- Before the first brief, collect the shared context once: the ticket file verbatim, the
  tracker issue (title, description, acceptance criteria, comments) fetched through a read
  tool of any tracker tool this session has, the adapter rows the step needs, and today's date
  (`date +%F`). If the tracker cannot be read, say so in the brief and in the document.
  Trackers are read-only for the whole workflow (SKILL.md rule 13): no tool call that posts,
  comments, transitions, assigns or edits.
- Size (rule 11): set once, before the first brief, as SKILL.md (section 1, item 8) and
  `documents.md` (Size) define it, and put the size, its reason and, for a small ticket, the
  budgets in every brief. This classification is step 0: it reads the ticket, the tracker
  issue and the adapter, and nothing else. A `trivial` ticket runs `trivial.md` instead of these steps, the
  one exception to "nothing is skipped" (contract 17). A `small` ticket gets one verifier
  round per review, a further round only for an accepted BLOCKING finding, and one analyst
  call for steps 1 and 2 (step 1 below). Nothing else is skipped: every step, gate, check and
  re-check still runs.
- **Golden rule in every brief.** Every brief starts with the golden-rule block of
  `briefs.md`: the golden-rule skill you read at the start of the run (SKILL.md, First
  action), verbatim, whatever the ticket's "Tools for this ticket" names.
- If the ticket's "Tools for this ticket" names another bundled skill (pragmatic-mode,
  drupal-expert), read `${CLAUDE_PLUGIN_ROOT}/skills/<name>/SKILL.md` and paste the parts that
  apply to the role into the brief.
- Every brief is one new blocking Agent call (SKILL.md section 3). Every report must contain
  the report block from the agent definition. A report without evidence rows for its claims
  fails validation.
- After each subagent: `doc-check folder <ticket folder> --size <size>`; a small ticket's
  `over=yes` goes back to the author with the number to reach. `doc-check claims` on each
  document it wrote: every open flag goes back to the author with the flag line, unless you
  decide it stays, and then you answer it in Judge verification (`documents.md`, Claim form).
  Then `git status --porcelain` in the repository: before step 4 it shows nothing the
  subagent created, from step 4 only the files the plan names. Anything else goes back to the
  subagent that made it.
- **Your own text** (SKILL.md rule 1): a Judge verification, an Approval section, a Judge
  disposition, an Automated review section and the question at a gate are written in the claim
  form. Each re-check you run is a `J<n>` row (Kind, Source, Result, Verdict) of the document's
  Judge verification table; each of your sentences cites `[E<n>]` or `[J<n>]`, or starts with
  `Inferred:` or `Not verified:`, or is deleted. Run `doc-check claims` and `doc-check folder`
  last, after your final edit of the section, and record only their verdicts (`claims=ok`,
  `over=no`, or the flags and how each is answered), never row or word counts: those change
  with every edit, yours included. An open flag in your own text is yours to fix.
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

**Brief**: "Analyst, step 1" with the outline of `01-functional-analysis.md`. A small ticket
whose `02-technical-plan.md` does not exist yet: "Analyst, steps 1 and 2" instead, one call
that writes `01` and then `02`; validate `01` with this step's checklist, record its Judge
verification and set it final, then validate `02` with step 2's checklist from its Demand
on (no step-2 brief: `02` is already written). Every check of both steps runs. A ticket
escalated from trivial (`01-change.md` with `status: escalated`): the brief also carries,
under "Evidence from the trivial attempt", the escalation reason (the ticket's `size_reason`)
and the Evidence table of `01-change.md`, verbatim.

**Demand**:
- The requirement quoted verbatim from the tracker and from the ticket's User comments.
- Every functional requirement and acceptance criterion cites the ticket line it comes from.
- Every design detail the ticket or design specifies is listed (element, property, value,
  source). A required size or state with no design frame has a derived value and the
  measurement that derived it.
- Current behaviour is measured, each fact with `[E<n>]` and its Evidence row.
- Every factual claim the ticket and its User comments make is in "Claims in the ticket",
  quoted, with a verdict (confirmed, refuted, unverified) and the evidence produced in this
  run; an unverified claim is never restated as fact anywhere else.
- Observations, out of scope: present (may be empty). Open questions: each with the
  default in use, none resolved by the analyst.
- The claim form throughout (`documents.md`): `doc-check claims` clean, or each remaining flag
  one you decide to keep. Small ticket: under the budget.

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

**Judge verification first**: write the Judge verification section of `02` (J table,
`doc-check claims` result, flags answered) before the review below, so the review audits it.

**Review part** (always: a claim audit of `01` and `02`, the judge's sections of both
included, inside the one verifier call of this step; never a second verifier call for the
claim audit):
- With the adapter option "Plan review by an independent agent (step 2)" `yes`, or a ticket
  that asks for it: brief "Verifier, plan review", which carries the claim audit task.
- Otherwise: brief "Verifier, claim audit" on `01` and `02`.
- Paste the `doc-check claims` output of both documents into the brief. Save the verifier's
  report verbatim as `03-plan-review.md` and add a `Judge disposition` section: each finding
  accepted or rejected, with the reason and evidence. An unsupported statement presented as
  fact is BLOCKING (SKILL.md rule 1), in your own sections too: fix those yourself. Send
  accepted BLOCKING, RISK and LOOSE findings on the analyst's text, for `01` and `02` together
  in one call, to the analyst ("Analyst, revision"), then re-check the changed sections and
  run `doc-check claims` again. With no accepted finding on the analyst's text, no revision
  runs: section 10 of `02` keeps its one-line pointer to `03`, and the outcome is your Judge
  disposition. A revision records in section 10 how the plan changed.

**Record**: `Judge verification` in `02`, updated with the re-checks of the revision (each a
`J<n>` row). Front matter `status: final`.

**Next**: step 3.

## Step 3: User approval of the plan (gate)

Runs only when `02` has no recorded approval (`doc-check doc` prints `approval_check=match`
when it has one). With one, the gate is already passed: status `implementation`, go to step 4.

Before asking, re-run two or three of the plan's key facts yourself, add each as a `J<n>` row
of Judge verification, and cite them in the Approval section ("Re-checked by the judge before
asking: [J4] ..."). The Approval section and the question are your text: each sentence backed
by `[E<n>]` or `[J<n>]` or marked `Inferred:` / `Not verified:`, then `doc-check claims` on `02`.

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
- The claim form throughout. `git status --porcelain` showing only the files the plan names.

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

**Judge verification first**: write the Judge verification section of `04` (J table,
`doc-check claims` result, flags answered) before the verifier brief, so the review audits it.

**Independent verification**: brief "Verifier, implementation", which carries the claim
audit of `04`, its Judge verification included, with the `doc-check claims` output of `04`
pasted in. Append the report verbatim to `04` as section "Independent verification", then a
`Judge disposition` per finding. An unsupported statement presented as fact is BLOCKING, in
your own sections too: fix those yourself. Send accepted BLOCKING findings and accepted fixes
to the implementer in a new Agent call ("Implementer, fix round"), then a new verifier round
on the changed parts. At most three rounds (a small ticket: one, plus one for an accepted
BLOCKING finding); after that, record what is still open and go to the gate.

**Record**: `Judge verification` in `04` updated with the re-checks after the review, front
matter `status: final`, `approval: pending`, `branch`, `base`, `head` (HEAD now), `files` (the
plan's files, comma separated, exactly as `git status` names them).

**Next**: step 5.

## Step 5: User approval of the implementation (gate)

Runs only when `04` has no recorded approval. With one, the gate is already passed:
status `commit`, go to step 6.

Before asking, re-run yourself: the test command, `git diff <base> -- <files>` (the full
diff, not only `--stat`), and one or two AC checks. Add each as a `J<n>` row of Judge
verification and cite them in the Approval section of `04`; the Approval section and the
question are your text, in the claim form, then `doc-check claims` on `04`.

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

## Step 6: Commit and push (implementer)

**Before the brief**: `doc-check tree <repository> -- <files of 04>` must print the
`tree_sha256` recorded at gate 5. A different value means the files changed after the user
approved them: do not commit; set `04` to `approval: pending` with `approved_on`,
`approval_sha256` and `tree_sha256` empty, say why, and run the step 5 gate again.

**Legacy `04`** (written without front matter, approved at the gate this run or before): when
`git status --porcelain -- <the plan's files>` shows them modified, commit them as below;
otherwise they are already committed: record the current `git rev-parse HEAD` as `commit` and
`head`, and send the brief with the push only.

**Brief**: "Implementer, commit and push" with the message, the file list and the push line.
The message follows the adapter's "Commit message convention", is in English, and describes
what the approved report says was delivered. The file list is exactly `files` from `04`. The
push line is `git push -u origin <branch>`, always with `-u origin <branch>`: a branch made
for a worktree can track `origin/<default branch>`, and a bare `git push` is then refused or
goes to the wrong branch. With the option "Push and open the PR" `no` (Options), the push
line is `none` and the implementer commits only. A resumed run with `commit` recorded and
`pushed` empty sends the brief with the push only.

**Re-check yourself**:
- `git log -1 --format='%H%n%B'` and `git show --stat HEAD`: exactly the approved files,
  nothing from the plans dir, the message is the one you sent.
- `git diff <base> HEAD -- <files>`: the full diff, compared with the one you showed at gate 5,
  and `doc-check tree <repository> --rev HEAD -- <files>` printing the recorded
  `tree_sha256`: the commit holds exactly the approved content.
- `git status --porcelain` is clean for the touched files.
- With the push: `git ls-remote --heads origin <branch>` prints the commit hash for
  `refs/heads/<branch>`.

**Record**: in `04` front matter `commit` and `head` (both the new commit hash) and, with the
push, `pushed` (the hash `git ls-remote` printed); a "Commit" section with the hash, the
message, the `--stat` and the `ls-remote` line.

**The push fails** (rejected, a hook, no access): record the command's output in the Commit
section, leave `pushed` empty, keep status `commit`, and stop with `step 6 failed` and the
error in "Needed from you". Never force-push, never skip hooks, never push to another branch.

**Next**: step 7.

## Step 7: PR text, then the PR (analyst, verifier, implementer)

Four parts, run in this order; a resumed run starts at the first one not done (SKILL.md
section 2, rows 14 and 15).

1. **PR text.** Brief "Analyst, PR text" with the outline of `05-pr.md`, the final `04`, the
   commit hash and the adapter's "PR target and tool". Re-check yourself: every statement in
   the PR text maps to evidence in `04` or to the diff. Open items that the documents record
   as not accepted by the user stay open in the "For QA" section; a recorded failure is never
   presented as accepted. Write the Judge verification section of `05`.
2. **Tracker comment draft**, only with that option on (adapter Workflow options or ticket
   Overrides): brief "Analyst, tracker comment"; validate it like the PR text; it is saved as
   `06-tracker-comment.md`, a draft for the developer to paste. Never post it (SKILL.md rule
   13).
3. **Claim audit.** Brief "Verifier, claim audit" on `05` and, when it exists, `06`, the
   judge's sections included, with their `doc-check claims` output pasted in. Save the report
   verbatim as the `## Claim audit` section of `05`, then a `## Judge disposition`. Accepted
   findings on the analyst's text go back to the analyst ("Analyst, revision"); fix your own
   sections yourself; then `doc-check claims` again on each document changed.
4. **The PR.** The PR text is audited before it is published, so this part runs last.
   - **Look for the PR first**, in every state, with the PR tool: for example
     `gh pr list --head <branch> --state all --json number,url,state`, or
     `glab mr list --source-branch <branch> --all`. The tool is the one the adapter's "PR
     target and tool" names; when that row names more than one, the first that is installed
     (`command -v`). Open or merged: record it, opened by the user. Closed without a merge:
     stop with `step 7 failed`, the URL, and "Needed from you": reopen it or say what replaces
     it. Never open a second PR for a branch that has one.
   - **None, option "Push and open the PR" on** (the default): brief "Implementer, open PR".
     Target branch: the adapter's "Default branch", unless "PR target and tool" names
     another target. Title: the Title of `05`. Body: the lines of `05` from `## Summary` to
     the line before `## Judge verification`, verbatim (Summary, Changes, Test plan, For QA,
     Evidence, Inferred), then the attribution line of the brief. No judge section, no
     screenshots. The body goes through a file under `<ticket folder>/evidence/`, never
     through a quoted shell argument and never a file in the repository.
   - **None, option off**: status `pr`, stop with `stopped at step 7`: the result says the PR
     text is ready and the commit is not pushed; "Needed from you" names
     `git push -u origin <branch>`, opening the PR with the text of `05`, and then
     `/jaiminho:workflow <KEY>`. The ticket is never closed from here.
   - **Re-check yourself**: `gh pr view <number> --json url,state,title,baseRefName,headRefName,headRefOid`
     (or the `glab` equivalent): the head is the ticket branch at the hash in `pushed`, the
     base is the target, the title is the one of `05`.
   - **The PR cannot be opened** (no tool, no access, the tool refuses): record the output in
     the Pull request section, keep status `pr`, stop with `step 7 failed` and the fix in
     "Needed from you".

**Record**: `05-pr.md` with its Claim audit and Judge disposition, `06` when the option is on,
and the `## Pull request` section of `05` (outline in `documents.md`; on the trivial path, of
`01-change.md`): the URL, the state, base and head, who opened it, each with its `[J<n>]`.
Status `pr`.

**Next**: step 8 with "Wait for automated PR review" on; otherwise step 10.

## Step 8: Automated PR review (wait)

Runs only with the option "Wait for automated PR review" `yes` (adapter Workflow options, or
ticket Overrides) and a PR recorded in the Pull request section. You write the Automated
review section of `05-pr.md` (outline in `documents.md`; on the trivial path, of
`01-change.md`), in the claim form like your other sections.

- **Wait, attended or unattended.** This is the one permitted wait (SKILL.md section 3): you
  wait for the reviewer, and you never stop to ask the user before the budget is spent. The
  budget is the ticket's Overrides line `Max wait for automated PR review: <minutes>`, else
  the adapter's Workflow options row `Max wait for automated PR review`, else 10 minutes. Each
  wait is one foreground Bash call with `timeout: 600000` (never in the background, never with
  sleep or Monitor):
  `bash ${CLAUDE_PLUGIN_ROOT}/bin/wait-review.sh <PR number or URL> --max-minutes <m>`,
  adding `--reviewer <login>` when the bot is not CodeRabbit (`coderabbitai[bot]`, the
  default) and, in round 2, `--since <the fix commit hash>`. `m` is 9 while at least 9
  minutes of the budget remain, then the rest: 10 minutes is 9 and 1, 30 is 9, 9, 9 and 3.
  Repeat the call until it exits 0 or the budget is spent.
- **Exit codes.** 0: the review is posted; the output lists the review state, the counts and
  the URLs. 3: this call's time ran out with the review still pending; call again while
  budget remains. 2, 4 or 5 (usage, no `gh`/`glab`, the PR cannot be read): write
  `State: failed, <date>` and the script's line in the section, keep `status: pr`, and stop
  with `step 8 failed` and the fix in "Needed from you".
- **Review posted (exit 0).** Read the review comments with the PR tool the adapter names
  (for example `gh api` on the PR's reviews, review comments and issue comments; the URLs
  the script printed). Record each comment in the section with your verdict on it, accepted
  (it names a defect in this change, and you checked it against the code: a `J<n>` row) or
  declined, with the reason. No accepted comment: `State: done, <date>`, go to step 10. One
  or more: `State: fixes, awaiting approval, <date>`, go to step 9.
- **Budget spent.** Write `State: pending, review not posted, <date>`, the minutes waited
  and the script's `last observed` line in the section; keep the ticket at `status: pr`; and
  stop with the template of SKILL.md section 6: `<KEY>: stopped at step 8.` with the minutes
  waited, and "Needed from you" naming the exact resume command, `/jaiminho:workflow <KEY>`,
  to run once the reviewer has posted (a later run waits again with a full budget). The
  ticket is never closed from here.

## Step 9: Fixes from the automated review (gate, implementer, verifier)

Runs when the Automated review section says `State: fixes, awaiting approval` or
`State: fixes approved`. At most two rounds: the first review, and one more review after the
fixes of the first are pushed. The section's `Round:` line says which one this is.

1. **Gate.** The accepted comments go to the user before any code changes. Attended: ask with
   `AskUserQuestion` in at most ten lines: each accepted comment (URL, the file, what would
   change), and the comments you declined in one line; options approve all, choose, decline
   all. Record the user's words verbatim in the section and `User: approved | declined` on
   each comment's row. Unattended: keep the state, stop with `stopped at step 9 gate`. None
   approved: `State: done, <date>`, go to step 10. One or more: `State: fixes approved, <date>`.
2. **Fix round.** Brief "Implementer, fix round" with the approved comments verbatim and
   nothing else to change; then one verifier round on the changed parts ("Verifier,
   implementation", round 2 or later), its report appended to section 9 of `04` with your
   Judge disposition. Re-check yourself: `git diff <commit>` touches only what the approved
   comments name, and the test command passes. A fix that needs more than the comment asks
   goes back to the user and is never made silently. On the trivial path the fix stays in the
   one file; one that needs a second file is not made: it goes to the user in "Needed from
   you" and the ticket stays at `status: pr`.
3. **Commit and push.** Brief "Implementer, commit and push" with the files of the fix and a
   message in the adapter's convention that names the review. Re-check as step 6. Record the
   new hash on each fixed comment's row (Follow-up commit), as `head` and `pushed` of `04`,
   and the fix commit in the section.
4. **Next.** Round 1: write `Round: 2` and `State: pending, review not posted, <date>`, and
   run step 8 once more, with a full budget and `--since` the fix commit. Round 2: no further
   wait and no further review round: `State: done, <date>`, go to step 10. Comments of the
   second review go through this gate once (parts 1 to 3) and then the section is `done`.

## Step 10: Validation on dev after the deploy (verifier)

Runs with the option "Validate on dev after deploy" on (the default; `no` in the adapter or
the ticket's Overrides turns it off). The merge and the deploy are the user's: the workflow
never merges a PR and never deploys.

1. **Merged?** `gh pr view <number> --json state,mergedAt,mergeCommit` (or the `glab`
   equivalent), a `J<n>` row. Not merged: status `dev-validation`, stop with
   `stopped at step 10`: the result gives the PR URL and its state; "Needed from you": merge
   the PR, wait for the deploy to dev, then `/jaiminho:workflow <KEY>`.
2. **The dev address.** The adapter's Sites and URLs row for the dev environment of the
   ticket's site. No such row: attended, ask the user for it and write the row with Source
   `user` (rule 8); unattended, write a Pending questions row and stop with
   `stopped at step 10` and the question in "Needed from you". Access to dev comes from the
   adapter's Access rows; a secret is never written to a document or a brief.
3. **Brief** "Verifier, dev validation" with the final `01` (the acceptance criteria), the
   Changes and Test plan of `05`, the merge commit, the dev address and the outline of
   `07-dev-validation.md`. On the trivial path: `01-change.md` and its one check. The
   verifier writes no file: its reply is the document, and you save it verbatim as `07`.
4. **Demand**: first, proof that dev runs the change: a value, asset or markup that the
   change introduces, observed on dev (never "the pipeline ran" or "the PR is merged").
   Then each acceptance criterion that can be observed on dev, at the required widths and
   states when the ticket touches a page; a criterion that cannot be observed there is listed
   with the reason. Read-only: requests and a browser, nothing that writes to dev. Front
   matter `result: pass | not-deployed | fail`.
5. **Re-check yourself**: fetch the proof of the deploy and one or more criteria yourself
   (`J<n>` rows), then the Judge verification section of `07`, `doc-check claims` on it.
6. **Result.** `pass`: `07` `status: final`, go to Close. `not-deployed` (dev does not show
   the change yet): status `dev-validation`, stop with `stopped at step 10`; "Needed from
   you": run `/jaiminho:workflow <KEY>` after the deploy; a later run writes `07` again.
   `fail` (dev runs the change and a criterion fails): status `dev-validation`, stop with
   `step 10 failed` and the failing criteria in "Needed from you". The ticket is never closed
   on `not-deployed` or `fail`.

## Options (adapter Workflow options, or ticket Overrides)

- **Tracker comment draft (after step 7)**: part 2 of step 7. When the option is turned on
  after step 7 closed, run that part now, then the claim audit on `06` alone, its report
  appended to the Claim audit section of `05` with its Judge disposition. The draft is never
  posted: the workflow never posts, comments, transitions or edits anything in a tracker. The
  chat says the draft is ready and where it is.
- **Push and open the PR** (optional row; absent means `yes`): `yes`, the workflow pushes
  the ticket branch at step 6 and opens the PR at step 7. `no`, for a project where the push
  and the PR are the developer's: step 6 commits only, step 7 stops with the PR text ready
  until the developer has opened the PR, and a later run takes that PR from part 4.
- **Wait for automated PR review** (`yes`): steps 8 and 9. `no`: both are skipped. The row
  `Max wait for automated PR review` is the budget of each wait, 10 minutes when absent.
- **Validate on dev after deploy** (optional row; absent means `yes`): step 10. `no`: the
  ticket closes after step 9 (after step 7 when the review wait is off too).

## Close

Runs only when all of these hold, each checked from the documents, never assumed:

- the Pull request section of `05-pr.md` (trivial: of `01-change.md`) records the PR's URL;
- with "Wait for automated PR review" on, the Automated review section says `State: done`;
- with "Validate on dev after deploy" on, `07-dev-validation.md` is final with `result: pass`.

A ticket that fails one of them is not closed: go back to the table of SKILL.md section 2.

Status `done`. Layout `board`: move the ticket folder to `DONE/`. Report the documents, the
commit hash and the PR URL, in the template of SKILL.md section 6. With a tracker comment
draft, the chat says it is ready to paste and names `06-tracker-comment.md`; it never says a
comment is posted.
