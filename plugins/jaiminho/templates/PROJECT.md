---
schema: 1
project: <repo directory name>
stack: <stack pack id: drupal-docksal | generic>
plans_dir: .ai_plans
layout: flat
onboarded: <YYYY-MM-DD>
last_checked: <YYYY-MM-DD>
---

# Project adapter: <project>

<!--
Written by /jaiminho:onboard, read by /jaiminho:workflow and /jaiminho:ticket, checked by the plugin's
bin/adapter-lint.py and by /jaiminho:doctor. One adapter per repository: the plans dir is in the main checkout
and serves every worktree; Repository root is the main checkout.
Local to the developer: ignored through .git/info/exclude unless the project already ignores the plans dir.
It never holds a secret. "How to get in" names where a credential lives, never its value.

Front matter: flat "key: value" lines only. plans_dir: .ai_plans | .ai_plan. layout: flat | board.

Source (every table):
  detected  read from files or seen in the session, not executed
  proven    executed or fetched on the date in Checked, with the expected result
  user      stated by the user; onboarding never changes the row
  assumed   a default nobody confirmed yet; the question is under Pending questions
  unknown   could not be determined
Status (Run and verify):
  proven    ran on the date in Checked and did its job (the tests ran, the lint reported); Source is proven
  failing   ran on the date in Checked and could not do its job; Notes say what happened
  not-run   not executed; Notes say why
Only rows with Status proven may be cited as verification.
Checked: YYYY-MM-DD, or - when never checked. Commands may use <site> for a site of Sites and URLs.
A "|" inside a cell is written "\|".
-->

## Project

| Field | Value | Source |
|---|---|---|
| Repository root | | detected |
| Default branch | | |
| Branch naming | | |
| PR target and tool | | |
| Commit message convention | | |
| Hosting | | |
| Local environment | | |
| AI configuration | | |

## Sites and URLs

| Site | Environment | URL | In scope | Source | Checked | Notes |
|---|---|---|---|---|---|---|

<!-- One row per site and environment. Environment: local | dev | stage | prod | another lowercase name.
     URL: the base URL, or unknown, or none. In scope: yes | no. -->

## Run and verify

| Purpose | Command | Expected result | Status | Checked | Source | Notes |
|---|---|---|---|---|---|---|

<!-- Purpose examples: environment status, start environment, build theme, clear cache, unit tests, lint,
     visual diff, log in as admin, open a page in a browser. Command: the exact command, or unknown. -->

## Access

| What | How to get in (never the secret itself) | Source |
|---|---|---|

## Tracker

| Field | Value | Source |
|---|---|---|
| Tracker | | |
| Base URL | | |
| Project keys | | |
| Read through (work profile) | | |
| Read through (personal profile) | | |
| Can post comments | | |

<!-- Can post comments: whether a comment tool is visible, recorded as a fact about the tracker. The workflow
     reads from trackers only: it never posts, comments, transitions or edits anything, whatever this row says. -->

## Design

| Field | Value | Source |
|---|---|---|
| Design source | | |
| Asset directory | | |
| Widths to measure | | |

## Workflow options

| Option | Value | Source |
|---|---|---|
| Language of the plan documents | English | assumed |
| Worktree per ticket | no | assumed |
| Plan review by an independent agent (step 2) | yes | assumed |
| Tracker comment draft (after step 7) | no | assumed |
| Push and open the PR | yes | assumed |
| Wait for automated PR review | no | assumed |
| Max wait for automated PR review | 10 | assumed |
| Validate on dev after deploy | yes | assumed |

<!-- Tracker comment draft (after step 7): yes writes <ticket folder>/06-tracker-comment.md, a draft for you to
     paste into the tracker. The workflow never posts it and never writes to the tracker.
     Two optional rows bound the size the workflow sets for a ticket; absent, they mean the default:
       Trivial path: yes | no (default yes). no: the workflow never takes the trivial path on its own.
       Largest size without asking: trivial | small | standard (default trivial). The lightest class the
         workflow may set without a ticket Override: small means trivial only through "Size: trivial" in
         the ticket's Overrides; standard means every ticket is standard unless its Overrides say otherwise.
     Max wait for automated PR review: whole minutes the workflow waits, polling, for the automated reviewer
     once the PR is open (1 to 1440). Without this row the budget is 10. A ticket's Overrides may say
     "Max wait for automated PR review: <minutes>".
     Push and open the PR: yes | no (absent: yes). yes: after you approve the implementation the workflow
       pushes the ticket branch and opens the PR. no: the push and the PR are yours; the workflow stops with
       the PR text ready and goes on once your PR exists.
     Validate on dev after deploy: yes | no (absent: yes). yes: after you merge the PR and dev is deployed,
       the workflow checks the change on the dev row of Sites and URLs, and closes the ticket only then.
     The workflow never merges a PR and never deploys. -->

## Tools

| Capability | Profile | Provider | Source | Checked |
|---|---|---|---|---|
| Browser automation | work | | | |
| Browser automation | personal | | | |
| Tracker | work | | | |
| Tracker | personal | | | |
| Design | work | | | |
| Design | personal | | | |

<!-- Provider: the MCP server and tool prefix seen in a session of that profile, none when a session of that
     profile saw no such tool, unknown when no session of that profile has checked, not used (Source user, on
     every row of the profile) when the user does not use that profile in this project; the doctor then skips
     it. detected: every provider seen, separated by ";". proven: exactly one provider (one MCP server prefix
     or one CLI), the one whose call answered on the Checked date, recorded in the Changelog.
     Profile: work = ~/.claude, personal = ~/.claude_personal. -->

## Known gaps

<!-- One bullet each, newest first: "- YYYY-MM-DD: what does not work or does not exist, and its source".
     Documented-but-missing commands, missing tools, anything the workflow must not rely on. -->

## Pending questions

| Question | Default in use | Asked on |
|---|---|---|

## Changelog

<!-- One bullet per change, newest first: "- YYYY-MM-DD: what changed and its source". -->
