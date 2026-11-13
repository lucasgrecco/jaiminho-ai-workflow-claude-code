# Brief templates

Fill every `{{...}}` field. A field with nothing to put in it says `none`, never blank.
`{{doc-check path}}` is the absolute path of `${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py`.
Paste content, not paths to plugin files: subagents cannot read files shipped in the
plugin. Paths inside the project are fine. Every brief carries the golden-rule block, the
Proportion rule, the ticket's size and its budgets, and the Commands rule: the common header
for most roles, its own lines for the commit brief. Each brief, a revision or a fix round
included, goes in one new Agent call with `run_in_background: false` that you wait for: never
in the background, never through SendMessage. The trivial path's briefs ("Implementer,
trivial", "Implementer, trivial commit", "Implementer, trivial restore") are in `trivial.md`
and start with the golden-rule block below.

## Golden-rule block (first in every brief, whatever the ticket names)

The text between `<<<` and `>>>` is `${CLAUDE_PLUGIN_ROOT}/skills/golden-rule/SKILL.md` exactly
as you read it at the start of this run, front matter included: never shortened, paraphrased
or translated. The rest of the block is fixed.

```
Golden rule. It binds you, every other agent of this workflow and the judge. The golden-rule
skill, verbatim:
<<<
{{golden-rule SKILL.md, verbatim}}
>>>
Claim form, how the rule is written in every document you write or review, and in your report:
- Observed: a factual statement about the system, its history, its causes, an environment,
  the tracker or another ticket carries [E<n>] before its period, and E<n> is a row of the
  document's "## Evidence" table: | ID | Kind | Source | Result |. Kind: file (Source
  path:line), cmd (the exact command), http (the URL), browser (URL, measured viewport,
  state) or tool (the tool call). Result: only the output lines that prove it, or the
  evidence/ file. A row is what you ran or read in this run, never what you remember.
- Inferred: it sits in the section "Inferred, not verified" and starts with "Inferred:",
  with the test that would prove it; "Not verified:" for a check that could not run, and why.
- Quoted: ticket, tracker or user text is a "> " quote or in double quotes, with its source.
  A factual claim the ticket makes ("known", "already", a cause, another ticket) is a claim
  to check and give a verdict, never a fact you repeat.
- A statement in none of these forms is not written. In a table, one reference covers its row.
  doc-check claims flags orphan references, rows without a source, and these phrases on a
  sentence with no reference outside the Inferred section, quotes and code: known, already,
  separate ticket, not caused by, unrelated, caused by, because, since version, pre-existing,
  as expected, should work, will be fixed, conhecido, já existe, outro ticket, não é
  causado, não relacionado, causado por, pré-existente.
```

## Common header (start of every brief)

```
{{golden-rule block}}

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
Budgets (small ticket; hard caps the judge measures with `doc-check folder`, a document over
its cap comes back to you; counted: the words of the body, without the front matter, the
judge's sections and the "## Evidence" table): {{01 under 300 words | 02 under 400 words,
exactly one option unless the ticket asks for alternatives | 04 under 500 words with the
verifier's report | 05 under 250 words}}; at most 5 files in evidence/ for the whole ticket
(now {{N}}); quote only the output lines that prove a claim. Standard ticket: "no word cap".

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
user, not as a new row. Trackers are read-only: never post, comment, transition or edit
anything in a tracker.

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
{{pasted skill text, when the ticket names pragmatic-mode or drupal-expert}}
```

## Analyst, step 1

```
{{common header}}

Task: write {{ticket folder}}/01-functional-analysis.md, functional only: what must
change and why, no implementation. Follow this outline and front matter exactly:
{{outline of 01 from documents.md; for a small ticket, its short form}}

Measure the current behaviour on {{environment}}: {{URLs, pages, widths, states to check}}.
Save raw output under {{ticket folder}}/evidence/. List every factual claim the ticket and its
User comments make in section 4, quoted, with a verdict and your evidence for it.
Evidence from the trivial attempt (a ticket escalated from trivial; otherwise "none"): {{the
escalation reason and the Evidence table of 01-change.md, verbatim}}. Re-run or re-read what
01 cites from it: a row of 01-change.md is not a row of 01.
Before you report, run `python3 {{doc-check path}} claims {{ticket folder}}/01-functional-analysis.md`
(the judge runs it after you either way) and fix every flag: a reference, an Evidence row, a
quote, or a move to "Inferred, not verified".
Leave the front matter at status: draft; the judge sets final after validating it.
```

## Analyst, steps 1 and 2 (small ticket)

One call for both documents when the ticket is small and `02` does not exist yet (`steps.md`,
step 1). The judge validates `01` first, then `02`, with the checklists of both steps.

```
{{common header}}

Task, in this order:
1. Write {{ticket folder}}/01-functional-analysis.md, functional only: what must change and
   why, no implementation, with this outline and front matter: {{outline of 01, short form}}
   Measure the current behaviour on {{environment}}: {{URLs, pages, widths, states to check}}.
   Save raw output under {{ticket folder}}/evidence/. List every factual claim the ticket and
   its User comments make in section 4, quoted, with a verdict and your evidence for it.
   Evidence from the trivial attempt: {{as in "Analyst, step 1", or none}}
2. Then write {{ticket folder}}/02-technical-plan.md from your 01: current implementation with
   file:line, feasibility verdict per requirement, exactly one option unless the ticket asks
   for alternatives, ordered plan, test plan, risks and rollback, with this outline and front
   matter (status: draft, approval: pending): {{outline of 02, short form}}
   Every plan step maps to an FR of 01 and names the files it changes. The test plan covers
   every AC with a check that would fail without the change, using the proven commands above.
   An evidence row of 01 is not a row of 02: re-run or re-read what 02 cites.
Before you report, run `python3 {{doc-check path}} claims` on both files (the judge runs it
after you either way) and fix every flag. Leave both at status: draft; the judge sets final
after validating each.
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
Small ticket: exactly one option, unless the ticket asks for alternatives. An evidence row
of 01 is not a row of 02: re-run or re-read what 02 cites. Before you report, run
`python3 {{doc-check path}} claims {{ticket folder}}/02-technical-plan.md` (the judge runs it
after you either way) and fix every flag.
```

## Analyst, revision

```
{{common header}}

Document to revise: {{path}} (or both 01 and 02, for claim audit findings)
Requests, verbatim ({{from the user | from the judge's disposition of 03-plan-review.md}}):
{{numbered list}}
Current size, from doc-check folder: {{its line for each document to revise}}

Task: change only what the requests cover, keep the outline and the budget, add a dated
entry to the document's change log section, and leave the front matter and the Approval
section as they are (the judge resets them after validating the revision). Run
`python3 {{doc-check path}} claims` on each document you changed and fix every flag.
```

## Verifier, plan review

```
{{common header}}

Under review: {{ticket folder}}/01-functional-analysis.md and
{{ticket folder}}/02-technical-plan.md, against the repository at {{short hash}}, every
section of both, the judge's Judge verification sections included.
doc-check claims output for both, verbatim: {{output}}

Task: attack the plan. Feasibility claims and their evidence; mapping from each ticket
line to FR to plan step; deploy, cache and cross-site effects; acceptance criteria a broken
implementation would still pass; test plan gaps; details from the ticket or design that
the plan drops; open questions the plan resolves without the user.
Claim audit, in the same report: {{claim audit task}}
Attack budget: {{small: at most 5 attack inputs and 2 mutants | standard: as the plan needs}};
the claim audit is part of this review, not a further round.
Return your report; the judge saves it as 03-plan-review.md.
```

## Verifier, claim audit

Used alone at step 2 when plan review is off (on 01 and 02, saved as `03-plan-review.md`) and
at step 7 (on 05 and 06, saved in `05`). Inside the plan review and the implementation review,
its task text is the `{{claim audit task}}` of those briefs.

```
{{common header}}

Under audit: {{absolute paths of the documents}}, every section, the judge's own sections
included (Approval, Judge verification, Judge disposition, Automated review).
doc-check claims output for them, verbatim: {{output}}

Task: claim audit, findings only. {{claim audit task}}
Budget: {{small: no further round; re-derive each cited row once, at most 8 commands re-run in
all, file reads not counted | standard: as the documents need}}.
Return only the "## Claim audit" section of your report, ending with the BLOCKING and Verdict
lines; the judge saves it verbatim.
```

The `{{claim audit task}}` text, pasted as is:

```
List every factual statement in the documents under audit (about the system, its history,
its causes, an environment, the tracker or another ticket), the judge's sections included, in
the "## Claim audit" table: one row per evidence row (E<n>, or J<n> unless it re-runs an E<n>
row, which it then shares), naming the statements that cite it, and one row per statement that
cites nothing. Status fields, change logs and quotes of the ticket are not statements about the
system. For each row, re-derive its evidence yourself in this run:
open the path:line, re-run the command (read-only, or in a copy outside the repository), fetch
the URL. Verdict SUPPORTED when what you re-derived shows the statement; MARKED when it is
correctly an "Inferred:" or "Not verified:" entry or a quote; UNSUPPORTED when it is presented
as fact with no evidence, or the evidence does not show it; MISMATCH when the evidence
contradicts it. UNSUPPORTED and MISMATCH are BLOCKING, with the required fix (add the evidence,
mark it inferred, or delete it). A doc-check claims flag that no "Flag answered" line answers
is BLOCKING too. A statement repeated from the ticket as fact ("known", "already", "separate
ticket", "not caused by") is UNSUPPORTED unless this run produced its evidence. You may run
python3 {{doc-check path}} with claims, folder or doc (read-only) to re-derive recorded flags
and budgets.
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
your commands created there. Write sections 1 to 8, 10 and 11 of
{{ticket folder}}/04-implementation-report.md with this outline and front matter
(status: draft, approval: pending, commit empty; the judge sets final after validating it):
{{outline of 04 from documents.md; for a small ticket, its short form}}
Before you report, run `python3 {{doc-check path}} claims` on that file (the judge runs it after
you either way) and fix every flag.

Regression checklist, answer every item with evidence or "not applicable" and why:
{{pasted "Before declaring a risky change done" list, plus the lessons that apply}}
```

## Verifier, implementation

```
{{common header}}

Approved plan: {{ticket folder}}/02-technical-plan.md
Implementation report: {{ticket folder}}/04-implementation-report.md, every section, the
judge's Judge verification included.
doc-check claims output for 04, verbatim: {{output}}
Diff to review: {{repository or worktree}}, `git diff {{base}}...{{branch}}` plus the
working tree.

Task: attack the implementation. Diff against the plan (missing steps, extra changes);
each AC with your own evidence; whether each new test fails without the change; the
regression checklist below; interactive states after markup changes; widths between the
breakpoints; the real trigger of any error path.
Claim audit of 04, in the same report: {{claim audit task}}
Attack budget: {{small: at most 5 attack inputs and 2 mutants | standard: as the diff needs}};
the claim audit is part of this review, not a further round.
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
commit. Leave `git status --porcelain` showing only the plan's files. Run
`python3 {{doc-check path}} claims` on 04 and fix every flag in the sections you wrote.
```

## Implementer, commit

```
{{golden-rule block}}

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
`git show --stat HEAD`, and anything a hook changed or rejected, as the commands printed it.
```

## Analyst, PR text

```
{{common header}}

Implementation report (approved): {{ticket folder}}/04-implementation-report.md
Commit: {{hash}} on {{branch}}, base {{base branch}}. PR target and tool: {{adapter}}.

Task: write {{ticket folder}}/05-pr.md in English with this outline (small ticket: under
250 words):
{{outline of 05 from documents.md; for a small ticket, its short form}}
Every statement must map to evidence in 04 or to the diff, in the claim form, with its own
"## Evidence" rows (re-read or re-run what you cite). Items recorded as open stay open under
"For QA". Before you report, run `python3 {{doc-check path}} claims` on 05 (the judge runs it
after you either way) and fix every flag.
```

## Analyst, tracker comment

```
{{common header}}

Sources: {{ticket folder}}/04-implementation-report.md and 05-pr.md.

Task: write {{ticket folder}}/06-tracker-comment.md, a draft the developer pastes into the
tracker, in English, with this outline:
{{outline of 06 from documents.md}}
It answers what the tracker issue asked, with the measured result and the PR link if it
exists, in the claim form. No claim beyond what 04 and 05 prove. Do not post it: never post,
comment, transition or edit anything in a tracker. Before you report, run
`python3 {{doc-check path}} claims` on 06 (the judge runs it after you either way) and fix
every flag.
```
