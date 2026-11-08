---
name: doctor
description: Preflight check for the jaiminho workflow in the current project and profile. Runs the doctor script and explains each failure and its fix. Use when the user runs /jaiminho:doctor or asks why the jaiminho workflow, an MCP server, the adapter or the secrets file is not working.
argument-hint: "[project dir] [--profile work|personal|both] [--json]"
# The leading "/" makes the Read rule absolute ("//<plugin root>/**"); without it, reads of
# bundled files are denied in the default permission mode.
allowed-tools:
  - Bash(bash ${CLAUDE_PLUGIN_ROOT}/bin/doctor.sh:*)
  - Read(/${CLAUDE_PLUGIN_ROOT}/**)
---

# jaiminho doctor

Run this command with the Bash tool, exactly as written (no quotes around the path, no `cd`):

```
bash ${CLAUDE_PLUGIN_ROOT}/bin/doctor.sh --in-session $ARGUMENTS
```

The script is read-only. It prints one line per check: `LEVEL id: [profile] message -- fix: ...`.
Exit code 0 means nothing blocks the workflow; 1 means at least one FAIL.

Then answer the user:

1. First line: the verdict (`ready` when the exit code is 0, otherwise `blocked by N failure(s)`).
2. One short bullet per FAIL, then per WARN: what it means and the fix, taken from the line itself
   and the table below. Skip OK lines. Mention INFO lines in one bullet at the end.
3. Do not run any fix yourself. The user decides. Never print, read or ask for a secret value.

| Check id | Meaning | Fix |
|---|---|---|
| `plugin.marketplace` | The profile does not know this marketplace, or the repository it was added from is gone. Sessions read the plugin live from that path. | Move the repository back, or `claude plugin marketplace remove jaiminho-ai-workflow` then `bin/install.sh` from the new location. |
| `plugin.jaiminho`, `plugin.jaiminho-jira` | Plugin not installed or enabled in this profile, or recorded version behind the repository. | `bin/install.sh --profile <profile>`. A version difference is bookkeeping only: `claude plugin update <id>`. |
| `capability.browser`, `.design`, `.tracker` | No working MCP server provides the capability, from any scope (plugin, project `.mcp.json` of the checkout or of any parent directory, local scope of the main checkout, user, account connector), resolved the way Claude Code loads them. Tracker and design follow the adapter: `none` in its Tracker or Design source row means no check, and a provider its Tools row names for the profile (GitHub Issues through `gh`, Linear, a connector) counts as working. | The fix on the line. Tracker: the work profile uses the claude.ai Atlassian connector; personal uses the `jaiminho-jira` plugin. |
| `capability.*.duplicate` | Two servers for the same capability start, so tools appear twice and the session pays for both. `/jaiminho:onboard` records it under Known gaps. | The exact fix is on the line: make the project server use the plugin's exact command (it then replaces the plugin copy), or disable one of the two. The user applies it; neither the doctor nor onboarding edits project settings. |
| `secrets.file`, `secrets.vars`, `secrets.mode` | `~/.config/jaiminho/secrets.env` is missing, lacks a variable an enabled server needs, or is readable by others. The server then starts as the `setup_required` stub, which names the variable. | Create it from `secrets.env.example`, fill the named variables, `chmod 600`, start a new session. |
| `mcp.failure-cache` | A jaiminho server failed to start less than 15 minutes ago; Claude Code skips it until the entry expires or is deleted. | Fix the cause, then delete the named entry from `mcp-needs-auth-cache.json`, or wait the minutes shown. |
| `mcp.plaintext-credential` | The project `.mcp.json` holds a credential in plain text (argument, env value, header or URL). Arguments are also visible in the process list. | Move the value to the secrets file and use the plugin server, or reference `${VAR}`. Rotate it if the file was ever shared or committed. |
| `mcp.log-credential`, `mcp.server-log-credential` | A log file holds a credential that a server printed from its launch arguments: a project server writing its own debug log (`LOG_FILE_PATH`), or Claude Code MCP logs in `~/.cache/claude-cli-nodejs/.../mcp-logs-<server>/` (2.1.319 redacts these). | Delete the file named on the line, remove `LOG_FILE_PATH` and `DEBUG` from that server, rotate the credential if the file was shared. |
| `plans.dir`, `plans.legacy` | No plans dir (not onboarded), or the legacy `.ai_plan/` is in use. One plans dir serves the whole repository: it is in the main checkout, also when the session runs in a linked worktree (rule in `bin/plans-dir.sh`). Legacy is fine: it is never renamed. | `/jaiminho:onboard`. |
| `plans.shadowed` | A linked worktree of the repository (any of them, from `git worktree list`) has its own plans dir, but the main checkout has one too, so the worktree's copy is not used. | The `mv` commands on the line, run by hand; folders that exist in both need a manual merge. |
| `profile.not-used` (INFO) | The adapter's Tools rows say `not used` for this profile, so the doctor skips all its checks. | None, unless you use that profile in the project: run `/jaiminho:onboard` in a session of it and answer the profile question. |
| `plans.ignored` | The plans dir is not ignored by git, or the team repository tracks it (the same `TRACKED` text that onboarding and the ticket skill stop with). Plans are local to the developer. | Not ignored: the `exclude-plans-dir.sh` command on the line. Tracked: the team decides; the fix on the line. |
| `adapter.present`, `adapter.lint`, `adapter.age`, `adapter.plans_dir` | The adapter (`<plans dir>/PROJECT.md`) is missing, fails the lint, is older than 30 days, or disagrees with the plans dir on disk. | `/jaiminho:onboard` (refreshes `proven` rows, keeps `user` rows). |
| `repo.wrapper-copies` | The two copies of `bin/with-secrets` or of `bin/setup-stub.cjs` (one per plugin) differ. | Copy the intended version over the other. |

If the user asks for both profiles, run it with `--profile both`. For machine-readable output, `--json`.
