# Ticket folder documents

```
<ticket folder>/
  <KEY>.md                     ticket file (from /jaiminho:ticket)
  01-change.md                 trivial path only: the whole ticket in one document (trivial.md)
  01-functional-analysis.md    step 1
  02-technical-plan.md         step 2, approval of step 3 at the top
  03-plan-review.md            step 2, the verifier's report: plan review (option) and claim audit
  04-implementation-report.md  step 4, approval of step 5 and commit of step 6 at the top
  05-pr.md                     step 7, the short PR text
  06-tracker-comment.md        optional, a draft the developer pastes; the workflow never posts it
  approved.md                  during a review fix, a copy of the approved 04 or 01-change.md
  evidence/                    raw output cited by the documents
  round-<n>/                   an earlier round, archived whole and never changed (steps.md, New round)
```

Front matter is flat `key: value` lines. The workflow resumes from it, so keep it exact: `status`
is `draft` or `final` (in `01-change.md` also `escalated` or `failed`); `approval` is `pending`,
`approved`, `changes-requested` or `rejected`; dates are `YYYY-MM-DD`; empty values stay as `key:`.
An approval is recorded when `approval: approved`, `approved_on` holds the date, the Approval
section holds the user's words verbatim, and `approval_sha256` equals the document's current body
hash (`doc-check doc` prints `approval_check=match`); a later session resumes after that gate
without asking again (SKILL.md section 2). The body hash covers the text below the front matter
without the sections only the judge writes (Approval, Commit, Judge verification, Judge
disposition, Claim audit, Automated review; in `01-change.md` also its PR section, written after
the approval), so recording the answer does not change it, and any other edit does.

The ticket file's front matter (template `templates/ticket.md`, written by
`/jaiminho:ticket`): `ticket`, `title`, `tracker_url`, `site`, `created`, `status`, `round` (the
current one, 1 when missing), and
`size`, `size_reason`, `size_set_by`, empty until the workflow sets them (SKILL.md section 1,
item 8; a ticket file without them is read as empty). From round 2 on, its section `## Round <n>` holds
the round's requirement. Its `status` is one of `todo` (written by
the ticket skill), `analysis`, `plan-approval`, `implementation`, `implementation-approval`,
`commit`, `pr`, `done`, `rejected` (set by the workflow).

## Claim form

The golden rule, written so a script can check it. It applies to 01, 02, 04 and 06, to
every section of them, the judge's included, and to the chat output (SKILL.md section 6). The PR text
(`05-pr.md`, the PR section of `01-change.md`) carries no references: it states only what 04 (or
`01-change.md`) or the diff shows, and `doc-check pr` checks its form.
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
   run; something remembered, or read in the documents of another ticket or an earlier round, is not
   a row.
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
unmarked entries of the Inferred section, and trigger phrases (the list is in the golden-rule
block of `briefs.md`) on a sentence with no reference outside the Inferred section, quotes, code
and evidence tables. The script flags; the judge decides. A flag fixed by the author disappears; a
flag that stays is answered in Judge verification with a line the script recognises:

```
- Flag answered: "because" in "<words copied from the flagged sentence>": <why it stays>.
```

## Size

SKILL.md (section 1, item 8) defines the classes. The class sets the caps, in words, that
`doc-check folder <ticket folder> --size <size>` measures (`doc-check pr` for the PR text):

| Document | small | standard |
|---|---|---|
| `01-functional-analysis.md` | 400 | 500 |
| `02-technical-plan.md` | 500 | 800 |
| `03-plan-review.md` | 300 | 600 |
| `04-implementation-report.md` | 700 | 800 |
| PR text, URLs left out | 80 | 150 |

`trivial`: `01-change.md` 200, its Change and PR sections left out; PR text 40.

- A cap counts everything below the front matter: tables, evidence rows, the judge's and the
  verifier's sections. Only the Automated review section is left out.
- Raw output goes to `evidence/` (small ticket: at most 5 files), and the Result column cites the
  file name. A document quotes only the lines that prove a claim.
- Over the cap: one send-back to the author, with the number to reach; still over, the judge
  records it and goes on. The judge never trims an author's text. A document that was final before
  this run is not sent back, and one written before the class went down keeps its caps.
- Small ticket, per verifier round: at most 5 attack inputs and 2 mutants.

**One outline per document, at every size.** A section that does not apply is left out, heading
included. Approval and Evidence always stay, and every claim keeps its evidence.

`Judge verification`, at the end of each document, is written only by the judge: its `J<n>` table
(what was re-run, the result, the verdict), the `doc-check claims` result, each flag answered, and
the corrections made. Apart from it, the front matter and the Approval section, the judge writes
nothing in a subagent's document except a verifier's report saved verbatim with its Judge
disposition (`03`, "Independent verification" of `04`, the Claim audit section of `06`), and the
whole of `05`. `commit-approved.py` writes the Commit section of `04`; `commit: none` means no file changed.

Documents written before this outline (numbered sections, "Not applicable" lines) stay as they are.

## 01-functional-analysis.md

```
---
ticket: <KEY>
document: functional-analysis
status: draft
date: <YYYY-MM-DD>
---

# <KEY>: Functional analysis

Ticket: <link and title>. Site and environment: <...>.

> Functional only: what must change and why. No implementation detail.

## Requirement               quoted verbatim from the tracker and the User comments
## Interpretation            | # | Ticket line | Interpretation |
## Current behaviour         measured, one row or sentence per fact, each with [E<n>]
## Claims in the ticket      | Claim (quoted) | Verdict: confirmed, refuted, unverified | Evidence |  every factual claim of the ticket, User comments included
## Scope                     pages, sites, states, widths, each mapped to a ticket line; non-goals; from round 2 on, what must keep passing and what earlier FRs, decisions or tests the round reverses
## Functional requirements   FR-n, each with its ticket line
## Design details            | Element | Property | Value | Source |  every detail; for a missing frame: the derived value and how it was measured
## Acceptance criteria       AC-n: before -> after, measurable, with the check that proves it
## Observations, out of scope
## Open questions            | Question | Why it matters | Default in use |
## Inferred, not verified    "Inferred:" entries, each with the test that would prove it
## Evidence                  | ID | Kind | Source | Result |
## Judge verification
```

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
- Decisions of the user (D-n), pending questions (unattended run), plan changes needed
  (implementer, step 4): <each when there is one>

Base: <branch at hash>. Proposed branch: <name>. Stack facts: <versions, each with [E<n>]>.

## Verdict summary           | # | Requirement | Feasible / Feasible with risk / Not feasible | Key evidence [E<n>] |
## Current implementation    each fact with [E<n>]
## Options considered        with trade-offs and evidence; a small ticket has one option, given in Chosen design
## Chosen design             per file or component; FR -> change, and why
## Ordered implementation plan  numbered steps, each with its FR and every file it changes
## Test plan                 automated tests to add; proven adapter commands; browser checks with widths and states; each AC -> its check
## Risks, deploy and rollback
## Decisions for the user    | ID | Decision | Options | Ticket line |  only items that map to a ticket line
## Open questions
## Observations, out of scope
## Inferred, not verified
## Evidence
## Change log                a dated entry per revision: how the plan changed
## Judge verification
```

## 03-plan-review.md

The verifier's report at step 2, saved verbatim by the judge: the Findings table and the
one-line Claim audit; the Claim audit section alone when plan review is off. Then:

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
head: <HEAD at step 4, the commit hash after step 6>
files: <the changed files, comma separated>
untracked: <the user's, comma separated, or empty>
approval: pending
approved_on:
approval_sha256:
tree_sha256:
ticket_sha256:
commit:
---

# <KEY>: Implementation report

## Approval (step 5)         same fields as in 02
## Commit (step 6)           written by commit-approved.py: hash, message, git show --stat

## What was delivered        | FR | Change | Files |
## Static checks and tests   | Check | Command | Result |  proven adapter commands, then new tests, each with [E<n>]
## Acceptance criteria       | AC | Check | Before | After | Evidence [E<n>] |
## Browser checks            URL, measured viewport, state, console errors
## Regression checklist      | Item | Answer | Evidence |  items that do not apply share one row
## Findings during implementation
## Deviations from the plan  each one with the reason; open for the user at step 5
## Deployment notes and open items (For QA)
## Independent verification  the verifier's report verbatim, then Judge disposition
## Evidence
## Inferred, not verified
## Judge verification
```

## 05-pr.md

The judge writes it, in English. Title and Description are the text the user pastes.

```
# <KEY>: Pull request

Branch <branch> at <hash>, base <base branch>. Push command: <command>.

## Title
<KEY>: <summary>              (or the adapter's convention)

## Description
- <what changed>              1 to 3 bullets, one line each

Ticket: <URL>                 (or the key, when there is no tracker)

For QA: <action>              only when someone must act

## Automated review          steps.md, The PR and Options
PR: <URL>                    or PR: <URL or none>, "<the user's words>", <date>, head <hash>
State: <done | done, "<the user's words>" | fixes pending | pending, review not posted | failed>, <date>
Reviewer: <login>. Since: <time>. Waited: <minutes> min in <calls> calls.
Last observed: <the last observed line of wait-review.sh>      (pending or failed)
| # | Comment (URL) | Verdict: accepted or declined | Reason | Follow-up commit |
```

Example, a CSS change:

```
## Title
ABC-123: Align the footer links on mobile

## Description
- Stacks the footer links in one column below 768 px.

Ticket: https://example.atlassian.net/browse/ABC-123
```

Left out on purpose: why it was done, how it was tested, evidence, alternatives, unchanged
behaviour. They are in 01, 02 and 04.

The workflow resumes from the `PR:` and `State:` lines (SKILL.md section 2, rows 14a to 15a), the
same in `01-change.md`. `State: pending, no PR yet`, from an earlier version, is a PR still to find.
An older `05` may call it `PR review`, and may hold the longer outline with a claim audit: leave it
as it is.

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
## Claim audit               judge only: the verifier's claim audit of 06, verbatim
## Judge disposition         judge only
```

No claim beyond what 04 proves.
