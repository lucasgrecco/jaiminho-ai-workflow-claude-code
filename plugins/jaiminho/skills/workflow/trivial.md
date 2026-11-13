# The trivial path

For a ticket whose `size` is `trivial` (SKILL.md section 1, item 8). It replaces steps 1 to 7
for that ticket: one implementer call, one document (`01-change.md`), your own re-run of the
single check, one approval gate, the commit and push, a short PR text and the PR. No
functional analysis, plan, plan review, verifier call before the commit or separate claim
audit runs: this is the one exception to "no step is skipped" (contract 17). Steps 8 to 10
(the automated review, its fixes, the validation on dev) run as `steps.md` says, when on. Everything else holds unchanged: the golden rule, the claim form of
`documents.md` (the golden-rule block below carries it), the Evidence table, the "Re-checked"
line rule, the commands rule, read-only trackers, blocking delegation without `model` or
`effort`, and the approval gate before the commit. `doc-check` is
`python3 ${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py`.

## Criteria (all required)

1. One file or one configuration value changes.
2. The ticket states the exact target and the exact new value, or the exact asset.
3. No logic, schema, dependency, access, security, data or content-model change.
4. Reverting one commit undoes it.
5. One check proves it: a proven Run and verify command, a screenshot at the adapter's widths
   for a visual change, a rendered value, or a grep.

`doc-check size` printing `trivial_blockers=none` is required, not sufficient: you read the
ticket against the five criteria. Doubt means `small`. You judge the ticket text, not the code:
the implementer's first task checks the target and its value, and a mismatch escalates.

## Change (resume row 4a)

Before the brief, each command on its own:

- Work directory and branch as step 4 of `steps.md` (Before the brief) says: the adapter's
  Branch naming; Worktree per ticket `yes`: the adapter's proven worktree command, otherwise
  `git worktree add -b <branch> ../<repo>--<KEY> <default branch>`; `no`: `git switch -c
  <branch>` in ROOT, unless the current branch already is the ticket branch. Base: `git
  rev-parse HEAD` there.
- Read only the section "Golden-rule block" of `${CLAUDE_PLUGIN_ROOT}/skills/workflow/briefs.md`
  (from its heading to the next `## `, with the Read tool's offset and limit), not the whole
  file, and paste that block, filled, first in each brief below.

**Brief "Implementer, trivial"**: one Agent call, `subagent_type: jaiminho:implementer`,
`run_in_background: false`. A revision after `changes-requested` is the same brief with the
user's requests verbatim, in a new call.

```
{{golden-rule block}}

Ticket: {{KEY}}, {{title}}
Ticket folder: {{absolute path}}
Work in: {{repository or worktree path}}, branch {{branch}}, base {{base hash}}
Date: {{YYYY-MM-DD}}. Language of the documents: {{adapter option}}. Environment: {{local, or the one the user named}}
Ticket size: trivial ({{reason}}). Trivial path: one change, one document, no analysis, plan or
review. Proportion: nothing padded, evidence complete.
User requests, verbatim (a revision only): {{list or none}}

Commands: only the Run and verify rows below, the git commands this task names, and read-only
inspection (reading files, git status, git diff, git show, ls, grep). Any other probe runs in a
copy outside the repository (mktemp -d). Do not commit or push. Trackers are read-only: never
post, comment, transition or edit anything in a tracker.

Ticket file, verbatim:
<<<
{{content of <KEY>.md}}
>>>
Tracker issue, verbatim (or why it could not be read):
<<<
{{title, description, acceptance criteria}}
>>>
Run and verify: {{rows: purpose | command | status}}. Widths to measure: {{value}}. Browser
tool: {{provider, or none}}.

Task:
1. Find the target the ticket names and its current value. The one check: {{the check: a proven
   command, a grep, a rendered value, or a screenshot at each width}}.
2. Stop before you edit anything when the change needs a second file, the target or its
   current value is not what the ticket says, the check cannot run, or anything is uncertain.
3. Before: run the check before you edit, on the base where it can read it, e.g.
   `git show {{base}}:<file> | grep -n '<pattern>'` (row E1). Then change that one file only,
   exactly to the value the ticket states.
4. After: run the same check on the working tree (E2), then
   `python3 {{doc-check path}} size {{ticket file}} --diff --repo {{work dir}}` (E3). A failed
   check, `trivial_diff=over` (more than one file or more than 20 changed lines) or
   `trivial_diff=empty` is a stop.
5. On a stop: restore what you changed (`git restore -- <file>`; delete a file you created),
   keep the evidence, and write section 2 as "Not made: <reason> [E<n>]".
6. Write {{ticket folder}}/01-change.md with this outline and front matter, at most 150 words
   outside the Evidence table (the judge measures it; status: draft, approval: pending):
{{outline of 01-change.md below}}
7. Run `python3 {{doc-check path}} claims {{ticket folder}}/01-change.md` and fix every flag.
   `git status --porcelain` in the work directory shows only the one file (nothing on a stop).
Report: the report block of your agent definition, with `Escalate: no` or
`Escalate: <reason>` as its first line.
```

**Re-check yourself** (each a `J<n>` row of the Judge verification table):

1. The report says `Escalate:` with a reason: go to Escalation.
2. `git status --porcelain` in the work directory: exactly the one file. A second changed or
   untracked file is an escalation.
3. Re-run the after check (J1) and, when it reads the base (`git show <base>:<file>`), the
   before check (J2), and run `git diff -- <file>` (J3): the removed and added lines are the
   ticket's before and after values, nothing else. A failed check or another value is an
   escalation.
4. `doc-check size <ticket file> --diff --repo <work dir>` (J4): `trivial_diff=ok`, else
   escalation.
5. `doc-check claims` on `01-change.md` and `doc-check folder <ticket folder> --size trivial`:
   an open flag or `over=yes` goes back to the implementer once, in a new call with the flag
   lines; a second failure is recorded and you stop for the user (step N failed: "trivial
   change failed").

**Record**: the Judge verification section (J table, the `claims=` and `budget=` verdicts),
then front matter `status: final`, `approval: pending`, `branch`, `base`, `head` (HEAD now),
`files` (the one file) and `tree_sha256` (what `doc-check tree <work dir> -- <file>` prints:
the tree you verified and the user is asked to approve). Ticket `status:
implementation-approval`.

## Gate (resume row 4b)

As SKILL.md section 4, on `01-change.md`. The Approval section and the question are your text,
in the claim form: what changes (file, before, after) with the `[J<n>]` that show it.

- Attended: ask in at most six lines; options approve, request changes, reject. Record
  `approval`, `approved_on`, the user's words verbatim, and `approval_sha256` (the
  `body_sha256` that `doc-check doc` prints).
- Unattended: write what is to be approved in the Approval section, keep `approval: pending`
  with `approved_on` and `approval_sha256` empty, and stop: `<KEY>: stopped at trivial gate.`
- `changes-requested`: Change again with the user's requests; empty `approved_on`,
  `approval_sha256` and `tree_sha256`, `approval: pending`; then this gate again.
- `rejected`: `ticket_sha256` (the ticket file's `body_sha256`), ticket `status: rejected`;
  stop. The change stays uncommitted in the work directory; "Needed from you" names
  `git restore -- <file>` to discard it. You never revert code yourself.

## Commit, push and PR text (resume rows 4c and 4d)

Before the brief, `doc-check tree <work dir> -- <file>` must print the recorded
`tree_sha256`. Anything else: `approval: pending`, empty `approved_on`, `approval_sha256` and
`tree_sha256`, say why, and run the gate again.

**Brief "Implementer, trivial commit"** (one blocking call; a resumed run sends only the
parts not done: the push when `commit` is recorded and `pushed` is empty, the PR section for
row 4d). The push line is `git push -u origin <branch>`, or `none` with the option "Push and
open the PR" off:

```
{{golden-rule block}}

Repository: {{work dir}}, branch {{branch}}. The user approved {{ticket folder}}/01-change.md on {{date}}.
Ticket size: trivial. Proportion: nothing padded. Commands: only git add of the listed file,
git commit, git show, git status, the push line below when it names a command, and the edit
of the PR section below. Stage nothing else and nothing under the plans dir; never skip
hooks, never force-push. Trackers are read-only.

1. Commit exactly this file: {{file}}. Message, verbatim:
<<<
{{message: the adapter's Commit message convention, in English, describing the approved change}}
>>>
2. In 01-change.md, write the "## PR" section between "## 5. Evidence" and "## Judge
   verification": a line "Title: <title>" (the adapter's PR convention) and a description in
   English, at most 80 words in all, in the claim form, citing only rows already in its Evidence
   table. Change nothing else in the document: the approved text is hashed.
3. Run `python3 {{doc-check path}} claims {{ticket folder}}/01-change.md` and fix every flag in
   the PR section.
4. Push: {{`git push -u origin <branch>`, exactly this command, or "none: do not push"}}.
Report the hash, `git show --stat HEAD`, the output of the push, and anything a hook changed
or rejected, as the commands printed it.
```

**Re-check yourself** (J rows): `git show --stat HEAD` holds exactly the one file and nothing
from the plans dir; `git log -1 --format=%B` is the message you sent; `doc-check tree <work
dir> --rev HEAD -- <file>` prints the recorded `tree_sha256`; `git status --porcelain` is clean
for the file; `doc-check doc 01-change.md` still prints `approval_check=match` (the PR and
Commit sections are outside the hash); `doc-check claims` and `doc-check folder --size
trivial` (`pr_over=no`) as in Change, the PR section included; with the push,
`git ls-remote --heads origin <branch>` prints the commit hash.

**Record**: the Commit section (hash, message, `--stat`, the `ls-remote` line), front matter
`commit` and `head` (the new hash) and, with the push, `pushed`; ticket `status: pr`. A push
that fails: `trivial change failed`, with the error in "Needed from you" (`steps.md`, step 6).

## After the PR text (resume row 4e)

Rows 15 to 20 of SKILL.md section 2, as `steps.md` says, with `01-change.md` in place of
`05-pr.md` and of `04`; read only the sections of `steps.md` that run:

- **The PR** (step 7, part 4): look for it; none and the push on: brief "Implementer, open
  PR" (`briefs.md`) with the Title line of the `## PR` section as the title and the rest of
  that section as the body; none and the push off: stop until the developer opens it. Record
  the `## Pull request` section (outline in `documents.md`, 05) after `## PR`.
- **Automated review and its fixes** (steps 8 and 9), when "Wait for automated PR review" is
  on: the `## Automated review` section goes in `01-change.md`. A fix stays in the one file.
- **Validation on dev** (step 10), when on: one verifier call, `07-dev-validation.md`, with
  the one check of `01-change.md` run against dev. It is the only verifier call of the path.
- **Close**, only as `steps.md` (Close) allows: ticket `status: done`, layout `board` moves
  the folder to `DONE/`, and the stop (SKILL.md section 6) names `01-change.md`, the commit
  hash and the PR URL.

## Escalation (one-way)

Escalate when the implementer reports `Escalate:`, a re-check above fails, the diff has a
second file or more than 20 changed lines, the target or a value differs from the ticket, or
you doubt the class; also when the user's Override moves the ticket off `trivial`.

1. When `git status --porcelain` in the work directory shows anything the trivial attempt
   changed, one blocking call "Implementer, trivial restore": the golden-rule block, the work
   directory and the exact files to restore with `git restore --` (or delete, when created);
   nothing else.
2. Ticket front matter: `size: small`, `size_set_by: judge`, `size_reason: escalated from
   trivial on <date>: <reason>`.
3. `01-change.md` front matter: `status: escalated` and `ticket_sha256` (the ticket file's
   `body_sha256` from `doc-check doc`). Its evidence is kept, not discarded.
4. Print the size line again (`<KEY>: size small (judge): escalated from trivial: <reason>.`)
   and continue at SKILL.md section 2, which now runs step 1. The step 1 brief carries, under
   "Evidence from the trivial attempt", the escalation reason and the Evidence table of
   `01-change.md` verbatim; the analyst re-runs or re-reads what 01 cites.

The ticket is never trivial again (SKILL.md section 1, item 8) unless the user edits the
ticket after the escalation and its Overrides say `Size: trivial`.

## 01-change.md

```
---
ticket: <KEY>
document: change
status: draft
date: <YYYY-MM-DD>
branch: <branch>
base: <hash>
head: <hash>
files: <the one file>
approval: pending
approved_on:
approval_sha256:
tree_sha256:
ticket_sha256:
commit:
pushed:
---

# <KEY>: Trivial change

## Approval                 judge only: decision, the user's words verbatim, [J<n>] re-checked before asking
## Commit                   judge only, after the commit: hash, message, git show --stat

## 1. Requirement           the ticket's requirement, quoted verbatim, with its source
## 2. Change                | File | Before | After | Evidence |  one row, file:line; or "Not made: <reason> [E<n>]"
## 3. Check                 the one check: command, before result [E1], after result [E2], diff size [E3]
## 4. Inferred, not verified  "Inferred:" entries with the test that would prove them, or "None."
## 5. Evidence              | ID | Kind | Source | Result |
## PR                       after the commit: "Title: ...", then at most 80 words
## Pull request             judge only, once the PR exists: URL, state, base, head, who opened it
## Automated review         judge only, with that option on (documents.md, 05)
## Judge verification       judge only: | ID | Kind | Source | Result | Verdict |, claims= and budget= verdicts
```

At most 150 words outside the Evidence table and the judge-only sections; the PR section at
most 80 (`doc-check folder --size trivial`). The body hash leaves out Approval, Commit, PR,
Pull request, Judge verification and Automated review, so recording the answer and writing the PR text after
it do not change it.
