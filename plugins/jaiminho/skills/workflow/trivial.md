# The trivial path

For a ticket whose `size` is `trivial` (SKILL.md section 1, item 8): one mechanical change, the
same in any number of files. It replaces steps 1 to 7 (contract 17): one implementer call, one
document (`01-change.md`), your two re-checks, one gate, the commit and a short PR text. No
analysis, plan, verifier or claim audit runs. The golden rule, the claim form, read-only trackers,
blocking delegation and the gate before the commit hold unchanged. `doc-check` is
`python3 ${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py`.

## Change (resume row 4a)

Before the brief, each command on its own:

- `git status --porcelain --untracked-files=no` in the work directory (ROOT, or the new worktree)
  prints nothing, or only files that a `draft` or `final` `01-change.md` names in `files`: this
  attempt left them. Anything else is the user's uncommitted work: stop, "trivial change failed", and
  name the files, touching nothing.
- The user's untracked files (`untracked:` of `01-change.md` on a resume, else `untracked=` of
  `doc-check size <ticket file> --diff --repo <work dir>`) are never edited, put in `files` or
  committed. A change that needs one is the same stop.
- Branch, named as the adapter's Branch naming says. Worktree per ticket `yes`: the adapter's
  proven worktree command, otherwise `git worktree add -b <branch> ../<repo>--<KEY> <default
  branch>`. `no`: `git switch -c <branch>` in ROOT, unless the current branch already is the ticket
  branch. Base: `git rev-parse HEAD` there. From round 2 on, all three come from `steps.md`, New round,
  part 3.
- Read only the section "Golden-rule block" of `${CLAUDE_PLUGIN_ROOT}/skills/workflow/briefs.md`
  (from its heading to the next `## `, with offset and limit). It goes first in the brief, filled. From
  round 2 on, also the section "Round block" after it.

**Brief "Implementer, trivial"**: one Agent call with `subagent_type: jaiminho:implementer`,
`run_in_background: false` and `effort: medium` (the only brief that passes `effort`). The expected
files, the values and the check come from your look at step zero; after a trivial Override, or on a
resume, take the same look now. A revision after `changes-requested` is the same brief, in a new call.

```
{{golden-rule block}}
{{round block, from round 2 on}}

Ticket: {{KEY}}, {{title}}. Size: trivial ({{reason}}).
Ticket folder: {{absolute path}}. Date: {{YYYY-MM-DD}}. Language of the documents: {{adapter option}}
Work in: {{repository or worktree path}}, branch {{branch}}, base {{base hash}}
Environment: {{local, or the one the user named}}
Expected files: {{paths}}
Untracked, the user's, not to be touched: {{the list, or none}}
Values: {{before -> after, or the list, sheet or design value the ticket takes them from}}
The one check: {{a proven command, a grep, a rendered value, or a screenshot at each width}}
Run and verify: {{rows: purpose | command | status}}. Widths: {{value}}. Browser tool: {{provider, or none}}
User requests, verbatim (a revision only): {{list or none}}

Ticket file, verbatim:
<<<
{{content of <KEY>.md}}
>>>
Tracker issue, verbatim (or why it could not be read):
<<<
{{title, description, acceptance criteria}}
>>>

Task:
1. Find the target in each expected file. Before you edit, run the check on the base (row E1),
   e.g. `git grep -n '<pattern>' {{base}} -- <files>`.
2. Make the change and nothing else. Another file that needs the same mechanical change is part of
   it: change it too and name it in your report.
3. Run the same check on the working tree (E2), then
   `python3 {{doc-check path}} size {{ticket file}} --diff --repo {{work dir}}
   --expect {{expected files}} --ignore "{{untracked}}"`.
4. Write {{ticket folder}}/01-change.md: the front matter, title, Change and Evidence sections of
   the outline below (the judge adds the rest, and a revision keeps it); `files` is every `diff_file` step 3 printed. Run
   `python3 {{doc-check path}} claims` on it and `python3 {{doc-check path}} folder {{ticket
   folder}} --size trivial`: fix every flag, and leave 80 words of the cap for the judge's sections.
Stop when the target or its current value is not what the ticket says, the check cannot run or
fails, `trivial_diff=empty`, an unexpected file needs another kind of change, one of the untracked
paths must change, or a risk shows (logic, a data or schema migration, a deploy or update hook,
database content, access or security, a new or upgraded dependency, any open choice between fixes). Then restore what you changed
(`git restore -- <file>`; delete a file you created) and write the Change section as "Not made:
<reason> [E<n>]".
`git status --porcelain` ends with only the changed files (none on a stop) and the untracked ones.
Do not commit.
Report, nothing else: `Escalate: no` or `Escalate: <reason>`; the files changed; the check, before
and after; the last lines of the three doc-check commands; adapter facts learned, or none.
Outline of 01-change.md: {{outline below}}
```

**Re-check yourself** exactly two things, each a `J<n>` row of Judge verification:

- J1, the diff: `doc-check size <ticket file> --diff --repo <work dir> --ignore "<untracked>"` for
  the files, `git diff` for the lines (read a new file). They are the ticket's mechanical change,
  and nothing else.
- J2, the one check, re-run on the working tree.

`Escalate: <reason>`, or a J1 or J2 that fails: Escalation. An open `claims` flag or `budget=over`
in the report goes back to the implementer once.

**Record**: the J table; front matter `status: final`, `files` (the `diff_file=` names of J1, not
`git status` ones), `tree_sha256` (`doc-check tree <work dir> -- <files>`: the
content you verified and the user approves). Ticket `status: implementation-approval`.

## Gate (resume row 4b)

As SKILL.md section 4, on `01-change.md`: say what changes (files, before, after) with `[J1, J2]`
and, with "Push and open the PR" on, that approving also pushes the branch and opens the PR.

- Attended: ask in at most six lines, the first starting `<KEY> (trivial): ` (SKILL.md section 6);
  options approve, request changes, reject. Record
  `approval`, `approved_on`, the user's words verbatim, and `approval_sha256` (`body_sha256` of
  `doc-check doc`).
- Unattended: write what is to be approved in the Approval section, keep `approval: pending`, and
  stop: `<KEY> (trivial): stopped at trivial gate.`
- `changes-requested`: the Change part again with the user's requests; `approval: pending`, with
  `approved_on`, `approval_sha256` and `tree_sha256` empty; then this gate again.
- `rejected`, on a review fix (`State: fixes pending`): `steps.md`, Fixes pending, part 3. Otherwise
  `ticket_sha256` (the ticket file's `body_sha256`), ticket `status: rejected`; stop.
  The change stays uncommitted; "Needed from you" names `git restore -- <files>` to discard it.
  You never revert code yourself.

## Commit and PR text (resume rows 4c and 4d)

You do both, in the turn of the approval, with no brief and no subagent.

1. **Commit**: `python3 ${CLAUDE_PLUGIN_ROOT}/bin/commit-approved.py <01-change.md> --repo <work
   dir> --message "<one subject line, the adapter's Commit message convention, in English>"`.
   `--follow-up` when `commit` is recorded; `steps.md`, Fixes pending, answers its refusals first.
   Exit 0: the commit is recorded; re-run nothing. A reason that says to run the gate again (exit 3
   or 4): say why, correct what it names, set `approval: pending` with `approved_on` and
   `approval_sha256` empty, then the re-checks, Record and the gate again. Any other reason: stop,
   "trivial change failed", with the script's reason. Never bypass a hook.
2. **PR text**: a `## PR` section before `## Judge verification`: `Title: <title>` (the adapter's
   PR convention), a blank line, 1 to 3 bullets of what changed, the ticket link, and "For QA:
   <action>" only when someone must act. At most 40 words, URLs left out. No reason, test or
   evidence.
3. **Check**: `doc-check pr <01-change.md> --size trivial --repo <work dir>` prints `pr=ok`, and
   each bullet matches the diff of J1. Fix the wrong sentence; no second round.

Row 4d (commit recorded, no PR section): parts 2 and 3 only. Ticket `status: pr`.

## After the PR text (resume row 4e)

`steps.md`, "The PR", then "Wait for automated PR review" (Options) when it is on, both written in the
`## Automated review` section of `01-change.md`. Then Close; the stop names `01-change.md` and the
commit hash.

## Escalation (to small, or the next class of `allowed_sizes`; one way)

When the implementer reports `Escalate: <reason>`, J1 shows an unexpected file that is not the same
mechanical change or another value than the ticket's, J2 fails, a risk appears, `doc-check size`
prints `size_check=not-allowed` before the commit, or the user moves the ticket off `trivial`:

1. When the work directory still shows the attempt's changes, one blocking call "Implementer,
   trivial restore": the golden-rule block, the work directory and the exact files to
   `git restore --` (or delete, when created); nothing else.
2. A class the user set stays: `01-change.md` `status: failed` with `ticket_sha256` as below, and
   stop, "trivial change failed", with the reason; "Needed from you" is the word `small` or an edited
   ticket (resume row 3a). Otherwise, or once the user says it, go on.
3. Ticket front matter: `size: small` (`standard` when `allowed_sizes=` has no `small` and the user did
   not name the class), `size_set_by: judge` (`user` when the user named it),
   `size_reason: escalated from trivial on <date>: <reason>`. Then `01-change.md`: `status:
   escalated` and `ticket_sha256` (the ticket file's `body_sha256`). Its evidence is kept.
4. Run `doc-check size` again (SKILL.md section 1, item 8) and continue at SKILL.md
   section 2, which runs step 1; its brief
   carries the escalation reason and the Evidence table of `01-change.md`.

The ticket is trivial again only when the user says so: one word, or `Size: trivial` in the Overrides
of a ticket edited after the escalation.

## 01-change.md

```
---
status: draft
branch: <branch>
files: <every changed file, comma separated>
untracked: <the user's, comma separated, or empty>
approval: pending
approved_on:
approval_sha256:
tree_sha256:
commit:
---

# <KEY>: Trivial change

## Approval                 judge: decision and date, the user's words verbatim, [J1, J2]
## Commit                   written by commit-approved.py
## Change                   | File | Before | After | Evidence |  or "Not made: <reason> [E<n>]"
## Evidence                 | ID | Kind | Source | Result |  E1 the check before, E2 after
## PR                       judge, after the commit
## Judge verification       judge: | ID | Kind | Source | Result | Verdict |  J1 the diff, J2 the check
```

At most 200 words, the front matter and the Change and PR sections left out (`doc-check folder
--size trivial`). An `## Inferred, not verified` section is added only when it has
an entry. An older `01-change.md` with a longer outline resumes as it is.
