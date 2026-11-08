# Plugin mechanics: verified facts

Phase 1 feasibility spike, Claude Code 2.1.319, Linux, 2026-11-06.
Every fact below was observed with the command shown. Facts marked
**not tested** are explicitly out of the evidence.

## Layout under test

```
.claude-plugin/marketplace.json        marketplace "jaiminho-ai-workflow"
plugins/jaiminho/                      plugin "jaiminho" 0.0.1
  .claude-plugin/plugin.json
  skills/doctor/SKILL.md               skill jaiminho:doctor (stub)
  hooks/hooks.json                     SessionStart -> hooks/session-start.sh
  hooks/session-start.sh
  .mcp.json                            servers "playwright" and "probe"
  probe/probe-mcp.mjs                  throwaway stdio MCP server (no deps, no secret)
  stacks/probe.md, templates/probe.md  bundled files
plugins/jaiminho-jira/                 plugin "jaiminho-jira" 0.0.1
  .mcp.json                            server "jira-probe" (stub for the real Jira server)
  probe/probe-mcp.mjs
```

Probe switches, unset in normal use:

- `JAIMINHO_HOOK_LOG=<file>`: the hook appends one line per run, including `CLAUDE_PLUGIN_ROOT`.
- `JAIMINHO_HOOK_MODE=json|plain|fail|fail2`: hook output form and exit code.
- `JAIMINHO_PROBE_LOG=<file>`: the probe MCP server appends the argv and env it received.
- `JAIMINHO_PROBE_VAR`: the variable that `plugins/jaiminho/.mcp.json` expands.

## How to run the evidence commands

Profiles: WORK = `CLAUDE_CONFIG_DIR` unset (config `~/.claude`, `~/.claude.json`).
PERSONAL = `CLAUDE_CONFIG_DIR=~/.claude_personal`.
A shell started from a Claude Code session inherits session variables. Strip them:

```bash
STRIP="-u CLAUDECODE -u CLAUDE_CODE_SESSION_ID -u CLAUDE_CODE_CHILD_SESSION -u CLAUDE_CODE_MESSAGING_SOCKET \
 -u CLAUDE_CODE_MESSAGING_TOKEN -u CLAUDE_JOB_DIR -u CLAUDE_CODE_AGENT -u CLAUDE_PID -u CLAUDE_EFFORT \
 -u CLAUDE_CODE_MAX_OUTPUT_TOKENS -u CLAUDE_CODE_SESSION_ATTENDED -u CLAUDE_CODE_ENTRYPOINT \
 -u CLAUDE_CODE_EXECPATH -u CLAUDE_CODE_HOST_SHORT_TEMP_DIRS"
work()     { env $STRIP -u CLAUDE_CONFIG_DIR claude "$@"; }
personal() { env $STRIP CLAUDE_CONFIG_DIR=~/.claude_personal claude "$@"; }
```

Probe session (run with cwd in a scratch git repo):

```bash
PROBE=(-p "reply with OK" --model haiku --output-format stream-json --verbose --include-hook-events --no-session-persistence)
personal "${PROBE[@]}" > out.jsonl
jq -c 'select(.type=="system" and .subtype=="init") | {plugins, skills, mcp: [.mcp_servers[]|"\(.name):\(.status)"]}' out.jsonl
```

What reached the model is checked in the session transcript, which needs
persistence (drop `--no-session-persistence`). The transcript is
`<config dir>/projects/<sanitized cwd>/<session_id>.jsonl`. Its `api-request-blob`
entries hold the request sent to the API, and its `attachment` entries hold hook results.

## 1. Install

Verdict: works in both profiles. The work profile's org policy does not block a
local-directory marketplace.

```bash
work     plugin marketplace add <repo>
work     plugin install jaiminho@jaiminho-ai-workflow --scope user
personal plugin marketplace add <repo>
personal plugin install jaiminho@jaiminho-ai-workflow --scope user
personal plugin install jaiminho-jira@jaiminho-ai-workflow --scope user   # personal only, see 7
```

Output: `✔ Successfully added marketplace: jaiminho-ai-workflow (declared in user settings)`,
then `✔ Successfully installed plugin: jaiminho@jaiminho-ai-workflow (scope: user)`.

Files written. Before/after snapshots used `find <config dir> -type f` (size, mtime) and per-key hashes of the JSON files:

| Command | File | Change |
|---|---|---|
| `marketplace add` | `<cfg>/settings.json` | adds `extraKnownMarketplaces["jaiminho-ai-workflow"] = {source: {source: "directory", path: <repo>}}`. No other key changes |
| `marketplace add` | `<cfg>/plugins/known_marketplaces.json` | adds the entry with `installLocation: <repo>` and `lastUpdated` |
| `install` | `<cfg>/settings.json` | adds `enabledPlugins["jaiminho@jaiminho-ai-workflow"] = true` |
| `install` | `<cfg>/plugins/installed_plugins.json` | adds `{scope: user, installPath: <cfg>/plugins/cache/jaiminho-ai-workflow/jaiminho/0.0.1, version: 0.0.1}`. In personal the file did not exist and was created |
| `install` | `<cfg>/plugins/cache/jaiminho-ai-workflow/jaiminho/0.0.1/` | a full copy of the plugin folder (8 files) |
| first session | `<cfg>/plugins/data/jaiminho-jaiminho-ai-workflow/` | empty directory created by Claude Code (`CLAUDE_PLUGIN_DATA`) |
| `marketplace update` | `<cfg>/plugins/known_marketplaces.json` | `lastUpdated` only |

`<cfg>` is `~/.claude` (work) or `~/.claude_personal` (personal).
In the work profile, every `claude` CLI call, including a no-op `claude plugin list`,
also rewrites `policy-limits.json.signature.json`, `policy-limits.json.stamp.json` and
`remote-settings.json.signature.json`. That is the org policy refresh, not plugin state.

Uninstall was run in a throwaway config dir (`CLAUDE_CONFIG_DIR=<scratch>/cfg-v`), not in
the real profiles:

```bash
claude plugin uninstall jaiminho@jaiminho-ai-workflow     # also jaiminho-jira@... in personal
claude plugin marketplace remove jaiminho-ai-workflow
```

Observed: `uninstall` sets `enabledPlugins` to `{}`, removes the `installed_plugins.json`
entry and deletes `plugins/data/<id>/`. It also writes `.orphaned_at` into the cache
version directory but does not delete it. `marketplace remove` sets
`extraKnownMarketplaces` to `{}` and removes the `known_marketplaces.json` entry.
What is left behind: the empty `{}` keys in `settings.json`, the `installed_plugins.json`
file, and `plugins/cache/jaiminho-ai-workflow/`. Per the docs, the cache is swept 14 days
later, and only while at least one install remains. For an exact cleanup, delete
`<cfg>/plugins/cache/jaiminho-ai-workflow/` by hand.

## 2. Loading in a project

Verdict: works in both profiles, from a scratch git repo that was never trusted.

`personal plugin list --json` and `work plugin list --json`, jaiminho entry:
`"installPath": ".../plugins/cache/jaiminho-ai-workflow/jaiminho/0.0.1", "readFromFolder": "<repo>/plugins/jaiminho", "folderVersion": "0.0.1", "enabled": true`.

`plugin details jaiminho@jaiminho-ai-workflow` (both profiles): `Skills (1) doctor`,
`Hooks (1) SessionStart`, `MCP servers (2) playwright, probe`, `Always-on: ~69 tok`.

The init event of the probe session, identical in shape for both profiles:

```
plugins: {"name":"jaiminho","path":"<repo>/plugins/jaiminho","source":"jaiminho@jaiminho-ai-workflow","version":"0.0.1"}
skills / slash_commands: "jaiminho:doctor"
mcp_servers: "plugin:jaiminho:playwright:connected", "plugin:jaiminho:probe:connected"
tools: mcp__plugin_jaiminho_playwright__browser_click, ... (26 jaiminho tools)
```

`claude mcp list` lists `plugin:jaiminho:playwright: npx @playwright/mcp@latest --headless --isolated - ✔ Connected`
and `plugin:jaiminho:probe: node <repo>/plugins/jaiminho/probe/probe-mcp.mjs ... - ✔ Connected`.
`claude mcp get plugin:jaiminho:probe` prints `Command: stdio` and redacts every env value.

## 3. SessionStart hook

Verdict: fires in `-p` runs in both profiles and in an interactive TTY session (work
profile). Only exit code 0 puts output in context.

Evidence, `-p`. The hook log line shows the source folder as root:
`JAIMINHO_SESSION_MARKER v0.0.1 source=startup mode=json root=<repo>/plugins/jaiminho`.
The stream event is `{"subtype":"hook_response","hook_event":"SessionStart","exit_code":0,"outcome":"success","stdout":"{\"hookSpecificOutput\":...}"}`.

How output reaches context. Each run was a persisted `-p` session with
`JAIMINHO_HOOK_MODE` set. The text was found in the transcript's `api-request-blob`:

| Mode | Hook result | Text sent to the model |
|---|---|---|
| `json` (`hookSpecificOutput.additionalContext`), exit 0 | attachment `hook_additional_context` | system text `SessionStart hook additional context: JAIMINHO_SESSION_MARKER ...` |
| `plain` stdout, exit 0 | attachment `hook_success` | system text `SessionStart:startup hook success: JAIMINHO_SESSION_MARKER ...` |
| stdout + stderr, exit 1 | `hook_non_blocking_error`, stderr `Failed with non-blocking status code: ...` | nothing; the model answered `NONE` |
| stderr, exit 2 | `hook_non_blocking_error`, stderr names the plugin: `This hook comes from the jaiminho@jaiminho-ai-workflow plugin.` | nothing; the session continued (`result.subtype: success`) |

A failing SessionStart hook never aborts the session. Its stdout is dropped on any
non-zero exit.

Interactive. The session was driven through a pseudo-terminal (`python3 pty`, scratch
`drive.py`), work profile, in a new folder. The workspace trust dialog came first, with
`No, exit` as the default. For 12 s on the dialog, the hook log stayed empty. The hook
ran at 17:41:13, the second the trust option was confirmed. That session's transcript
(`~/.claude/projects/...repo2/2b083197-....jsonl`) contains `hook_additional_context`
with the marker, and its `api-request-blob` contains
`SessionStart hook additional context: JAIMINHO_SESSION_MARKER v0.0.1 ...`.
Accepting the dialog wrote `projects["<scratch>/repo2"].hasTrustDialogAccepted = true`
to `~/.claude.json`.

The personal profile was not tested interactively. Its `.claude.json` has
`hasCompletedOnboarding: false`, so an interactive start shows the first-run theme
picker. The hook did not run during that screen, and the session was aborted so that
onboarding state would not be written.

## 4. MCP env expansion

Verdict: an unset `${VAR}` is passed through as the literal text and the server still
starts. `${VAR:-default}` works, but an empty value counts as set. Settings `env` blocks
feed expansion and override the shell.

Evidence: `JAIMINHO_PROBE_LOG=<file> [JAIMINHO_PROBE_VAR=...] personal "${PROBE[@]}"`,
then read `<file>`. The config is `args: ["--plain=${JAIMINHO_PROBE_VAR}", "--with-default=${JAIMINHO_PROBE_VAR:-probe-default}"]`,
`env: {JAIMINHO_PROBE_ENV: "${JAIMINHO_PROBE_VAR}"}`.

| Where the value was defined | argv received | env `JAIMINHO_PROBE_ENV` | status |
|---|---|---|---|
| unset (both profiles) | `--plain=${JAIMINHO_PROBE_VAR}`, `--with-default=probe-default` | `${JAIMINHO_PROBE_VAR}` | connected |
| shell `JAIMINHO_PROBE_VAR=from-shell` (both profiles) | `--plain=from-shell`, `--with-default=from-shell` | `from-shell` | connected |
| shell `JAIMINHO_PROBE_VAR=` (empty) | `--plain=`, `--with-default=` | empty | connected |
| `--settings '{"env":{"JAIMINHO_PROBE_VAR":"from-settings-flag"}}'` | `from-settings-flag` | `from-settings-flag` | connected |
| project `.claude/settings.local.json` `env` | `from-project-settings-local` | same | connected |
| project `settings.local.json` `env` and shell `from-shell` | `from-project-settings-local` (settings wins) | same | connected |

- The server process inherits the full environment of the Claude Code process,
  including variables from settings `env`. The probe read `JAIMINHO_PROBE_LOG` and
  `JAIMINHO_PROBE_VAR` directly. It also receives `CLAUDE_PLUGIN_ROOT`, which pointed
  at the source folder.
- `claude mcp list` with the variable unset printed the literal
  (`--plain=${JAIMINHO_PROBE_VAR}`) and `✔ Connected`. It printed **no** missing-variable
  warning, although the docs describe one.
- An unset variable does not skip a server. Gating a server on a variable only works
  if the server itself exits when the value is missing.
- User-level `settings.json` `env` was **not tested** (the profiles were not edited).
  Project-local and flag scopes behave as above.

## 5. Update loop

Verdict: install copies the plugin into the cache, but sessions read the live repo
folder. An edit takes effect at the next session start, or at `/reload-plugins`, with no
command and no version bump.

Evidence:

- The init `plugins[].path`, the hook's `CLAUDE_PLUGIN_ROOT` and the MCP server's
  `CLAUDE_PLUGIN_ROOT` all point at `<repo>/plugins/jaiminho`, never at the cache.
- `SKILL.md` was edited in the repo (adding `Skill revision: 2`) and no CLI command was
  run. `diff -q` showed that the repo and cache copies differ. The next
  `personal -p "/jaiminho:doctor"` and `work -p ...` transcripts contain
  `Skill revision: 2` and `Base directory for this skill: <repo>/plugins/jaiminho/skills/doctor`.
- A new skill directory (`skills/probe-new/`) and a new `.mcp.json` server (`probe2`)
  were added after install. The next init in both profiles listed
  `jaiminho:probe-new` and `plugin:jaiminho:probe2:connected`. Both were reverted.
- A new plugin entry in `marketplace.json` (`jaiminho-jira`) could be installed right
  away, without `marketplace update`.
- `plugin update jaiminho@jaiminho-ai-workflow` (both profiles) prints:
  `jaiminho is read from its folder, <repo>/plugins/jaiminho: nothing to update. Edits there take effect at the next session start or /reload-plugins.`
  and `✔ jaiminho is already at the latest version (0.0.1).`
  `plugin marketplace update jaiminho-ai-workflow` prints `Validating local marketplace`
  and only changes `lastUpdated`.
- Version bump, run in a throwaway config dir against a copy of the repo. After the
  bump to 0.0.2, the next init already reported `"version":"0.0.2"` with the source path,
  and `plugin list` showed `version 0.0.1, folderVersion 0.0.2`. `plugin update` then
  printed `updated from 0.0.1 to 0.0.2`, created `cache/.../0.0.2/`, and marked `0.0.1`
  with `.orphaned_at`. The bump is bookkeeping only.
- With the source folder moved away, the init lists no jaiminho plugin and no skill.
  `plugin list` shows `Status: ✘ failed to load  Error: Marketplace jaiminho-ai-workflow failed to load: cache-miss`.
  The cache copy is **not** used as a fallback. The repo path is load-bearing: moving
  or deleting the repo breaks the plugin in every session of both profiles.

Developer workflow: edit the files in the repo, then start a new session (or run
`/reload-plugins`). Bump `version` and run `claude plugin update` only to keep
`plugin list` consistent.

## 6. MCP server name collision

Verdict: servers are matched by endpoint (command + args), not by name. A plugin server
is namespaced as `plugin:<plugin>:<server>`, and its tools are prefixed
`mcp__plugin_<plugin>_<server>__`.

Evidence: scratch repos with a project `.mcp.json` server named `playwright`, run with
`personal "${PROBE[@]}"` and `work "${PROBE[@]}"`. Both profiles gave the same result.

| Project `playwright` args | init `mcp_servers` | MCP tool prefixes |
|---|---|---|
| `@playwright/mcp@latest --headless --isolated` (identical to the plugin) | `playwright:connected` only; the plugin's server is dropped | `mcp__playwright__` |
| `@playwright/mcp@latest --headless` (different) | `playwright:connected` and `plugin:jaiminho:playwright:connected` | `mcp__playwright__` and `mcp__plugin_jaiminho_playwright__` |

- A project `.mcp.json` server connected in `-p` mode although `claude mcp list` reported
  it `⏸ Pending approval (run claude to approve)`. `claude mcp list` shows both entries
  in the identical case; only the session drops the duplicate.
- Hooks or permission rules written as `mcp__playwright__*` do not match the plugin's tools.

## 7. Per-profile MCP (Jira only in personal)

Verdict: use a second plugin, `jaiminho-jira`, in the same marketplace, installed only
in the personal profile.

Evidence:

```bash
personal plugin install jaiminho-jira@jaiminho-ai-workflow --scope user
```

It wrote only personal files: `settings.json` `enabledPlugins["jaiminho-jira@jaiminho-ai-workflow"]`,
an `installed_plugins.json` entry, and `cache/jaiminho-ai-workflow/jaiminho-jira/0.0.1/`.
The work snapshot showed no change.

- personal init: plugins `jaiminho, jaiminho-jira`, mcp `plugin:jaiminho-jira:jira-probe:connected`.
- work init: plugins `jaiminho`, no `jira-probe`, `claude.ai Atlassian MCP:connected`.
- `plugin list --json`: personal has both ids, work has `jaiminho@jaiminho-ai-workflow` only.

Rejected alternatives:

- Env-var gating: an unset variable does not skip the server (see 4).
- `claude plugin disable`: it acts on a whole plugin, so the Jira server would still
  need its own plugin, installed in work and then disabled. **Not tested.**
- The per-server toggle in `/mcp`: **not tested.**

## 8. Bundled files

Verdict: `${CLAUDE_PLUGIN_ROOT}` and `${CLAUDE_SKILL_DIR}` are substituted in the skill
body and in frontmatter `allowed-tools`. They resolve to the source folder in both
profiles. Reading the files needs a permission rule in the default permission mode.

Evidence, `personal -p "/jaiminho:doctor"` and `work -p ...`. The expanded skill in the
transcript reads `Plugin root as substituted at load time: <repo>/plugins/jaiminho`
and `Skill directory ...: <same>/skills/doctor`.

Permission behavior (personal: `permissionMode: default`; work: `permissionMode: auto`):

| Skill setup | personal (default) | work (auto) |
|---|---|---|
| no `allowed-tools`, body says "Read `${CLAUDE_PLUGIN_ROOT}/templates/probe.md`" | Read denied (`permission_denials: Read`) | Read allowed |
| no `allowed-tools`, Read of `${CLAUDE_SKILL_DIR}/reference.md` | Read denied | not run |
| `allowed-tools: Read(${CLAUDE_PLUGIN_ROOT}/**)` | Read denied (rule does not match) | not run |
| `allowed-tools: Read(/${CLAUDE_PLUGIN_ROOT}/**)` (shipped form, expands to `//<abs path>/**`) | Read allowed, marker returned | Read allowed, marker returned |
| inline ``!`cat "${CLAUDE_PLUGIN_ROOT}/stacks/probe.md"` `` | skill fails: `cat in '<path>' was blocked ... may only concatenate files from the allowed working directories` | not run inline; turned into `[run this first ...]` and the model ran it with Bash |

Side effect of `allowed-tools`: in the default mode, a model-initiated Skill call needs
permission. With the prompt "Run the jaiminho doctor check.", personal denied the `Skill`
tool twice. Without `allowed-tools`, the same prompt launched the skill and then the
Read was denied. Either of these settings rules, tested in a scratch
`.claude/settings.local.json`, makes the full path work in the default mode:
`"permissions":{"allow":["Skill(jaiminho:*)"]}` (with the shipped `allowed-tools`), or
`"permissions":{"allow":["Read(/<repo>/plugins/**)"]}`
(without it). A user-typed `/jaiminho:doctor` works in the default mode with no extra rule.

## 9. Output style

Verdict: a plugin can ship styles in `output-styles/*.md`. `force-for-plugin: true`
applies one automatically and overrides the user's `outputStyle`. Setting
`"outputStyle": "Concise"` takes effect: Concise is a built-in style in 2.1.319.

Evidence: persisted `personal -p` runs in a scratch repo, with the style set in
`.claude/settings.local.json` or a plugin loaded with `--plugin-dir`. Each request's
system prompt was read from the transcript's `api-request-blob`.

| Setting | init `output_style` | System prompt |
|---|---|---|
| none | `default` | no style section (32393 bytes) |
| `"outputStyle":"Concise"` (personal and work) | `Concise` | `Output Style: Concise`, `# Concise Style Active` |
| `"outputStyle":"Explanatory"` | `Explanatory` | `# Explanatory Style Active` |
| `"outputStyle":"NoSuchStyle"` | `NoSuchStyle` | default prompt, byte-identical to none; silently ignored |
| plugin style, `force-for-plugin: false` | `default` | not applied |
| same, plus `"outputStyle":"style-plain:terse-plain"` | `style-plain:terse-plain` | `Output Style: style-plain:terse-plain` and the style text |
| plugin style, `force-for-plugin: true` | `default` | `Output Style: style-forced:terse-forced` and the style text |
| forced plugin style plus `"outputStyle":"Concise"` | `Concise` | the forced plugin style; Concise is not applied |

- The init field `output_style` echoes the setting, not the applied style. Check the
  system prompt instead.
- Plugin styles were tested with `--plugin-dir` scratch plugins, not through the
  marketplace install.
- User-level `settings.json` `outputStyle` was **not tested**. It is the same key at a
  lower-precedence scope.

## 10. Other findings that affect the plan

- **Trust.** Interactive: a plugin SessionStart hook does not run until the workspace
  trust dialog is accepted, and Enter on the dialog selects `No, exit`. No plugin MCP
  approval prompt appeared after trust. `-p`: no trust dialog, and user-scope plugin
  hooks and MCP servers ran in a folder never trusted (no `projects` entry in either
  `.claude.json`).
- **Org policy.** The work profile's `remote-settings.json` holds only
  `{"channelsEnabled": true}`, with no `strictKnownMarketplaces` or `blockedMarketplaces`.
  The add and install commands succeeded.
- **Skill auto-trigger.** Work (auto mode): "Run the jaiminho doctor check." made a
  `Skill {"skill":"jaiminho:doctor"}` call, which returned the marker. Personal (default
  mode): see 8.
- **Repo path is load-bearing.** See 5. Keep the repo at
  `<repo>`, or re-add the marketplace after
  moving it.
- **Cost per session.** Every session in every project starts the plugin's MCP servers.
  Playwright alone adds 25 tools (`mcp__plugin_jaiminho_playwright__*`). The `probe`
  server in `plugins/jaiminho/.mcp.json` and `jira-probe` in `plugins/jaiminho-jira`
  are throwaway, and are meant to be removed or replaced in the next phase.
- **Node dependencies.** A plugin loaded in place does not get its `package.json`
  dependencies installed by Claude Code (docs). The skeleton has none, and the probe
  server uses only Node built-ins.
- **Session side effects.** Probe sessions write transcripts under `<cfg>/projects/` and
  update `pluginUsage`, `skillUsage` and caches in `.claude.json`. They also create
  `<cfg>/plugins/data/<plugin-id>/`.
