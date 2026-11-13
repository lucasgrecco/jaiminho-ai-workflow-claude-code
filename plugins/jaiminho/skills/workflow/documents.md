# Ticket folder documents

```
<ticket folder>/
  <KEY>.md                     ticket file (from /jaiminho:ticket)
  01-change.md                 trivial path only: the whole ticket in one document (trivial.md)
  01-functional-analysis.md    step 1
  02-technical-plan.md         step 2, approval of step 3 at the top
  03-plan-review.md            step 2, the verifier's report: plan review (option) and claim audit
  04-implementation-report.md  step 4, approval of step 5 and commit of step 6 at the top
  05-pr.md                     step 7, with the claim audit of 05 and 06
  06-tracker-comment.md        optional, a draft the developer pastes; the workflow never posts it
  evidence/                    raw output cited by the documents
```

Front matter is flat `key: value` lines. The workflow resumes from it, so keep it exact:
`status` is `draft` or `final`; `approval` is `pending`, `approved`,
`changes-requested` or `rejected`; dates are `YYYY-MM-DD`; empty values stay as `key:`.
An approval is recorded when `approval: approved`, `approved_on` holds the date, the Approval
section holds the user's words verbatim, and `approval_sha256` equals the document's current
body hash (`doc-check doc` prints `approval_check=match`); a later session resumes after that
gate without asking again (SKILL.md section 2). The body hash covers the text below the front
matter without the sections only the judge writes (Approval, Commit, Judge verification, Judge
disposition, Claim audit, Automated review; in `01-change.md` also its PR section, written
after the approval), so recording the answer does not change it, and any other edit does.

The ticket file's front matter (template `templates/ticket.md`, written by
`/jaiminho:ticket`): `ticket`, `title`, `tracker_url`, `site`, `created`, `status`, and
`size`, `size_reason`, `size_set_by`, empty until the workflow sets them (SKILL.md section 1,
item 8; a ticket file without them is read as empty). Its `status` is one of `todo` (written by the ticket skill), `analysis`, `plan-approval`,
`implementation`, `implementation-approval`, `commit`, `pr`, `done`, `rejected` (set by the
workflow).

## Claim form

The golden rule, written so a script can check it. It applies to 01, 02, 04, 05 and 06, to
every section of them, the judge's included, and to the chat output (SKILL.md section 6).
Every factual statement about the system (code, configuration, behaviour, an environment), its
history, its causes, the tracker or another ticket takes one of three forms:

1. **Observed.** The sentence carries an evidence reference `[E<n>]` before its final period
   (`[E1, E3]` cites two), and `E<n>` is a row of the document's `## Evidence` table:

   ```
   | ID | Kind | Source | Result |
   |---|---|---|---|
   | E1 | file | stats.py:6 | `return sum(values) / len(values)` |
   | E2 | cmd | `python3 -m unittest -v` | `Ran 1 test`, `OK` |
   ```

   Kind is `file` (Source `path:line`), `cmd` (the exact command), `http` (method and URL),
   `browser` (URL, measured viewport, state) or `tool` (the tool call and its arguments, a
   tracker or design fetch for example). Result holds only the output lines that prove the
   claim, or the `evidence/` file that holds them. A row records what was run or read in this
   run; something remembered, or read in another ticket's documents, is not a row.
2. **Inferred.** The sentence sits in the section `Inferred, not verified` and starts with
   `Inferred:`, followed by the test that would prove it. `Not verified:` starts a check that
   could not be run, with the reason.
3. **Quoted.** Text of the ticket, the tracker or the user is a `>` block quote or stands in
   double quotes, with its source. A quote reports what someone said, not a fact: a factual
   claim made in the ticket (a cause, "known", "already", another ticket) is listed in 01's
   "Claims in the ticket" with a verdict and is never repeated as fact.

A statement in none of these forms is not written. In a table, one reference anywhere in the
row covers the row. Plan steps, decisions and questions say what will be done or asked, not
what is: they need a reference only where they state a fact about the system.

The judge's own checks are rows `J<n>` of a table in its Judge verification section:
`| ID | Kind | Source | Result | Verdict |`, Verdict saying which `E<n>` or statement the check
matches or contradicts. The judge's sentences cite `[E<n>]` or `[J<n>]` like any other.

`doc-check claims <document>` reports orphan references, `E<n>` rows nothing cites, rows
without a Kind, a Source (`path:line` for a file) or a Result, a missing `## Evidence` table,
unmarked entries of the Inferred section, and trigger phrases on a sentence with no reference
outside the Inferred section, quotes, code and evidence tables: `known`, `already`, `separate
ticket`, `not caused by`, `unrelated`, `caused by`, `because`, `since version`,
`pre-existing`, `as expected`, `should work`, `will be fixed`, and the Portuguese `conhecido`,
`já existe`, `outro ticket`, `não é causado`, `não relacionado`, `causado por`,
`pré-existente`. The script flags; the judge decides. A flag fixed by the author disappears; a
flag that stays is answered in Judge verification with a line the script recognises:

```
- Flag answered: "because" in "<words copied from the flagged sentence>": <why it stays>.
```

Why this form: a bracketed reference resolves mechanically to one row that names what was run
or read, so an orphan or an empty source is found by a script instead of by a reader; the
evidence sits in one table the verifier re-derives row by row; and an unmarked causal or
historical phrase is flagged by default instead of passing as prose.

Longer output goes in `evidence/` and is cited by file name in the Result column.

## Size

Proportion (rule 11): documents, evidence and review rounds are sized to the ticket. The
judge, not a subagent, sets the size once, before the first brief, from the ticket text, the
tracker issue and the adapter (SKILL.md section 1, item 8, with the facts `doc-check size`
prints), records it in the ticket file and states it with its reason in every brief:

- `trivial`: one file or one configuration value; the ticket states the exact target and the
  exact new value (or the exact asset); no logic, schema, dependency, access, security, data
  or content-model change; reverting one commit undoes it; one check proves it. It runs the
  short path of `trivial.md` with its own budget (`01-change.md` at most 150 words, its PR
  section at most 80) and escalates to `small`, one way, on a second file, a failed check, a
  mismatch with the ticket or doubt.
- `small`: the change touches one or two files (the files the ticket names or clearly
  implies), needs no design (no design link, frame or visual detail to match) and no data
  migration (no schema, database, stored content or configuration import to change).
- `standard`: anything else, and any ticket the judge is unsure about. When step 1 or step 2
  shows that a small ticket is bigger (a third file, a design, a migration), the judge makes it
  standard, says so in Judge verification and in every later brief, and records it in the
  ticket file (`size`, `size_reason`, `size_set_by: judge`).

**Budgets for a small ticket** (hard caps, measured by `doc-check folder <ticket folder> --size
small`, which counts the words of the body without the judge's sections and without the
`## Evidence` table: the caps limit prose, never evidence):

| Item | Cap |
|---|---|
| `01-functional-analysis.md` | under 300 words |
| `02-technical-plan.md` | under 400 words, exactly one option unless the ticket asks for alternatives |
| `04-implementation-report.md` | under 500 words, the verifier's report in section 9 included (its Claim audit section excluded) |
| `05-pr.md` | under 250 words |
| `07-dev-validation.md` | under 200 words |
| `evidence/` | at most 5 files |
| Verifier, per review | at most 5 attack inputs and 2 mutants; the claim audit adds no round |
| Command output quoted in a document | only the lines that prove the claim |

A document over its cap is a defect: the judge sends it back to its author with the count to
reach; it never trims the text itself. A small ticket uses the short form given under each
outline: the listed sections in full, the others merged into them or one line each,
`Not applicable: <reason>`. The front matter, the Approval section, the evidence for every
claim, the `## Evidence` table and the `Judge verification` section are never dropped. A
standard ticket uses the full outline, with no word cap; a section that does not apply is still
one line, `Not applicable: <reason>`.

Each document ends with a `Judge verification` section that only the judge writes: its `J<n>`
table (what was re-run, the result, the verdict), the `doc-check claims` result, each flag
answered, and the corrections made. Apart from the front matter, the Approval section and that
section, the judge writes nothing in a subagent's document except a verifier's report saved
verbatim with its Judge disposition (`03`, section 9 of `04`, the Claim audit section of `05`),
the Commit section of `04` and the Automated review section of `05`.

## 01-functional-analysis.md

```
---
ticket: <KEY>
document: functional-analysis
status: draft
date: <YYYY-MM-DD>
---

# <KEY>: Functional analysis

Ticket: <link and title>. Site and environment: <...>. Evidence directory: evidence/.

> Functional only: what must change and why. No implementation detail.

## 1. Requirement            verbatim from the tracker and from the User comments, quoted
## 2. Interpretation         | # | Ticket line | Interpretation |
## 3. Current behaviour      measured, one row or sentence per fact, each with [E<n>]
## 4. Claims in the ticket   | Claim (quoted) | Verdict: confirmed, refuted, unverified | Evidence |  every factual claim of the ticket, User comments included
## 5. Scope                  pages, sites, states, widths, each mapped to a ticket line
## 6. Functional requirements  FR-n, each with its ticket line
## 7. Design details         | Element | Property | Value | Source |  every detail; for a missing frame: the derived value and how it was measured
## 8. Acceptance criteria    AC-n: before -> after, measurable, with the check that proves it
## 9. Non-goals
## 10. Observations, out of scope
## 11. Open questions        | Question | Why it matters | Default in use |
## 12. Inferred, not verified  "Inferred:" entries, each with the test that would prove it, or "None."
## 13. Evidence              | ID | Kind | Source | Result |
## Judge verification
```

Short form (small ticket, under 300 words): sections 1, 2, 3, 4, 6, 8, 10, 11, 12, 13 and
Judge verification. Section 4 lists every factual claim of the ticket (one row each, or one
line `None: the ticket states no fact about the system`); section 5 is one line in section 2;
7 and 9 are one line each, or omitted when empty.

## 02-technical-plan.md

```
---
ticket: <KEY>
document: technical-plan
status: draft
date: <YYYY-MM-DD>
base: <commit hash>
approval: pending
approved_on:
approval_sha256:
ticket_sha256:
---

# <KEY>: Technical analysis, feasibility and implementation plan

## Approval (step 3)
- Decision: pending | approved | changes-requested | rejected, on <date>
- The user's words, verbatim: "<...>"
- Re-checked by the judge before asking: <[J<n>] references to rows of Judge verification>
- Decisions for the user: | ID | Decision | Options | Ticket line |
- Pending questions (unattended run): <list>
- Plan changes needed (implementer, step 4): <list, or none>

Base: <branch at hash>. Proposed branch: <name>. Stack facts: <versions, each with [E<n>]>.

## 0. Verdict summary        | # | Requirement | Feasible / Feasible with risk / Not feasible | Key evidence [E<n>] |
## 1. Current implementation  each fact with [E<n>]
## 2. Options considered     with trade-offs and evidence
## 3. Chosen design          per file or component; FR -> change
## 4. Ordered implementation plan  numbered steps, each with its FR and files
## 5. Test plan              automated tests to add; proven adapter commands; browser checks with widths and states; each AC -> its check
## 6. Risks, deploy and rollback
## 7. Decisions for the user  only items that map to a ticket line
## 8. Open questions
## 9. Observations, out of scope
## 10. Plan review outcome   first draft: one line, "03-plan-review.md and its Judge disposition"; a revision adds how the plan changed
## 11. Inferred, not verified  "Inferred:" entries, each with the test that would prove it, or "None."
## 12. Evidence              | ID | Kind | Source | Result |
## Change log                dated entries for each revision
## Judge verification
```

Short form (small ticket, under 400 words): Approval, then sections 0, 1, 4, 5, 7, 10, 11, 12,
Change log and Judge verification. Sections 2 and 3 become one paragraph in section 4: the one
option chosen and why (a second option only when the ticket asks for alternatives); 6, 8 and 9
are one line each. Section 4 names every file the change touches.

## 03-plan-review.md

The verifier's report at step 2, saved verbatim by the judge. With plan review on: header,
Findings table with BLOCKING / RISK / LOOSE / REJECTED, Evidence per finding, Claim audit,
Attacks tried that failed, Observations, out of scope, Artifacts written by commands, Verdict.
With plan review off: the Claim audit section alone. Then:

```
## Judge disposition         | ID | Accepted or rejected | Reason and evidence |
```

## 04-implementation-report.md

```
---
ticket: <KEY>
document: implementation-report
status: draft
date: <YYYY-MM-DD>
branch: <branch>
base: <hash>
head: <hash>
files: <the plan's files, comma separated>
approval: pending
approved_on:
approval_sha256:
tree_sha256:
ticket_sha256:
commit:
---

# <KEY>: Implementation report

## Approval (step 5)         same fields as in 02
## Commit (step 6)           hash, message, git show --stat (written after step 6)

## 1. What was delivered     | FR | Change | Files |
## 2. Static checks and tests  | Check | Command | Result |  proven adapter commands, then new tests, each with [E<n>]
## 3. Acceptance criteria    | AC | Check | Before | After | Evidence [E<n>] |
## 4. Browser checks         URL, measured viewport, state, console errors
## 5. Regression checklist   | Item | Answer | Evidence |
## 6. Findings during implementation
## 7. Deviations from the plan  none, or each one with the reason; open for the user at step 5
## 8. Deployment notes and open items (For QA)
## 9. Independent verification  the verifier's report verbatim, its Claim audit included, then Judge disposition
## 10. Evidence              | ID | Kind | Source | Result |
## 11. Inferred, not verified  "Inferred:" entries, each with the test that would prove it, or "None."
## Judge verification
```

Short form (small ticket, under 500 words with section 9, its Claim audit excluded): Approval,
Commit, sections 1, 2, 3, 5, 7, 9, 10, 11 and Judge verification. Section 4 is one line when no
page changed; 6 and 8 are one line each. `head` is HEAD at step 4 and the commit hash after
step 6.

## 05-pr.md

```
# <KEY>: Pull request

Branch <branch> at <hash>, base <base branch>. Push command: git push -u origin <branch>.

## Title
<KEY>: <summary>              (or the adapter's convention)

## Description
## Summary                   what changed and why, with the ticket link
## Changes                   per FR
## Test plan                 checks run, with results, each with [E<n>]
## For QA                    open items, recorded failures not accepted by anyone, deploy notes
## Evidence                  | ID | Kind | Source | Result |
## Inferred, not verified    only when there is an inferred statement

## Judge verification        judge only
## Claim audit               judge only: the verifier's claim audit of 05 and 06, verbatim
## Judge disposition         judge only
## Pull request              judge only, step 7 part 4 (steps.md)
PR: <URL>, <open | merged>, base <branch>, head <hash>, <YYYY-MM-DD> [J<n>].
Opened by: <the workflow | the user>.
## Automated review          judge only; option "Wait for automated PR review" (steps.md, steps 8 and 9)
State: <pending, review not posted | fixes, awaiting approval | fixes approved | done | failed>, <YYYY-MM-DD>
Round: <1 | 2>. Reviewer: <login>. Since: <time or commit>. Waited: <minutes> min in <calls> calls.
Last observed: <the last observed line of wait-review.sh>      (pending or failed)
| # | Round | Comment (URL) | Verdict: accepted or declined | Reason | User: approved or declined | Follow-up commit |
User, step 9 gate, <date>: "<the user's words, verbatim>"
```

In English. Every statement maps to evidence in 04 or to the diff, in the claim form: the PR
description is Summary to Evidence, and its references stay in the pasted text so a reader can
trace each statement. Small ticket: under 250 words, each section a few lines; For QA still
lists every open item. The judge's sections are written after the analyst's text and do not
count toward the budget. The header says how to push and never whether the branch is pushed:
that state changes after the text is audited, and it is recorded in the Commit section of `04`
and in the Pull request section. The Pull request section records the PR the workflow opened
or found; a ticket without it is never closed. The Automated review section is written after
the PR exists; its `State:` line is what the workflow resumes from (SKILL.md section 2, rows
16 and 17): `pending, review not posted` and `failed` resume at the wait of step 8, the two
`fixes` states at step 9, and only `done` lets the ticket go on. An older `05` may call the
section `PR review`; an older `State: pending, no PR yet` has no Pull request section, so the
run resumes at step 7, part 4.

## 06-tracker-comment.md

A draft for the developer to paste into the tracker. The workflow never posts it, and never
comments, transitions or edits anything in a tracker: it reads from trackers only.

```
# <KEY>: Tracker comment draft

Draft for the developer to paste. Not posted by the workflow.

## Comment
<plain text, in English: answers the questions the tracker issue asked, the measured result,
the PR link if the PR exists; every factual sentence with [E<n>]>

## Evidence                  | ID | Kind | Source | Result |  pasted with the comment
## Inferred, not verified    only when there is an inferred statement
```

No claim beyond what 04 and 05 prove. Its claim audit runs with 05's and is saved in `05`.

## 07-dev-validation.md

Written by the verifier at step 10, after the PR is merged and deployed to dev. One per run of
the step: a later run replaces it.

```
---
ticket: <KEY>
document: dev-validation
status: draft | final
date: <YYYY-MM-DD>
environment: <the dev address>
merge_commit: <hash>
result: pass | not-deployed | fail
---

# <KEY>: Validation on dev

## 1. Deploy                 the proof that dev runs the change: what was observed, [E<n>]; or what dev still shows
## 2. Acceptance criteria    | AC | Check on dev | Result [E<n>] | pass, fail or not observable (reason) |
## 3. Inferred, not verified   "Inferred:" entries, or "None."
## 4. Evidence               | ID | Kind | Source | Result |
## Judge verification        judge only
```

`pass`: section 1 proves the deploy and no criterion fails. `not-deployed`: dev does not show
the change; section 2 is not run. `fail`: dev runs the change and a criterion fails. "Merged"
and "the pipeline ran" prove neither. Read-only on dev; no secret in the text. Small ticket:
under 200 words outside the Evidence table (`doc-check folder`).
