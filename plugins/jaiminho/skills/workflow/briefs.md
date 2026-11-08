# Brief templates

Fill every `{{...}}` field. A field with nothing to put in it says `none`, never blank.
Paste content, not paths to plugin files: subagents cannot read files shipped in the
plugin. Paths inside the project are fine. Every brief carries the Proportion rule, the
ticket's size and its budgets, and the Commands rule: the common header for most roles, its
own lines for the commit brief. Each brief, a revision or a fix round included, goes in one
new Agent call with `run_in_background: false` that you wait for: never in the background,
never through SendMessage.

## Common header (start of every brief)

```
Ticket: {{KEY}}, {{title}}
Ticket folder: {{absolute path}}
Repository: {{ROOT}} on branch {{branch}} at {{short hash}}
Date: {{YYYY-MM-DD}}
Language of the documents: {{adapter option}}
Environment in scope: {{the environment the user named, or "local"}}
Ticket size: {{small | standard}} ({{the reason, from documents.md Size}})

Proportion (rule 11): documents, evidence and review rounds are sized to the ticket. A
one-line change gets a short analysis and a short plan. No step is skipped and no gate is
passed for the sake of speed, but nothing is padded. For a small ticket, use the short
outline given with your task; a section that does not apply is one line,
"Not applicable: <reason>". Evidence for every claim stays complete.
Budgets (small ticket; hard caps the judge measures, a document over its cap comes back to
you): {{01 under 300 words | 02 under 400 words, exactly one option unless the ticket asks for
alternatives | 04 under 500 words with the verifier's report | 05 under 250 words}}; at most 5
files in evidence/ for the whole ticket (now {{N}}); quote only the output lines that prove a
claim. Standard ticket: "no word cap".

Commands: run only the Run and verify commands below, the commands the approved plan names,
and read-only inspection that executes no project code (reading files, git status, git diff,
git log, git show, ls, grep). A probe that executes project code outside those (a one-off
script, an import, a test runner the project does not configure) runs in a copy in a
temporary directory outside the repository (mktemp -d), never in the repository. Before you
report, `git status --porcelain` in the repository shows nothing you created, except the files
the approved plan names when you are the implementer. Report a verification command as an
adapter fact only when the project's own configuration backs it (a manifest script, a config
file, a CI step); a tool that merely happens to be installed goes under Observations, out of
scope. A fact that contradicts a row whose Source is user is reported as a correction for the
user, not as a new row.

Ticket file, verbatim:
<<<
{{content of <KEY>.md}}
>>>

Tracker issue, verbatim (or why it could not be read):
<<<
{{title, description, acceptance criteria, relevant comments}}
>>>

Project facts from the adapter (cite only Status proven as verification):
- Sites and URLs: {{rows in scope}}
- Run and verify: {{rows: purpose | command | status | checked}}
- Design source: {{value}}; widths to measure: {{value}}
- Tools (browser automation, tracker, design) for {{work | personal}}: {{provider per capability, from the Tools rows}}
- Access: {{how to get in, never the secret}}
- Known gaps: {{bullets}}
- Pending questions: {{rows}}

Binding scope statements from User comments: {{quote them, or none}}
{{pasted skill text, when the ticket names a bundled skill}}
```

## Analyst, step 1

```
{{common header}}

Task: write {{ticket folder}}/01-functional-analysis.md, functional only: what must
change and why, no implementation. Follow this outline and front matter exactly:
{{outline of 01 from documents.md; for a small ticket, its short form}}

Measure the current behaviour on {{environment}}: {{URLs, pages, widths, states to check}}.
Save raw output under {{ticket folder}}/evidence/.
Leave the front matter at status: draft; the judge sets final after validating it.
```

## Analyst, step 2

```
{{common header}}

Functional analysis (final): {{ticket folder}}/01-functional-analysis.md

Task: write {{ticket folder}}/02-technical-plan.md: current implementation with
file:line, feasibility verdict per requirement, options, chosen design, ordered plan,
test plan, risks and rollback. Follow this outline and front matter exactly, with
status: draft and approval: pending (the judge sets final after validating it):
{{outline of 02 from documents.md; for a small ticket, its short form}}

Every plan step maps to an FR of 01 and names the files it changes. The test plan covers
every AC with a check that would fail without the change, using the proven commands above.
Small ticket: exactly one option, unless the ticket asks for alternatives.
```

## Analyst, revision

```
{{common header}}

Document to revise: {{path}}
Requests, verbatim ({{from the user | from the judge's disposition of 03-plan-review.md}}):
{{numbered list}}

Task: change only what the requests cover, keep the outline and the budget, add a dated
entry to the document's change log section, and leave the front matter and the Approval
section as they are (the judge resets them after validating the revision).
```

## Verifier, plan review

```
{{common header}}

Under review: {{ticket folder}}/01-functional-analysis.md and
{{ticket folder}}/02-technical-plan.md, against the repository at {{short hash}}.

Task: attack the plan. Feasibility claims and their evidence; mapping from each ticket
line to FR to plan step; deploy, cache and cross-site effects; acceptance criteria a broken
implementation would still pass; test plan gaps; details from the ticket or design that
the plan drops; open questions the plan resolves without the user.
Attack budget: {{small: at most 5 attack inputs and 2 mutants | standard: as the plan needs}}.
Return your report; the judge saves it as 03-plan-review.md.
```

## Implementer, step 4

```
{{common header}}

Approved plan: {{ticket folder}}/02-technical-plan.md (approved {{date}}).
User decisions, verbatim: {{D-1 ...}}
Work in: {{repository or worktree path}}, branch {{branch}}, base {{base hash}}.

Task: implement the plan's steps in order, with tests, touching only the files the plan
names. Run the proven checks that cover the touched files. Do not commit. If the plan is
wrong or incomplete, stop at that point and report what it needs; do not work around it.
Leave `git status --porcelain` showing only the plan's files: delete caches or scratch files
your commands created there. Write sections 1 to 8 and 10 of
{{ticket folder}}/04-implementation-report.md with this outline and front matter
(status: draft, approval: pending, commit empty; the judge sets final after validating it):
{{outline of 04 from documents.md; for a small ticket, its short form}}

Regression checklist, answer every item with evidence or "not applicable" and why:
{{pasted "Before declaring a risky change done" list, plus the lessons that apply}}
```

## Verifier, implementation

```
{{common header}}

Approved plan: {{ticket folder}}/02-technical-plan.md
Implementation report: {{ticket folder}}/04-implementation-report.md
Diff to review: {{repository or worktree}}, `git diff {{base}}...{{branch}}` plus the
working tree.

Task: attack the implementation. Diff against the plan (missing steps, extra changes);
each AC with your own evidence; whether each new test fails without the change; the
regression checklist below; interactive states after markup changes; widths between the
breakpoints; the real trigger of any error path.
Attack budget: {{small: at most 5 attack inputs and 2 mutants | standard: as the diff needs}}.
Mutants and probes run in a copy outside the repository.
Regression checklist:
{{pasted list}}
Return your report; the judge appends it to 04 as "Independent verification".
```

## Implementer, fix round

```
{{common header}}

Findings to fix, verbatim, with the judge's disposition:
{{ID | finding | required fix}}
User requests, verbatim, if any: {{list or none}}

Task: fix exactly these, add or adjust tests, re-run the checks, and update the affected
sections of 04-implementation-report.md with a dated note per fix, within the budget. Do not
commit. Leave `git status --porcelain` showing only the plan's files.
```

## Implementer, commit

```
Repository: {{path}}, branch {{branch}}. The user approved the implementation on {{date}}.
Ticket size: {{small | standard}}. Proportion (rule 11): sized to the ticket, nothing
skipped, nothing padded; the commit is exactly the approved files and message.
Commands: only git add of the listed files, git commit, git show and git status.

Commit exactly these files: {{list}}
Message, verbatim:
<<<
{{message}}
>>>

Do not push. Do not stage anything else, and nothing under the plans dir. Report the hash,
`git show --stat HEAD`, and anything a hook changed or rejected.
```

## Analyst, PR text

```
{{common header}}

Implementation report (approved): {{ticket folder}}/04-implementation-report.md
Commit: {{hash}} on {{branch}}, base {{base branch}}. PR target and tool: {{adapter}}.

Task: write {{ticket folder}}/05-pr.md in English with this outline (small ticket: under
250 words):
{{outline of 05 from documents.md; for a small ticket, its short form}}
Every statement must map to evidence in 04 or to the diff. Items recorded as open stay
open under "For QA".
```

## Analyst, tracker comment

```
{{common header}}

Sources: {{ticket folder}}/04-implementation-report.md and 05-pr.md.

Task: write {{ticket folder}}/06-tracker-comment.md, plain text ready to paste, in
English, answering what the tracker issue asked, with the measured result and the PR
link if it exists. No claim beyond what 04 proves.
```
