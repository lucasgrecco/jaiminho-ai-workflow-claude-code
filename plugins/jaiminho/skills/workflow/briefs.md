# Brief templates

Fill every `{{...}}` field. A field with nothing to put in it says `none`, never blank.
`{{doc-check path}}` is the absolute path of `${CLAUDE_PLUGIN_ROOT}/bin/doc-check.py`. Paste
content, not paths to plugin files: subagents cannot read files shipped in the plugin. Paths
inside the project are fine. Every brief starts with the common header, which carries the
golden-rule block, the size with its caps, and the Commands rule. Each brief, a revision or a fix
round included, goes in one new Agent call with `run_in_background: false` that you wait for: never
in the background, never through SendMessage. The commit and the PR text have no brief (`steps.md`,
steps 6 and 7). The trivial path's briefs are in `trivial.md` and start with the golden-rule block.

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

## Round block (from round 2 on, in every brief)

In round 1 its field is left out.

```
Round {{n}} of this ticket. The user reopened it.
- The requirement is the section "## Round {{n}}" of the ticket file, alone. The tracker description and
  the earlier sections are context: they belong to the earlier rounds.
- Earlier rounds are in {{ticket folder}}/round-<m>/. Read them to understand; they are never evidence
  rows and never changed.
- 01, or the check on the trivial path, names what must keep passing next to the change, and every
  earlier FR, decision or test that this round reverses.
- What already ran in an environment (a migration, an update or deploy hook, an import) gets a new one,
  never an edit of the old one.
```

## Common header (start of every brief)

```
{{golden-rule block}}
{{round block, from round 2 on}}

Ticket: {{KEY}}, {{title}}
Ticket folder: {{absolute path}}
Repository: {{ROOT; from round 2 on, the round's work directory}} on branch {{branch}} at {{short hash}}
Date: {{YYYY-MM-DD}}
Language of the documents: {{adapter option}}
Environment in scope: {{the environment the user named, or "local"}}

Ticket size: {{small | standard}} ({{size_reason}}).
Proportion (rule 11): no step or check is skipped for speed, and nothing is padded.
Caps, in words, measured with `doc-check folder`: {{the cap of each document this brief writes or
adds to, from documents.md Size}}. A cap counts everything below the front matter: tables, evidence
rows, the judge's and the verifier's sections. Leave a third of it for those sections (half, in 04). A
document over its cap comes back to you once.
Outline: a section that does not apply is left out, heading included; Approval and Evidence
always stay. Every claim keeps its evidence: one row each, only the output lines that prove it. Raw
output goes to evidence/ {{small ticket: at most 5 files, now N}}.
When you write or change a document, run `python3 {{doc-check path}} claims <document>` before you
report and fix every flag in the sections you wrote; the judge runs it after you. Leave the front
matter at status: draft and approval: pending: the judge sets both.

Commands: run only the Run and verify commands below, the commands the approved plan names, and
read-only inspection that executes no project code; any probe that executes project code runs in
a copy outside the repository (mktemp -d). `git status --porcelain` ends showing nothing you
created, except the files the approved plan names when you are the implementer. Untracked, the
user's, not to be touched (from step 4): {{the list, or none}}. Trackers are
read-only: never post, comment, transition or edit anything in one.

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

Task: write {{ticket folder}}/01-functional-analysis.md, functional only: what must change and
why, no implementation. Follow this outline and front matter exactly:
{{outline of 01 from documents.md}}

Measure the current behaviour on {{environment}}: {{URLs, pages, widths, states to check}}. List
every factual claim the ticket and its User comments make in "Claims in the ticket", quoted, with a
verdict and your evidence for it. A long requirement goes whole to evidence/; quote the lines the
FRs rest on.
Evidence from the trivial attempt (a ticket escalated from trivial; otherwise "none"): {{the
escalation reason and the Evidence table of 01-change.md, verbatim}}. Re-run or re-read what 01
cites from it: a row of 01-change.md is not a row of 01.
```

## Analyst, step 2

```
{{common header}}

Functional analysis (final): {{ticket folder}}/01-functional-analysis.md

Task: write {{ticket folder}}/02-technical-plan.md: current implementation with file:line,
feasibility verdict per requirement, options, chosen design, ordered plan, test plan, risks and
rollback. Follow this outline and front matter exactly:
{{outline of 02 from documents.md}}

Every plan step maps to an FR of 01 and names the files it changes. The test plan covers every AC
with a check that would fail without the change, using the proven commands above. Small ticket:
exactly one option, unless the ticket asks for alternatives. An evidence row of 01 is not a row of
02: re-run or re-read what 02 cites.
```

## Analyst, steps 1 and 2 (small ticket)

One call for both documents (`steps.md`, step 1): the common header once, then the text of "Analyst,
step 1" as task 1, then, introduced by "Then, from your 01:", the text of "Analyst, step 2" from its
Task on as task 2.

## Analyst, revision

```
{{common header}}

Document to revise: {{path}} (or both 01 and 02, for claim audit findings)
Requests, verbatim ({{from the user | from the judge's disposition of 03-plan-review.md}}):
{{numbered list}}
Current size, from doc-check folder: {{its line for each document to revise}}

Task: change only what the requests cover, keep the outline and the cap, add a dated entry to the
Change log of 02 when the plan changes, and leave the front matter and the Approval section as
they are (the judge resets them after validating the revision).
```

## Verifier, plan review

```
{{common header}}

Under review: {{ticket folder}}/01-functional-analysis.md and
{{ticket folder}}/02-technical-plan.md, against the repository at {{short hash}}, every section of
both, the judge's included.
doc-check claims output for both, verbatim: {{output}}

Task: attack the plan as your definition says, and audit the claims of both documents in the same
report. Look also for details of the ticket or design that the plan drops, and open questions it
resolves without the user.
Attack budget: {{small: at most 5 attack inputs and 2 mutants | standard: as the plan needs}}.
Report cap: {{small: 200 words | standard: 450}}. The judge saves it as 03-plan-review.md.
```

## Verifier, claim audit

Alone at step 2 when plan review is off (on 01 and 02, saved as `03-plan-review.md`) and at step 7
with the tracker comment draft option on (on 06, saved in `06`).

```
{{common header}}

Under audit: {{absolute paths of the documents}}, every section, the judge's included.
doc-check claims output for them, verbatim: {{output}}

Task: the claim audit of your definition, alone.
Budget: {{small: re-derive each cited row once, at most 8 commands re-run in all, file reads not
counted | standard: as the documents need}}.
Return only the "## Claim audit" section; the judge saves it verbatim.
```

## Implementer, step 4

```
{{common header}}

Approved plan: {{ticket folder}}/02-technical-plan.md (approved {{date}}).
User decisions, verbatim: {{D-1 ...}}
Work in: {{repository or worktree path}}, branch {{branch}}, base {{base hash}}.

Task: implement the plan's steps in order, with tests, touching only the files the plan names. Run
the proven checks that cover the touched files. Do not commit. If the plan is wrong or incomplete,
stop at that point and report what it needs; do not work around it.
Write {{ticket folder}}/04-implementation-report.md with this outline and front matter (commit
empty), except Approval, Commit, Independent verification and Judge verification:
{{outline of 04 from documents.md}}

Regression checklist, answer every item, with evidence for those that apply; the others share one
row, "Does not apply":
{{pasted "Before declaring a risky change done" list, plus the lessons that apply}}
```

## Verifier, implementation

```
{{common header}}

Approved plan: {{ticket folder}}/02-technical-plan.md
Implementation report: {{ticket folder}}/04-implementation-report.md, every section, the judge's
included.
doc-check claims output for 04, verbatim: {{output}}
Diff to review: {{repository or worktree}}, `git diff {{base}}...{{branch}}` plus the working tree.
{{a second round only: the accepted BLOCKING findings and the parts that changed; review only those}}

Task: attack the implementation as your definition says, and audit the claims of 04 in the same
report.
Attack budget: {{small: at most 5 attack inputs and 2 mutants | standard: as the diff needs}}.
Report cap: {{small: 200 words | standard: 250}}. The judge appends it to 04.
Regression checklist:
{{pasted list}}
```

## Implementer, fix round

```
{{common header}}

Findings to fix, verbatim, with the judge's disposition:
{{ID | finding | required fix}}
User requests, verbatim, if any: {{list or none}}

Task: fix exactly these, add or adjust tests, re-run the checks, and update the affected sections of
04-implementation-report.md, one dated note per fix, within the cap. Do not commit.
```

## Analyst, tracker comment

```
{{common header}}

Source: {{ticket folder}}/04-implementation-report.md.

Task: write {{ticket folder}}/06-tracker-comment.md, a draft the developer pastes into the
tracker, in English, with this outline:
{{outline of 06 from documents.md}}
It answers what the tracker issue asked, with the measured result and the PR link if it exists, in
the claim form. No claim beyond what 04 proves. Do not post it.
```
