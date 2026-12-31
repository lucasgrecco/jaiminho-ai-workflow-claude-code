---
ticket: <KEY>
title: <short title>
tracker_url: <URL or none>
site: <site from the adapter, or n/a>
created: <YYYY-MM-DD>
status: todo
round: 1
size:
size_reason:
size_set_by:
---

# <KEY>: <title>

<!--
Created by /jaiminho:ticket. Run with: /jaiminho:workflow <KEY>
The workflow steps and rules live in the jaiminho:workflow skill, not in this file.
Project facts (URLs, commands, access) live in the adapter: PROJECT.md at the top of the plans directory,
which is in the main checkout and serves every worktree.
status: todo | analysis | plan-approval | implementation | implementation-approval | commit | pr | done | rejected
(the workflow sets it; the documents in this folder win when they disagree).
round: set by the workflow. A ticket that came back runs again, as the next round, with
/jaiminho:workflow <KEY> reopened: <what came back>
size: trivial | small | standard, size_reason and size_set_by (judge | user): set by the workflow before the
first step. Overrides "Size: <class>", or one word in the chat, sets it for this ticket.
The workflow needs requirement text: tracker text, User comments, or a source of truth that states it.
-->

## Source of truth

- Tracker: <tracker URL or none>
- <design URL, site directory, files the user pointed at>

## Tools for this ticket

<!-- Only what differs from the adapter defaults, e.g. "Design source required", "No browser needed", "Skill: pragmatic-mode". -->

## Overrides

<!-- Optional. Workflow options that differ from the adapter for this ticket only, one per line as
     "<option>: <value>", e.g. "Max wait for automated PR review: 60" (minutes),
     "Push and open the PR: yes", or
     "Size: trivial | small | standard" (wins over the workflow's own classification). -->

## User comments

<!-- Free text from the user, any language. -->

## Pending questions

<!-- Questions nobody answered when this file was written, and the default in use until they are. -->

| Question | Default in use | Asked on |
|---|---|---|
