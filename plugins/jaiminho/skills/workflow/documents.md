# Ticket folder documents

```
<ticket folder>/
  <KEY>.md                     ticket file (from /jaiminho:ticket)
  01-functional-analysis.md    step 1
  02-technical-plan.md         step 2, approval of step 3 at the top
  03-plan-review.md            step 2, optional independent review
  04-implementation-report.md  step 4, approval of step 5 and commit of step 6 at the top
  05-pr.md                     step 7
  06-tracker-comment.md        optional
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
disposition, Automated review), so recording the answer does not change it, and any other edit
does.

The ticket file's front matter (template `templates/ticket.md`, written by
`/jaiminho:ticket`): `ticket`, `title`, `tracker_url`, `site`, `created`, `status`. Its
`status` is one of `todo` (written by the ticket skill), `analysis`, `plan-approval`,
`implementation`, `implementation-approval`, `commit`, `pr`, `done`, `rejected` (set by the
workflow).

Evidence conventions, in every document: `path:line` relative to the repository root;
`[cmd]` with the command and only the output lines that prove the claim; `[http]` with URL,
status and relevant headers; `[browser]` with URL, measured viewport and state. Longer output
goes in `evidence/` and is cited by file name.

## Size

Proportion (rule 11): documents, evidence and review rounds are sized to the ticket. The
judge, not a subagent, sets the size once, before the first brief, from the ticket text, the
tracker issue and the adapter, and states it with its reason in every brief:

- `small`: the change touches one or two files (the files the ticket names or clearly
  implies), needs no design (no design link, frame or visual detail to match) and no data
  migration (no schema, database, stored content or configuration import to change).
- `standard`: anything else, and any ticket the judge is unsure about. When step 1 or step 2
  shows that a small ticket is bigger (a third file, a design, a migration), the judge makes it
  standard, says so in Judge verification and in every later brief.

**Budgets for a small ticket** (hard caps, measured by `doc-check folder <ticket folder> --size
small`, which counts the words of the body without the judge's sections):

| Item | Cap |
|---|---|
| `01-functional-analysis.md` | under 300 words |
| `02-technical-plan.md` | under 400 words, exactly one option unless the ticket asks for alternatives |
| `04-implementation-report.md` | under 500 words, the verifier's report in section 9 included |
| `05-pr.md` | under 250 words |
| `evidence/` | at most 5 files |
| Verifier, per review | at most 5 attack inputs and 2 mutants |
| Command output quoted in a document | only the lines that prove the claim |

A document over its cap is a defect: the judge sends it back to its author with the count to
reach; it never trims the text itself. A small ticket uses the short form given under each
outline: the listed sections in full, the others merged into them or one line each,
`Not applicable: <reason>`. The front matter, the Approval section, the evidence for every
claim and the `Judge verification` section are never dropped. A standard ticket uses the full
outline, with no word cap; a section that does not apply is still one line,
`Not applicable: <reason>`.

Each document ends with a `Judge verification` section that only the judge writes: what
was re-run, the result, and corrections made. Apart from the front matter, the Approval
section and that section, the judge writes nothing in a subagent's document except a
verifier's report saved verbatim with its Judge disposition, the Commit section of `04` and the
Automated review section of `05`.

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
## 3. Current behaviour      measured, one row per fact, each with evidence
## 4. Claims in the ticket   | Claim | Verdict: confirmed, refuted, unverified | Evidence |  (when the ticket states facts)
## 5. Scope                  pages, sites, states, widths, each mapped to a ticket line
## 6. Functional requirements  FR-n, each with its ticket line
## 7. Design details         | Element | Property | Value | Source |  every detail; for a missing frame: the derived value and how it was measured
## 8. Acceptance criteria    AC-n: before -> after, measurable, with the check that proves it
## 9. Non-goals
## 10. Observations, out of scope
## 11. Open questions        | Question | Why it matters | Default in use |
## 12. Observed and inferred  inferred statements, each with the test that would prove it
## 13. Evidence files
## Judge verification
```

Short form (small ticket, under 300 words): sections 1, 2, 3, 6, 8, 10, 11 and Judge
verification. Section 5 is one line in section 2; 4, 7, 9, 12 and 13 are one line each, or
omitted when empty.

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
- Re-checked by the judge before asking: <commands and results>
- Decisions for the user: | ID | Decision | Options | Ticket line |
- Pending questions (unattended run): <list>
- Plan changes needed (implementer, step 4): <list, or none>

Base: <branch at hash>. Proposed branch: <name>. Stack facts: <versions with file:line>.

## 0. Verdict summary        | # | Requirement | Feasible / Feasible with risk / Not feasible | Key evidence |
## 1. Current implementation  with file:line
## 2. Options considered     with trade-offs and evidence
## 3. Chosen design          per file or component; FR -> change
## 4. Ordered implementation plan  numbered steps, each with its FR and files
## 5. Test plan              automated tests to add; proven adapter commands; browser checks with widths and states; each AC -> its check
## 6. Risks, deploy and rollback
## 7. Decisions for the user  only items that map to a ticket line
## 8. Open questions and unverified points
## 9. Observations, out of scope
## 10. Plan review outcome   findings from 03 and how the plan changed
## Change log                dated entries for each revision
## Judge verification
```

Short form (small ticket, under 400 words): Approval, then sections 0, 1, 4, 5, 7, 10, Change
log and Judge verification. Sections 2 and 3 become one paragraph in section 4: the one option
chosen and why (a second option only when the ticket asks for alternatives); 6, 8 and 9 are
one line each. Section 4 names every file the change touches.

## 03-plan-review.md

The verifier's report, saved verbatim by the judge (header, Findings table with
BLOCKING / RISK / LOOSE / REJECTED, Evidence per finding, Attacks tried that failed,
Observations, out of scope, Artifacts written by commands, Verdict), followed by:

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
## 2. Static checks and tests  | Check | Command | Result |  proven adapter commands, then new tests
## 3. Acceptance criteria    | AC | Check | Before | After | Evidence |
## 4. Browser checks         URL, measured viewport, state, console errors
## 5. Regression checklist   | Item | Answer | Evidence |
## 6. Findings during implementation
## 7. Deviations from the plan  none, or each one with the reason; open for the user at step 5
## 8. Deployment notes and open items (For QA)
## 9. Independent verification  the verifier's report verbatim, then Judge disposition
## 10. Evidence index
## Judge verification
```

Short form (small ticket, under 500 words with section 9): Approval, Commit, sections 1, 2,
3, 5, 7, 9 and Judge verification. Section 4 is one line when no page changed; 6, 8 and 10 are
one line each. `head` is HEAD at step 4 and the commit hash after step 6.

## 05-pr.md

```
# <KEY>: Pull request

Branch <branch> at <hash>, base <base branch>. Not pushed: pushing and opening the PR
are the developer's steps. Push command: <command>.

## Title
<KEY>: <summary>              (or the adapter's convention)

## Description
## Summary                   what changed and why, with the ticket link
## Changes                   per FR
## Test plan                 checks run, with results
## For QA                    open items, recorded failures not accepted by anyone, deploy notes

## Automated review          judge only; option "Wait for automated PR review" (steps.md, Options)
State: <done | pending, no PR yet | pending, review not posted | failed>, <YYYY-MM-DD>
PR: <URL>. Reviewer: <login>. Since: <time>. Waited: <minutes> min in <calls> calls.
Last observed: <the last observed line of wait-review.sh>      (pending or failed)
| # | Comment (URL) | Verdict: accepted or declined | Reason | Follow-up commit |
```

In English. Every statement maps to evidence in 04 or to the diff. Small ticket: under 250
words, each section a few lines; For QA still lists every open item. The Automated review
section is the judge's, written after the PR exists; it does not count toward the budget. Its
`State:` line is what the workflow resumes from (SKILL.md section 2): anything but `done` with
the option on resumes at the wait. An older `05` may call it `PR review`.

## 06-tracker-comment.md

Plain text, ready to paste, in English. It answers the questions the tracker issue asked
and reports the measured result, with the PR link if the PR exists.
