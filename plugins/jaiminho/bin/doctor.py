#!/usr/bin/env python3
"""jaiminho doctor: preflight checks for the jaiminho workflow.

Usage: doctor.sh [project dir] [--profile work|personal|both] [--json] [--assume-installed]

Read-only. It reads Claude Code configuration files and project files, runs read-only git
commands and the adapter lint, and prints one line per check: OK | WARN | FAIL | INFO.
It never prints a secret: for credentials it reports names, locations and booleans only.

Exit code: 0 when nothing blocks the workflow (no FAIL), 1 when a check fails, 2 on usage errors.

--in-session (used by the skill) and --hook mean jaiminho is loaded in the current session's
profile even when it is not installed there (a --plugin-dir session).

--hook is the SessionStart subset: current profile only, fast checks only, and output only when a
check fails (at most three lines, as a hook JSON object).

MCP servers are resolved the way Claude Code 2.1.319 loads them for a session in the project
directory: the .mcp.json of that directory and of every parent directory (nearest wins), the
local scope of the main checkout (<config>/.claude.json projects[<main checkout>]), user scope,
account connectors and enabled plugins. Approval and disabled lists come from the checkout's
.claude/settings.json and .claude/settings.local.json, the main checkout's
.claude/settings.local.json (also applied in linked worktrees) and that projects entry.
A profile whose adapter Tools rows all say 'not used' is skipped with one INFO line.

The marketplace and the plugin folders are resolved from each profile's
plugins/known_marketplaces.json (installLocation) and the marketplace manifest, or from the
--plugin-dir values of the session that runs the doctor. Only the in-repository check (the
identical copies of bin/with-secrets and bin/setup-stub.cjs) looks at this plugin's sibling folder.

Environment overrides (used by tests; normal use needs none):
  JAIMINHO_PROFILE_WORK_DIR      config dir of the work profile      (default ~/.claude)
  JAIMINHO_PROFILE_PERSONAL_DIR  config dir of the personal profile  (default ~/.claude_personal)
  JAIMINHO_SECRETS_FILE          secrets file (default ~/.config/jaiminho/secrets.env)
  JAIMINHO_MCP_LOG_DIR           Claude Code MCP log root (default ~/.cache/claude-cli-nodejs)
"""
import argparse
import datetime
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import sys
import time

HOME = os.path.expanduser('~')
PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MARKETPLACE = 'jaiminho-ai-workflow'
OUR_PLUGINS = ('jaiminho', 'jaiminho-jira')
# Files that ship as identical copies in every plugin of ours (plugins/*/bin/).
SHARED_BIN = ('with-secrets', 'setup-stub.cjs')
# Claude Code 2.1.319 skips a stdio server that failed to start for 15 minutes
# (<config>/mcp-needs-auth-cache.json entry with a millisecond timestamp).
FAILURE_CACHE_MS = 900000
# WARN checks that the SessionStart hook reports together with every FAIL.
HOOK_ALSO = ('mcp.failure-cache',)
CAPABILITIES = ('browser', 'design', 'tracker')
CAP_PATTERNS = {
    'browser': re.compile(r'playwright|puppeteer|chrome|browser', re.I),
    'design': re.compile(r'figma', re.I),
    'tracker': re.compile(r'jira|atlassian', re.I),
}
STALE_DAYS = 30
# Credential detection. Names only: values are tested, never stored or printed.
CRED_NAME = re.compile(r'(token|secret|passw(or)?d|api[-_]?key|apikey|access[-_]?key|private[-_]?key|credential|auth)', re.I)
CRED_ENV_NAME = re.compile(r'(TOKEN|SECRET|PASSW(OR)?D|API_?KEY|APIKEY|ACCESS_?KEY|PRIVATE_?KEY|CREDENTIAL|_PAT$|^PAT_|AUTH)', re.I)
KNOWN_TOKEN = re.compile(r'(ATATT[0-9A-Za-z_\-=]{20,}|figd_[0-9A-Za-z_\-]{20,}|gh[pousr]_[0-9A-Za-z]{20,}|github_pat_[0-9A-Za-z_]{20,}'
                         r'|sk-[0-9A-Za-z_\-]{20,}|xox[abprs]-[0-9A-Za-z\-]{10,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{30,}|glpat-[0-9A-Za-z_\-]{20,})')
REF_ONLY = re.compile(r'^\$\{[A-Za-z_][A-Za-z0-9_]*(:-[^}]*)?\}$|^\$[A-Za-z_][A-Za-z0-9_]*$')
PLACEHOLDER = re.compile(r'^(<.*>|x{3,}|\*+|changeme|change-me|none|null|todo|your[_-].*|.*_here|.*your[_-]?(api[_-]?)?(key|token).*|example.*|placeholder.*|true|false|\d{1,5})$', re.I)


def tilde(path):
    if path and (path == HOME or path.startswith(HOME + os.sep)):
        return '~' + path[len(HOME):]
    return path


def is_regular(path):
    """True for a regular file (or a link to one). A FIFO or device would block or never end."""
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except OSError:
        return False


def load_json(path):
    """Return (data, problem). problem is None, 'missing' or 'unparsable'."""
    if not os.path.lexists(path):
        return None, 'missing'
    if not is_regular(path):
        return None, 'unparsable'
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh), None
    except FileNotFoundError:
        return None, 'missing'
    except (OSError, ValueError):
        return None, 'unparsable'


def run(cmd, cwd=None, timeout=10):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, '', str(exc)


def secrets_path():
    return os.environ.get('JAIMINHO_SECRETS_FILE') or os.path.join(HOME, '.config', 'jaiminho', 'secrets.env')


def secrets_names(path):
    """Names of variables with a non-empty value in the secrets file. Values are discarded."""
    names = set()
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('export '):
                line = line[7:].lstrip()
            if '=' not in line:
                continue
            key, val = line.split('=', 1)
            key, val = key.strip(), val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in '"\'':
                val = val[1:-1]
            else:
                val = re.split(r'\s+#', val, maxsplit=1)[0].strip()
            if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', key) and val:
                names.add(key)
    return names


# ---------------------------------------------------------------------------------------------
# Profiles

def profile_dirs():
    """Config dir per profile name. An unrecognized CLAUDE_CONFIG_DIR is the profile 'current'."""
    work = os.path.normpath(os.environ.get('JAIMINHO_PROFILE_WORK_DIR') or os.path.join(HOME, '.claude'))
    personal = os.path.normpath(os.environ.get('JAIMINHO_PROFILE_PERSONAL_DIR') or os.path.join(HOME, '.claude_personal'))
    dirs = {'work': work, 'personal': personal}
    cfg = os.environ.get('CLAUDE_CONFIG_DIR')
    if cfg and os.path.normpath(cfg) not in (work, personal, os.path.normpath(os.path.join(HOME, '.claude'))):
        dirs['current'] = os.path.normpath(cfg)
    return dirs


def global_config_file(cfg_dir):
    if os.path.normpath(cfg_dir) == os.path.normpath(os.path.join(HOME, '.claude')):
        return os.path.join(HOME, '.claude.json')
    return os.path.join(cfg_dir, '.claude.json')


def current_profile():
    cfg = os.environ.get('CLAUDE_CONFIG_DIR')
    if not cfg:
        return 'work'
    cfg = os.path.normpath(cfg)
    for name, d in profile_dirs().items():
        if cfg == d:
            return name
    return 'work'


# ---------------------------------------------------------------------------------------------
# Result collection

class Report:
    def __init__(self):
        self.checks = []

    def add(self, level, check_id, message, fix=None, profile=None):
        self.checks.append({'level': level, 'id': check_id, 'profile': profile, 'message': message, 'fix': fix})

    def exit_code(self):
        return 1 if any(c['level'] == 'FAIL' for c in self.checks) else 0


def real(path):
    return os.path.realpath(path) if path else None


def inside(path, base):
    p, b = real(path), real(base)
    return bool(p and b) and (p == b or p.startswith(b.rstrip(os.sep) + os.sep))


def known_marketplaces(cfg):
    data, _ = load_json(os.path.join(cfg, 'plugins', 'known_marketplaces.json'))
    return data if isinstance(data, dict) else {}


def market_location(cfg, mk, settings=None):
    """Directory a profile registered for marketplace mk: installLocation, else the declared path."""
    entry = known_marketplaces(cfg).get(mk) or {}
    src = entry.get('installLocation') or ((entry.get('source') or {}).get('path'))
    if not src and isinstance(settings, dict):
        src = (((settings.get('extraKnownMarketplaces') or {}).get(mk) or {}).get('source') or {}).get('path')
    return src


def market_plugin_root(market_root, pname):
    """Folder of plugin pname inside a local marketplace, from its manifest's relative source."""
    if not market_root:
        return None
    data, _ = load_json(os.path.join(market_root, '.claude-plugin', 'marketplace.json'))
    for entry in (data or {}).get('plugins') or [] if isinstance(data, dict) else []:
        if isinstance(entry, dict) and entry.get('name') == pname and isinstance(entry.get('source'), str):
            root = os.path.normpath(os.path.join(market_root, entry['source']))
            return root if os.path.isdir(root) else None
    return None


_MK = None


def marketplace_name():
    """Name of the marketplace that serves this copy of the plugin, read from the profiles."""
    global _MK
    if _MK is None:
        _MK = DEFAULT_MARKETPLACE
        for cfg in profile_dirs().values():
            for name, entry in known_marketplaces(cfg).items():
                loc = (entry or {}).get('installLocation') if isinstance(entry, dict) else None
                if loc and real(market_plugin_root(loc, 'jaiminho')) == real(PLUGIN_ROOT):
                    _MK = name
                    return _MK
    return _MK


def plugin_version(root):
    data, _ = load_json(os.path.join(root, '.claude-plugin', 'plugin.json')) if root else (None, None)
    return (data or {}).get('version') if isinstance(data, dict) else None


def our_plugin_root(pname, cfg, mk, installed, session_dirs):
    """Folder a session of this profile loads plugin pname from (sessions read it live)."""
    if session_dirs.get(pname):
        return session_dirs[pname]
    root = market_plugin_root(market_location(cfg, mk), pname)
    if root:
        return root
    entries = (installed or {}).get(f'{pname}@{mk}') or []
    path = entries[0].get('installPath') if entries and isinstance(entries[0], dict) else None
    if path and os.path.isdir(path):
        return path
    return PLUGIN_ROOT if pname == 'jaiminho' else None


def expand(value, plugin_root):
    return str(value).replace('${CLAUDE_PLUGIN_ROOT}', plugin_root)


def server_signature(spec, plugin_root=''):
    if not isinstance(spec, dict):
        return None
    if spec.get('url'):
        return ('url', spec.get('url'))
    return ('cmd', expand(spec.get('command', ''), plugin_root), tuple(expand(a, plugin_root) for a in spec.get('args', []) or []))


def capabilities_of(name, spec):
    text = name
    if isinstance(spec, dict):
        text += ' ' + str(spec.get('command', '')) + ' ' + ' '.join(str(a) for a in spec.get('args', []) or []) + ' ' + str(spec.get('url', ''))
    return {c for c, pat in CAP_PATTERNS.items() if pat.search(text)}


def wrapper_requirements(spec):
    """Required variable names of a server started through bin/with-secrets."""
    args = [str(a) for a in (spec.get('args') or [])] if isinstance(spec, dict) else []
    for i, a in enumerate(args):
        if a.endswith('/bin/with-secrets'):
            names = []
            for b in args[i + 1:]:
                if b == '--':
                    break
                if not b.endswith('?'):
                    names.append(b)
            return names
    return []


def plugin_mcp_servers(root):
    servers = {}
    data, _ = load_json(os.path.join(root, '.mcp.json'))
    if isinstance(data, dict):
        servers.update(data.get('mcpServers', data) if isinstance(data.get('mcpServers', data), dict) else {})
    manifest, _ = load_json(os.path.join(root, '.claude-plugin', 'plugin.json'))
    inline = (manifest or {}).get('mcpServers') if isinstance(manifest, dict) else None
    if isinstance(inline, dict):
        servers.update(inline)
    return {k: v for k, v in servers.items() if isinstance(v, dict)}


# ---------------------------------------------------------------------------------------------
# Project context

def split_cells(line):
    """Cells of a markdown table row, split on unescaped pipes."""
    body = line.strip()
    body = body[1:] if body.startswith('|') else body
    body = body[:-1] if body.endswith('|') and not body.endswith('\\|') else body
    return [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', body)]


def adapter_facts(path):
    """Rows of the adapter's Tracker, Design and Tools tables: {'Tracker': {field: value}, 'Design': {...},
    'Tools': {(capability, profile): (provider, checked)}}. Empty when the adapter is missing or unreadable."""
    if not is_regular(path):
        return {}
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            text = fh.read(512 * 1024)
    except OSError:
        return {}
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    facts, section, header = {'Tracker': {}, 'Design': {}, 'Tools': {}}, None, None
    for line in text.splitlines():
        if line.startswith('## '):
            section, header = line[3:].strip(), None
            continue
        if section not in facts or not line.lstrip().startswith('|'):
            continue
        cells = split_cells(line)
        if header is None:
            header = cells
            continue
        if all(re.fullmatch(r':?-{3,}:?', c) for c in cells if c):
            continue
        # Backticks are markdown code spans; they are removed, not trimmed, so a quoted cell never
        # leaves an unbalanced backtick in a doctor message.
        row = {k: v.replace('`', '').strip() for k, v in zip(header, cells)}
        if section == 'Tools':
            key = (row.get('Capability', ''), row.get('Profile', ''))
            facts['Tools'][key] = (row.get('Provider', ''), row.get('Checked', ''))
        else:
            facts[section].setdefault(row.get('Field', ''), row.get('Value', ''))
    return facts


NOT_USED = re.compile(r'^not used$', re.I)


def profile_not_used(project, profile):
    """True when the adapter's Tools rows say 'not used' for this profile (every row it has for it)."""
    rows = [v[0] for (cap, prof), v in ((project.facts or {}).get('Tools') or {}).items() if prof == profile]
    return bool(rows) and all(NOT_USED.match(r) for r in rows)


NO_VALUE = re.compile(r'^(none|no|n/a|unknown|not used|-|)$', re.I)


def adapter_capability(project, cap, profile):
    """What the adapter says about a tracker or design capability for one profile.

    Returns ('not-needed', reason), ('provider', text) or (None, None). 'none' as the project's
    Tracker or Design source means no check; a provider named in the Tools row of this profile,
    or in the Tracker row 'Read through (<profile> profile)', counts as a working provider."""
    facts = project.facts or {}
    if cap == 'tracker':
        value = (facts.get('Tracker') or {}).get('Tracker', '')
        if re.match(r'^none\b', value, re.I):
            return 'not-needed', f'adapter Tracker: {value}'
        cap_name, extra = 'Tracker', (facts.get('Tracker') or {}).get(f'Read through ({profile} profile)', '')
    elif cap == 'design':
        value = (facts.get('Design') or {}).get('Design source', '')
        if re.match(r'^none\b', value, re.I):
            return 'not-needed', f'adapter Design source: {value}'
        cap_name, extra = 'Design', ''
    else:
        return None, None
    provider, checked = (facts.get('Tools') or {}).get((cap_name, profile), ('', ''))
    if provider and not NO_VALUE.match(provider):
        return 'provider', f'{provider} (adapter Tools, {profile}, checked {checked or "-"})'
    if extra and not NO_VALUE.match(extra):
        return 'provider', f'{extra} (adapter Tracker, read through in the {profile} profile)'
    return None, None


def mcp_json_chain(start):
    """The project .mcp.json files a session started in `start` loads, farthest first.

    Claude Code 2.1.319 reads .mcp.json from the session directory and from every parent directory
    up to the filesystem root; on a name clash the file nearest to the session directory wins
    (observed with `claude mcp list` and the init event of `claude -p` in a scratch tree, including
    a nested and a sibling linked worktree). A linked worktree outside the main checkout therefore
    does not get the main checkout's .mcp.json."""
    files, d = [], os.path.abspath(start)
    while True:
        f = os.path.join(d, '.mcp.json')
        if os.path.lexists(f):
            files.append(f)
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return list(reversed(files))


class Project:
    def __init__(self, path):
        self.arg = os.path.abspath(path)
        # The plans dir rule lives in bin/plans-dir.sh, shared with the skills and the hook.
        rc, out, _ = run(['bash', os.path.join(PLUGIN_ROOT, 'bin', 'plans-dir.sh'), self.arg])
        info = dict(l.split('=', 1) for l in out.splitlines() if '=' in l) if rc == 0 else {}
        self.is_repo = bool(info.get('root'))
        self.root = os.path.normpath(info['root']) if self.is_repo else self.arg
        self.main = os.path.normpath(info.get('main') or self.root)
        self.linked = info.get('linked') == 'yes'
        self.main_known = info.get('main_known') != 'no'
        self.plans_name = info.get('name') or '.ai_plans'
        self.plans_path = info.get('plans_dir') or os.path.join(self.main, '.ai_plans')
        self.plans_checkout = info.get('checkout') or self.main
        self.shadowed = info.get('shadowed') if info.get('shadowed') not in (None, '', 'none') else None
        # plans_dir: the name of the plans dir in use, or None when none exists yet.
        self.plans_dir = self.plans_name if info.get('exists') == 'yes' else None
        self.legacy = self.plans_dir == '.ai_plan'
        # The checkout's own .mcp.json, for the credential checks.
        self.mcp, self.mcp_problem = load_json(os.path.join(self.root, '.mcp.json'))
        # Every .mcp.json a session in this directory loads (this directory and its parents).
        self.mcp_chain = []
        for f in mcp_json_chain(self.arg):
            data, problem = load_json(f)
            self.mcp_chain.append((f, data if isinstance(data, dict) else None, problem))
        # Local-scope servers and per-project state live in <config>/.claude.json projects[<key>].
        # Claude Code keys a repository by its main checkout: a session in a subdirectory or in a
        # linked worktree (nested or not) uses projects[<main checkout>], never projects[<worktree>]
        # or projects[<parent dir>] (observed in 2.1.319).
        self.local_key = self.main if self.is_repo else self.arg
        self.adapter = os.path.join(self.plans_path, 'PROJECT.md')
        self.facts = adapter_facts(self.adapter) if self.plans_dir else {}
        # Project settings: the checkout's .claude/settings.json and .claude/settings.local.json and,
        # in a linked worktree, the main checkout's .claude/settings.local.json, which Claude Code
        # also applies there (its disabledMcpjsonServers took effect in a sibling worktree; the main
        # checkout's settings.json did not; a parent directory's settings did not).
        self.settings = []
        layers = [('.claude/settings.json', self.root), ('.claude/settings.local.json', self.root)]
        if self.is_repo and real(self.main) != real(self.root):
            layers.append(('.claude/settings.local.json', self.main))
        for rel, base in layers:
            data, problem = load_json(os.path.join(base, rel))
            if isinstance(data, dict):
                self.settings.append((rel if base == self.root else os.path.join(tilde(base), rel), data))

    def mcp_servers(self):
        """Servers of the checkout's own .mcp.json (credential and log checks)."""
        if isinstance(self.mcp, dict) and isinstance(self.mcp.get('mcpServers'), dict):
            return {k: v for k, v in self.mcp['mcpServers'].items() if isinstance(v, dict)}
        return {}

    def project_mcp_servers(self):
        """{name: (spec, file)} of every project server a session here loads; the nearest file wins."""
        merged = {}
        for f, data, _ in self.mcp_chain:
            servers = data.get('mcpServers') if isinstance(data, dict) else None
            if isinstance(servers, dict):
                for k, v in servers.items():
                    if isinstance(v, dict):
                        merged[k] = (v, f)
        return merged

    def git_flag(self, *args, cwd=None):
        rc, out, _ = run(['git', '-C', cwd or self.root] + list(args))
        return rc, out


# ---------------------------------------------------------------------------------------------
# Provider resolution for one profile

def resolve_providers(profile, cfg_dir, project, settings, gconf, creds, enabled_ids, installed, session_dirs=None):
    """Every MCP server that can reach a session of this profile in this project, with its state."""
    servers = []
    proj_entry = {}
    if isinstance(gconf, dict):
        projects = gconf.get('projects') or {}
        entry = projects.get(project.local_key) if isinstance(projects, dict) else None
        if isinstance(entry, dict):
            proj_entry = entry
    disabled_any = set(proj_entry.get('disabledMcpServers') or [])

    # Approval lists for project .mcp.json servers.
    enabled_json, disabled_json, enable_all = set(), set(), False
    layers = [('user settings', settings)] + project.settings + [('.claude.json project entry', proj_entry)]
    for _, layer in layers:
        if not isinstance(layer, dict):
            continue
        enabled_json.update(layer.get('enabledMcpjsonServers') or [])
        disabled_json.update(layer.get('disabledMcpjsonServers') or [])
        if layer.get('enableAllProjectMcpServers') is True:
            enable_all = True

    oauth = (creds or {}).get('mcpOAuth') or {}
    oauth_by_name = {}
    for key, val in oauth.items():
        if isinstance(val, dict):
            oauth_by_name[val.get('serverName') or key.split('|')[0]] = bool(val.get('accessToken')) or bool(val.get('refreshToken'))

    def add(scope, name, spec, status, plugin=None, plugin_root='', origin=None):
        servers.append({'scope': scope, 'name': name, 'label': (f'plugin:{plugin}:{name}' if plugin else f'{scope}:{name}'),
                        'caps': capabilities_of(name, spec), 'status': status, 'plugin': plugin,
                        'sig': server_signature(spec, plugin_root), 'requires': wrapper_requirements(spec) if plugin in OUR_PLUGINS else [],
                        'spec': spec, 'origin': origin})

    def http_status(name, spec):
        if spec.get('headers'):
            return 'enabled'
        if name in oauth_by_name:
            return 'enabled' if oauth_by_name[name] else 'needs-auth'
        return 'needs-auth'

    for name, (spec, origin) in project.project_mcp_servers().items():
        if name in disabled_json or name in disabled_any:
            status = 'disabled'
        elif enable_all or name in enabled_json:
            status = 'enabled'
        else:
            status = 'pending'
        if status == 'enabled' and spec.get('url'):
            status = http_status(name, spec)
        add('project', name, spec, status, origin=origin)
    for name, spec in (proj_entry.get('mcpServers') or {}).items():
        if isinstance(spec, dict):
            status = 'disabled' if name in disabled_any else (http_status(name, spec) if spec.get('url') else 'enabled')
            add('local', name, spec, status, origin=project.local_key)
    for name, spec in ((gconf or {}).get('mcpServers') or {}).items():
        if isinstance(spec, dict):
            status = 'disabled' if name in disabled_any else (http_status(name, spec) if spec.get('url') else 'enabled')
            add('user', name, spec, status)
    for name in ((gconf or {}).get('claudeAiMcpEverConnected') or []):
        if isinstance(name, str):
            servers.append({'scope': 'connector', 'name': name, 'label': f'connector:{name}', 'caps': capabilities_of(name, None),
                            'status': 'disabled' if name in disabled_any else 'seen', 'plugin': None, 'sig': None, 'requires': [], 'spec': None})

    # Plugin servers: ours from the folder sessions load them from, others from their install path.
    mk = marketplace_name()
    for plugin_id in sorted(enabled_ids):
        pname, _, market = plugin_id.partition('@')
        if market == mk and pname in OUR_PLUGINS:
            root = our_plugin_root(pname, cfg_dir, mk, installed, session_dirs or {})
        else:
            entries = (installed or {}).get(plugin_id) or []
            root = entries[0].get('installPath') if entries and isinstance(entries[0], dict) else None
        if not root or not os.path.isdir(root):
            continue
        for name, spec in plugin_mcp_servers(root).items():
            label = f'plugin:{pname}:{name}'
            status = 'disabled' if (label in disabled_any or name in disabled_any) else 'enabled'
            add('plugin', name, spec, status, plugin=pname, plugin_root=root)
            servers[-1]['label'] = label

    # De-duplication as Claude Code does it: a plugin server with the same command and arguments
    # as a non-plugin server is dropped in favor of that server.
    non_plugin_sigs = {s['sig']: s['label'] for s in servers if s['scope'] in ('project', 'local', 'user') and s['sig'] and s['status'] != 'disabled'}
    for s in servers:
        if s['scope'] == 'plugin' and s['status'] == 'enabled' and s['sig'] in non_plugin_sigs:
            s['status'] = 'replaced'
            s['replaced_by'] = non_plugin_sigs[s['sig']]
    return servers


def describe(s, project=None):
    extra = ''
    if s['status'] == 'replaced':
        extra = f" by {s['replaced_by']}, same command"
    note = where(s, project)
    return f"{s['label']} ({s['status']}{extra}{', ' + note if note else ''})"


def where(s, project):
    """'from <file>' or 'local scope of <dir>' for a server defined outside the checkout being checked, else ''."""
    if project is None or not s.get('origin'):
        return ''
    if s['scope'] == 'project' and real(os.path.dirname(s['origin'])) != real(project.root):
        return f"from {tilde(s['origin'])}"
    if s['scope'] == 'local' and real(s['origin']) != real(project.root):
        return f"local scope of {tilde(s['origin'])}"
    return ''


def labelled(s, project):
    note = where(s, project)
    return s['label'] + (f' ({note})' if note else '')


# ---------------------------------------------------------------------------------------------
# Checks

def session_plugin_dirs():
    """{name: folder} of our plugins passed with --plugin-dir to the Claude Code process that runs this script.

    Walks the parent chain through /proc (Linux) and reads only the --plugin-dir values; nothing
    else from the command line is kept or printed. Returns an empty set where /proc is absent.
    """
    names, pid = {}, os.getppid()
    for _ in range(8):
        if pid <= 1:
            break
        try:
            with open(f'/proc/{pid}/cmdline', 'rb') as fh:
                argv = [a.decode('utf-8', 'replace') for a in fh.read().split(b'\0')]
            with open(f'/proc/{pid}/stat', encoding='utf-8', errors='replace') as fh:
                ppid = int(fh.read().rsplit(')', 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
        dirs = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == '--plugin-dir']
        dirs += [a.split('=', 1)[1] for a in argv if a.startswith('--plugin-dir=')]
        for d in dirs:
            d = os.path.abspath(os.path.expanduser(d))
            manifest, _ = load_json(os.path.join(d, '.claude-plugin', 'plugin.json'))
            if isinstance(manifest, dict) and manifest.get('name') in OUR_PLUGINS:
                names[manifest['name']] = d
        if dirs:
            break
        pid = ppid
    return names


def check_profile(rep, profile, project, hook=False, loaded=False, assume=False):
    if profile_not_used(project, profile):
        if not hook:
            rep.add('INFO', 'profile.not-used', f'{profile} profile: the adapter Tools rows say not used for this project; every {profile} check is skipped',
                    f'if you use the {profile} profile here, run /jaiminho:onboard in a session of it and answer the profile question', profile)
        return []
    cfg = profile_dirs()[profile]
    mk = marketplace_name()
    settings, sproblem = load_json(os.path.join(cfg, 'settings.json'))
    if sproblem == 'unparsable':
        rep.add('FAIL', 'profile.settings', f'{tilde(cfg)}/settings.json is not valid JSON', 'fix the JSON by hand; Claude Code cannot read it either', profile)
    settings = settings if isinstance(settings, dict) else {}
    gconf, gproblem = load_json(global_config_file(cfg))
    if gproblem == 'unparsable':
        rep.add('WARN', 'profile.config', f'{tilde(global_config_file(cfg))} is not valid JSON; user and local MCP scopes not read', None, profile)
    creds, _ = load_json(os.path.join(cfg, '.credentials.json'))
    installed_doc, _ = load_json(os.path.join(cfg, 'plugins', 'installed_plugins.json'))
    installed = (installed_doc or {}).get('plugins') if isinstance(installed_doc, dict) else {}
    installed = installed if isinstance(installed, dict) else {}
    session_dirs = session_plugin_dirs() if loaded else {}
    if assume:
        # Preview: bin/install.sh installs both plugins from the marketplace this copy belongs to,
        # so their servers are the ones in this copy (jaiminho-jira is the sibling plugin folder).
        for pname in OUR_PLUGINS:
            sib = PLUGIN_ROOT if pname == 'jaiminho' else os.path.join(os.path.dirname(PLUGIN_ROOT), pname)
            if os.path.isfile(os.path.join(sib, '.claude-plugin', 'plugin.json')):
                session_dirs.setdefault(pname, sib)

    enabled = {k for k, v in (settings.get('enabledPlugins') or {}).items() if v is True}
    for _, layer in project.settings:
        for k, v in (layer.get('enabledPlugins') or {}).items():
            if v is True:
                enabled.add(k)
            elif v is False:
                enabled.discard(k)
    if assume:
        # Preview: the plugins as bin/install.sh installs them (jaiminho everywhere, jaiminho-jira in personal).
        enabled.add(f'jaiminho@{mk}')
        if profile == 'personal':
            enabled.add(f'jaiminho-jira@{mk}')
    configured = set(enabled)
    if loaded:
        # The caller runs inside a session that loaded jaiminho (hook, or the skill), possibly
        # through --plugin-dir rather than an install. A --plugin-dir jaiminho-jira is only
        # visible on the command line of the Claude Code process.
        enabled.add(f'jaiminho@{mk}')
        enabled.update(f'{n}@{mk}' for n in session_dirs)

    if assume and not hook:
        rep.add('INFO', 'plugin.assumed', 'preview: plugins assumed installed as bin/install.sh installs them; install state not checked', None, profile)
    if not hook and not assume:
        # Marketplace source: the folder this profile registered (known_marketplaces.json installLocation).
        src = market_location(cfg, mk, settings)
        live = market_plugin_root(src, 'jaiminho') if src else None
        if not src:
            rep.add('FAIL', 'plugin.marketplace', f'marketplace {mk} is not added in this profile', 'run bin/install.sh from the jaiminho repository', profile)
        elif not os.path.isfile(os.path.join(src, '.claude-plugin', 'marketplace.json')):
            rep.add('FAIL', 'plugin.marketplace', f'marketplace {mk} was added from {tilde(src)}, which no longer exists; sessions load the plugin from that path',
                    f'move the repository back to {tilde(src)}, or run: claude plugin marketplace remove {mk} && bin/install.sh (from the new location)', profile)
        elif live and real(live) != real(PLUGIN_ROOT) and not session_dirs.get('jaiminho'):
            rep.add('WARN', 'plugin.marketplace', f'sessions of this profile load jaiminho from {tilde(live)}, not from this copy ({tilde(PLUGIN_ROOT)})',
                    'edits in this copy are not seen by sessions; re-add the marketplace from the copy you edit', profile)
        else:
            rep.add('OK', 'plugin.marketplace', f'marketplace {mk} -> {tilde(src)}', None, profile)

        # Plugins installed (installed_plugins.json) and enabled (enabledPlugins), and current.
        for pname in OUR_PLUGINS:
            pid = f'{pname}@{mk}'
            repo_version = plugin_version(our_plugin_root(pname, cfg, mk, installed, session_dirs))
            entries = installed.get(pid) or []
            is_installed = bool(entries)
            inst_version = entries[0].get('version') if entries and isinstance(entries[0], dict) else None
            expected = pname == 'jaiminho' or profile == 'personal'
            if pid in enabled and pid not in configured:
                rep.add('WARN', f'plugin.{pname}', f'{pid} is loaded in this session but not installed in the {profile} profile (--plugin-dir?); other sessions do not get it',
                        f'bin/install.sh --profile {profile}', profile)
            elif pid in enabled and not is_installed:
                rep.add('WARN', f'plugin.{pname}', f'{pid} is enabled in settings.json but has no entry in plugins/installed_plugins.json',
                        f'bin/install.sh --profile {profile}', profile)
            elif pid in enabled:
                if inst_version and repo_version and inst_version != repo_version:
                    rep.add('WARN', f'plugin.{pname}', f'{pid} enabled; recorded version {inst_version}, repository {repo_version} (sessions already use the repository files)',
                            f'bookkeeping only: claude plugin update {pid}', profile)
                else:
                    rep.add('OK', f'plugin.{pname}', f'{pid} installed and enabled, version {inst_version or repo_version}', None, profile)
            elif is_installed:
                rep.add('INFO' if pname == 'jaiminho-jira' else 'FAIL', f'plugin.{pname}', f'{pid} is installed but disabled in this profile',
                        f'claude plugin enable {pid}', profile)
            elif expected:
                level = 'FAIL' if pname == 'jaiminho' else 'INFO'
                why = 'the workflow skills are not available' if pname == 'jaiminho' else 'tracker comes from another provider or is missing (see capability.tracker)'
                rep.add(level, f'plugin.{pname}', f'{pid} not installed in this profile: {why}', f'bin/install.sh --profile {profile}', profile)
            elif pname == 'jaiminho-jira':
                rep.add('OK', f'plugin.{pname}', f'{pid} not installed (expected in the {profile} profile)', None, profile)

    servers = resolve_providers(profile, cfg, project, settings, gconf, creds, enabled, installed, session_dirs)

    # Secrets for our enabled plugin servers.
    spath = secrets_path()
    names, sproblem = set(), None
    if os.path.isfile(spath):
        try:
            names = secrets_names(spath)
        except OSError:
            sproblem = 'unreadable'
    else:
        sproblem = 'missing'
    needing = [s for s in servers if s['scope'] == 'plugin' and s['plugin'] in OUR_PLUGINS and s['status'] == 'enabled' and s['requires']]
    # bin/with-secrets also accepts a non-empty value inherited from the environment.
    inherited = {n for s in needing for n in s['requires'] if n not in names and os.environ.get(n)}
    for s in needing:
        missing = [n for n in s['requires'] if n not in names and n not in inherited]
        s['missing'] = missing
        if missing:
            s['status'] = 'setup-stub'

    available = {'enabled', 'seen'}
    for cap in CAPABILITIES:
        provs = [s for s in servers if cap in s['caps']]
        live = [s for s in provs if s['status'] in available]
        pending = [s for s in provs if s['status'] == 'pending']
        failing = [s for s in provs if s['status'] == 'setup-stub']
        names_txt = ', '.join(describe(s, project) for s in provs) or 'none'
        verdict, why = adapter_capability(project, cap, profile)
        if live:
            if not hook:
                rep.add('OK', f'capability.{cap}', f'{cap}: {names_txt}', None, profile)
        elif verdict == 'not-needed':
            if not hook:
                rep.add('OK', f'capability.{cap}', f'{cap}: not needed in this project ({why}); MCP servers: {names_txt}', None, profile)
        elif verdict == 'provider':
            if not hook:
                rep.add('OK', f'capability.{cap}', f'{cap}: {why}; MCP servers: {names_txt}', None, profile)
        elif pending:
            if not hook:
                rep.add('WARN', f'capability.{cap}', f'{cap}: only unapproved project servers: {names_txt}',
                        'approve them in /mcp, or add their names to enabledMcpjsonServers in .claude/settings.local.json', profile)
        else:
            if failing:
                fix = f"set {', '.join(sorted({n for s in failing for n in s['missing']}))} in {tilde(spath)}"
            elif cap == 'tracker' and profile == 'work':
                fix = 'connect the claude.ai Atlassian connector for this account (the work profile does not install jaiminho-jira)'
            elif cap == 'tracker':
                fix = 'bin/install.sh --profile personal (installs jaiminho-jira), then fill JIRA_BASE_URL, JIRA_USERNAME, JIRA_API_TOKEN in the secrets file'
            elif cap == 'browser':
                fix = 'install jaiminho (bin/install.sh); it ships the browser server'
            else:
                fix = f'install jaiminho (bin/install.sh) and set FIGMA_API_KEY in {tilde(spath)}'
            rep.add('FAIL', f'capability.{cap}', f'{cap}: no working provider ({names_txt})', fix, profile)
        # Duplicates: more than one server of this capability will start.
        starting = [s for s in provs if s['status'] in ('enabled', 'pending', 'setup-stub') and s['scope'] != 'connector']
        plugin_side = [s for s in starting if s['scope'] == 'plugin' and s['plugin'] in OUR_PLUGINS]
        others = [s for s in starting if s['scope'] != 'plugin']
        connectors = [s for s in provs if s['scope'] == 'connector' and s['status'] == 'seen']
        if not hook and plugin_side and others:
            p = plugin_side[0]
            fixes = []
            settings_file = '.claude/settings.local.json' + (f' of {tilde(project.root)}' if project.linked else '')
            for o in others:
                if o['scope'] == 'project':
                    cmd = ' '.join([str(p['spec'].get('command', ''))] + [str(a) for a in p['spec'].get('args', [])]).replace(PLUGIN_ROOT, '${CLAUDE_PLUGIN_ROOT}')
                    disable = f"""add "{o['name']}" to the "disabledMcpjsonServers" list in {settings_file} (for example {{"disabledMcpjsonServers": ["{o['name']}"]}})"""
                    if cap == 'browser':
                        fixes.append(f"make project server '{o['name']}' ({tilde(o['origin'])}) run exactly `{cmd}` so it replaces the plugin copy, or {disable}")
                    else:
                        fixes.append(disable)
                elif o['scope'] == 'local':
                    fixes.append(f"claude mcp remove {o['name']} -s local (run in {tilde(o['origin'])})")
                else:
                    fixes.append(f"claude mcp remove {o['name']} -s user")
            fixes.append(f"or keep {', '.join(o['label'] for o in others)} and turn off {p['label']} for this project in /mcp")
            rep.add('WARN', f'capability.{cap}.duplicate', f"{cap}: {len(plugin_side) + len(others)} servers start ({', '.join(labelled(s, project) for s in plugin_side + others)}) with different commands",
                    '; '.join(fixes), profile)
        if not hook and plugin_side and connectors and cap == 'tracker':
            rep.add('WARN', f'capability.{cap}.duplicate', f"{cap}: {plugin_side[0]['label']} and {connectors[0]['label']} both serve the tracker",
                    f'uninstall jaiminho-jira from the {profile} profile: claude plugin uninstall jaiminho-jira@{mk}', profile)

    # Claude Code records a stdio server that failed to start in <config>/mcp-needs-auth-cache.json
    # (timestamp in ms, id = hash of command, args and env) and skips it, without starting it, for
    # 15 minutes; a successful start or deleting the entry restores it (observed in 2.1.319).
    # Older entries no longer apply. The hook reports this check too.
    cache_file = os.path.join(cfg, 'mcp-needs-auth-cache.json')
    cache, _ = load_json(cache_file)
    now_ms = time.time() * 1000
    for key, val in sorted(cache.items()) if isinstance(cache, dict) else []:
        if not any(key.startswith(f'plugin:{p}:') for p in OUR_PLUGINS):
            continue
        ts = val.get('timestamp') if isinstance(val, dict) else None
        if not isinstance(ts, (int, float)):
            continue
        left_ms = FAILURE_CACHE_MS - (now_ms - ts)
        if left_ms <= 0 or left_ms > FAILURE_CACHE_MS:
            continue  # expired (or a clock in the future): sessions start the server again
        minutes = max(1, math.ceil(left_ms / 60000))
        since = datetime.datetime.fromtimestamp(ts / 1000).strftime('%H:%M')
        rep.add('WARN', 'mcp.failure-cache',
                f'{key} failed to start at {since}; Claude Code skips it for {minutes} more minute(s) ({tilde(cache_file)})',
                f'fix its cause first (see secrets.*), then delete the "{key}" entry from that file, or wait {minutes} minute(s)', profile)

    # Secrets file report.
    if needing:
        req = sorted({n for s in needing for n in s['requires']})
        if sproblem == 'missing' and not any(s.get('missing') for s in needing):
            if not hook:
                rep.add('OK', 'secrets.vars', f'secrets file {tilde(spath)} not found; {", ".join(req)} inherited from the environment', None, profile)
        elif sproblem == 'missing':
            level = 'FAIL' if any(c['level'] == 'FAIL' and c['id'].startswith('capability.') and c['profile'] == profile for c in rep.checks) else 'WARN'
            rep.add(level, 'secrets.file', f'secrets file {tilde(spath)} not found; enabled servers need {", ".join(req)}',
                    'bin/install.sh creates it from secrets.env.example (mode 600); then fill in the values', profile)
        elif sproblem == 'unreadable':
            rep.add('FAIL', 'secrets.file', f'secrets file {tilde(spath)} is not readable', 'chmod 600 and check the owner', profile)
        else:
            missing = sorted({n for s in needing for n in s.get('missing', [])})
            if missing:
                who = ', '.join(s['label'] for s in needing if s.get('missing'))
                def cap_ok(cap):
                    return (any(cap in o['caps'] and o['status'] in available for o in servers)
                            or adapter_capability(project, cap, profile)[0] in ('not-needed', 'provider'))
                covered = all(cap_ok(cap) for s in needing if s.get('missing') for cap in s['caps'])
                rep.add('WARN' if covered else 'FAIL', 'secrets.vars',
                        f'{who} will start as the setup_required stub, not the real server: {", ".join(missing)} empty or absent in {tilde(spath)}'
                        + (' (the capability has another provider, or the adapter does not need it)' if covered else ''),
                        f'set {", ".join(missing)} in {tilde(spath)}, then start a new session', profile)
            elif not hook:
                extra = f' ({", ".join(sorted(inherited))} inherited from the environment)' if inherited else ''
                rep.add('OK', 'secrets.vars', f'{tilde(spath)} defines {", ".join(req)}{extra}', None, profile)
    return servers


def check_secrets_mode(rep):
    spath = secrets_path()
    if not os.path.isfile(spath):
        return
    mode = stat.S_IMODE(os.stat(spath).st_mode)
    if mode & 0o077:
        rep.add('WARN', 'secrets.mode', f'{tilde(spath)} has mode {mode:o}; other users can read it', f'chmod 600 {tilde(spath)}')
    else:
        rep.add('OK', 'secrets.mode', f'{tilde(spath)} mode {mode:o}')


def plaintext_credentials(servers):
    """Yield (server, where) for credentials written literally in MCP server definitions. Never yields values."""
    def literal(val):
        val = str(val).strip()
        return bool(val) and not REF_ONLY.match(val) and not PLACEHOLDER.match(val)
    for name, spec in servers.items():
        args = [str(a) for a in spec.get('args', []) or []]
        for i, a in enumerate(args):
            m = re.match(r'^(--?[A-Za-z0-9][A-Za-z0-9_.-]*)=(.*)$', a, re.S)
            if m and CRED_NAME.search(m.group(1)) and literal(m.group(2)):
                yield name, f'argument {m.group(1)}=…'
                continue
            if re.match(r'^--?[A-Za-z0-9][A-Za-z0-9_.-]*$', a) and CRED_NAME.search(a) and i + 1 < len(args) and not args[i + 1].startswith('-') and literal(args[i + 1]):
                yield name, f'argument after {a}'
                continue
            if KNOWN_TOKEN.search(a):
                yield name, f'argument #{i + 1} (token-shaped value)'
        for key, val in (spec.get('env') or {}).items():
            if (CRED_ENV_NAME.search(key) and literal(val)) or KNOWN_TOKEN.search(str(val)):
                yield name, f'env {key}'
        for key, val in (spec.get('headers') or {}).items():
            if (CRED_NAME.search(key) and literal(re.sub(r'^(Bearer|Basic|token)\s+', '', str(val), flags=re.I))) or KNOWN_TOKEN.search(str(val)):
                yield name, f'header {key}'
        url = str(spec.get('url') or '')
        if re.search(r'://[^/@\s]+:[^/@\s]+@', url) or re.search(r'[?&][^=&]*(token|key|secret)[^=&]*=[^&${]', url, re.I):
            yield name, 'url (credential in the URL)'


def shadowed_plans_dirs(project):
    """[(worktree, shadowed plans dir)] for every worktree of the repository whose own plans dir is
    not used because the main checkout has one. Each worktree is resolved with bin/plans-dir.sh, the
    same rule the skills and the hook use. Read-only."""
    rc, out = project.git_flag('worktree', 'list', '--porcelain')
    if rc != 0:
        return []
    found, seen = [], set()
    for line in out.splitlines():
        if not line.startswith('worktree '):
            continue
        wt = line[len('worktree '):]
        if not os.path.isdir(wt):
            continue  # prunable: the directory is gone
        rc, text, _ = run(['bash', os.path.join(PLUGIN_ROOT, 'bin', 'plans-dir.sh'), wt])
        info = dict(l.split('=', 1) for l in text.splitlines() if '=' in l) if rc == 0 else {}
        shadowed = info.get('shadowed')
        if shadowed and shadowed != 'none' and real(shadowed) not in seen:
            seen.add(real(shadowed))
            found.append((wt, shadowed))
    if project.shadowed and real(project.shadowed) not in seen:
        found.insert(0, (project.root, project.shadowed))
    return found


def suggested_move(shadowed, plans):
    """The fix text for a shadowed plans dir: the mv commands for its folders. Never run by jaiminho."""
    try:
        names = sorted(n for n in os.listdir(shadowed) if os.path.isdir(os.path.join(shadowed, n)) and not n.startswith('.'))
    except OSError:
        names = []
    new = [n for n in names if not os.path.lexists(os.path.join(plans, n))]
    both = [n for n in names if n not in new]
    parts = []
    if new:
        cmds = [f'mv {tilde(os.path.join(shadowed, n))} {tilde(plans)}/' for n in new[:5]]
        parts.append('move the ticket folders you still need, by hand: ' + '; '.join(cmds) + (f' (and {len(new) - 5} more)' if len(new) > 5 else ''))
    if both:
        parts.append(f"merge by hand the folders that exist in both: {', '.join(both[:5])}" + (' …' if len(both) > 5 else ''))
    if not parts:
        parts.append(f'it holds no ticket folder; remove {tilde(shadowed)}/ by hand when you no longer need it')
    return '; '.join(parts) + ' (jaiminho never moves or deletes them)'


def check_project(rep, project, hook=False):
    if not project.is_repo:
        if not hook:
            rep.add('WARN', 'project.repo', f'{tilde(project.arg)} is not inside a git repository; project checks skipped', 'run the doctor from the project repository')
        return
    if not hook:
        if project.linked and not project.main_known:
            rep.add('WARN', 'project.repo', f'project {tilde(project.root)} is a linked worktree of a repository with a separate git dir; git records no path to its main checkout, '
                    'so this worktree keeps its own plans dir', f'set core.worktree of the shared git dir to the main checkout (git --git-dir=<git dir> config core.worktree <main checkout>) to share one plans dir')
        else:
            where = f' (linked worktree of {tilde(project.main)})' if project.linked else ''
            rep.add('OK', 'project.repo', f'project {tilde(project.root)}{where}')
    # Plans dir: one per repository, in the main checkout (rule in bin/plans-dir.sh).
    in_main = os.path.normpath(project.plans_checkout) == project.main
    if not project.plans_dir:
        if not hook:
            rep.add('FAIL', 'plans.dir', f'no plans dir: neither .ai_plans/ nor .ai_plan/ in the main checkout {tilde(project.main)}'
                    + (' or in this worktree' if project.linked else '') + ': project not onboarded', 'run /jaiminho:onboard')
            rep.add('FAIL', 'adapter.present', f'no adapter ({tilde(project.plans_path)}/PROJECT.md)', 'run /jaiminho:onboard')
        return
    pd = project.plans_dir
    # Shown relative to the current checkout when it holds the plans dir, else as a full path.
    shown = pd if os.path.normpath(project.plans_checkout) == project.root else tilde(project.plans_path)
    where = '' if not project.linked else (' (main checkout, shared by every worktree)' if in_main else ' (local to this worktree; the main checkout has none)')
    if project.legacy:
        if not hook:
            rep.add('INFO', 'plans.legacy', f'legacy plans dir {shown}/{where} in use (no .ai_plans/); it is kept as is and must be recorded as plans_dir: .ai_plan in the adapter', None)
    elif not hook:
        rep.add('OK', 'plans.dir', f'plans dir {shown}/{where}')
    if not hook:
        for wt, shadowed in shadowed_plans_dirs(project):
            rep.add('WARN', 'plans.shadowed', f'{tilde(shadowed)}/ (worktree {tilde(wt)}) is not used: the main checkout has {tilde(project.plans_path)}/, which serves every worktree',
                    suggested_move(shadowed, project.plans_path))
    # The same script, and therefore the same TRACKED text, that /jaiminho:onboard and /jaiminho:ticket use.
    rc, out, err = run(['bash', os.path.join(PLUGIN_ROOT, 'bin', 'exclude-plans-dir.sh'), '--check', project.plans_checkout, pd])
    line = (out or err).strip().splitlines()[0] if (out or err).strip() else f'no output (exit {rc})'
    head, _, rest = line.partition(': ')
    if rc == 3 and head == 'TRACKED':
        message, _, fix = rest.partition(' Fix: ')
        rep.add('FAIL', 'plans.ignored', message.strip(), fix.strip() or None)  # the script's text, unchanged
    elif rc == 0 and head == 'IGNORED':
        if not hook:
            rep.add('OK', 'plans.ignored', f'{shown}/ is ignored by git ({rest})')
    elif rc == 0 and head == 'NOT-IGNORED':
        message, _, fix = rest.partition(' Fix: ')
        rep.add('FAIL', 'plans.ignored', f'{shown}/ is not ignored by git; its files could be committed to the team repository',
                fix.replace(HOME, '~').strip() or None)
    elif not hook:
        rep.add('WARN', 'plans.ignored', f'exclude-plans-dir.sh --check: {line}', None)
    # Adapter.
    adapter = os.path.join(project.plans_path, 'PROJECT.md')
    if not os.path.isfile(adapter):
        rep.add('FAIL', 'adapter.present', f'no adapter at {shown}/PROJECT.md', 'run /jaiminho:onboard')
        return
    if not hook:
        rep.add('OK', 'adapter.present', f'adapter {shown}/PROJECT.md')
    lint = os.path.join(PLUGIN_ROOT, 'bin', 'adapter-lint.py')
    if not os.path.isfile(lint):
        if not hook:
            rep.add('WARN', 'adapter.lint', f'adapter lint not available ({tilde(lint)} missing); adapter not checked', None)
    else:
        rc, out, err = run([sys.executable, '-I', lint, adapter], timeout=20)
        if rc == 0:
            if not hook:
                rep.add('OK', 'adapter.lint', 'adapter lint clean')
        elif rc == 1:
            errors = [l.strip().replace(adapter, f'{shown}/PROJECT.md') for l in out.splitlines() if l.strip()]
            first = errors[:1] if hook else errors[:3]
            rep.add('FAIL', 'adapter.lint', f'adapter lint: {len(errors)} error(s): ' + ' | '.join(first) + (' | …' if len(errors) > len(first) else ''),
                    '/jaiminho:onboard' if hook else 'run /jaiminho:onboard to refresh the adapter, or fix the lines named above')
        else:
            if not hook:
                rep.add('WARN', 'adapter.lint', f'adapter lint did not run (exit {rc}): {(err or out).strip().splitlines()[0] if (err or out).strip() else "no output"}', None)
    # Adapter age.
    front = {}
    try:
        with open(adapter, encoding='utf-8', errors='replace') as fh:
            text = fh.read(8192)
        m = re.match(r'^---\s*\n(.*?)\n---', text, re.S)
        if m:
            for line in m.group(1).splitlines():
                if ':' in line:
                    k, v = line.split(':', 1)
                    front[k.strip()] = v.strip()
    except OSError:
        pass
    when, source = None, None
    for key in ('last_checked', 'onboarded'):
        try:
            when = datetime.date.fromisoformat(front.get(key, '')[:10])
            source = key
            break
        except ValueError:
            continue
    if when is None:
        when = datetime.date.fromtimestamp(os.stat(adapter).st_mtime)
        source = 'file date'
    age = (datetime.date.today() - when).days
    if age > STALE_DAYS:
        if not hook:
            rep.add('WARN', 'adapter.age', f'adapter last checked {age} days ago ({source} {when.isoformat()})', 'run /jaiminho:onboard to refresh the proven rows')
    elif not hook:
        rep.add('OK', 'adapter.age', f'adapter checked {age} day(s) ago ({source})')
    if front.get('plans_dir') and front.get('plans_dir').rstrip('/') != pd and not hook:
        rep.add('WARN', 'adapter.plans_dir', f"adapter says plans_dir: {front.get('plans_dir')}, but the repository uses {shown}/", 'run /jaiminho:onboard')


def check_project_credentials(rep, project):
    for f, _, problem in project.mcp_chain:
        if problem == 'unparsable' and real(os.path.dirname(f)) != real(project.root):
            rep.add('WARN', 'mcp.project-file', f'{tilde(f)} is not valid JSON; sessions here load that file too; its servers were not read', 'fix the JSON')
    if project.mcp_problem == 'unparsable':
        rep.add('WARN', 'mcp.project-file', '.mcp.json is not valid JSON; project servers not read', 'fix the JSON')
        return
    findings = list(plaintext_credentials(project.mcp_servers()))
    if not findings:
        if project.mcp_servers():
            rep.add('OK', 'mcp.plaintext-credential', 'project .mcp.json holds no plain-text credential')
        return
    rc, _ = project.git_flag('ls-files', '--error-unmatch', '.mcp.json')
    tracked = rc == 0
    rc, _ = project.git_flag('check-ignore', '-q', '.mcp.json')
    ignored = rc == 0
    state = 'tracked by git' if tracked else ('ignored by git' if ignored else 'not tracked and not ignored: one `git add .` away from a commit')
    by_server = {}
    for name, where in findings:
        by_server.setdefault(name, []).append(where)
    for name, wheres in by_server.items():
        args_exposed = any(w.startswith('argument') for w in wheres)
        rep.add('WARN', 'mcp.plaintext-credential',
                f"project .mcp.json server '{name}': plain-text credential in {', '.join(sorted(set(wheres)))} (.mcp.json is {state})"
                + ('; as an argument it is also visible in the process list' if args_exposed else ''),
                'move the value to ~/.config/jaiminho/secrets.env and use the plugin server, or reference it as ${VAR}; rotate it if the file was ever shared or committed')


def check_mcp_logs(rep, project):
    root = os.environ.get('JAIMINHO_MCP_LOG_DIR') or os.path.join(HOME, '.cache', 'claude-cli-nodejs')
    if not os.path.isdir(root):
        return
    key = re.sub(r'[^A-Za-z0-9]', '-', project.root)
    leaks = {}
    pat = re.compile(rb'--[A-Za-z0-9_-]*(token|secret|password|api-key|apikey)[A-Za-z0-9_-]*=(?!\*\*\*)(?!\$\{)(?!\[REDACTED)[^\s"\',\\\[]{8,}', re.I)
    try:
        dirs = [d for d in os.listdir(root) if d == key or d.startswith(key + '-')]
    except OSError:
        return
    for d in dirs:
        base = os.path.join(root, d)
        try:
            subs = [s for s in os.listdir(base) if s.startswith('mcp-logs-')]
        except OSError:
            continue
        for s in subs:
            sub = os.path.join(base, s)
            if not os.path.isdir(sub):
                continue
            try:
                files = os.listdir(sub)
            except OSError:
                continue
            for fn in files:
                fp = os.path.join(sub, fn)
                if not is_regular(fp):
                    continue
                try:
                    if os.path.getsize(fp) > 50 * 1024 * 1024:
                        continue
                    with open(fp, 'rb') as fh:
                        if pat.search(fh.read()):
                            leaks[s[len('mcp-logs-'):]] = leaks.get(s[len('mcp-logs-'):], 0) + 1
                except OSError:
                    continue
    for server, count in sorted(leaks.items()):
        rep.add('WARN', 'mcp.log-credential', f"{count} Claude Code MCP log file(s) of server '{server}' for this project hold a credential passed as an argument",
                f"rm -r {tilde(root)}/{key}*/mcp-logs-{server}; then stop passing the credential as an argument (the jaiminho-jira server does not)")


def check_server_logs(rep, project):
    """Project servers that write their own debug log: count credential-bearing lines, never print them."""
    pat = re.compile(rb'--[A-Za-z0-9_-]*(token|secret|password|api-key|apikey)[A-Za-z0-9_-]*=(?!\*\*\*)(?!\$\{)(?!\[REDACTED)[^\s"\',\\\[]{8,}', re.I)
    for name, spec in project.mcp_servers().items():
        for key, val in (spec.get('env') or {}).items():
            if not re.search(r'LOG.*(FILE|PATH)', key, re.I) or not isinstance(val, str) or not val.strip() or REF_ONLY.match(val.strip()):
                continue
            path = os.path.expanduser(val.strip())
            if not os.path.isabs(path):
                path = os.path.join(project.root, path)
            if not is_regular(path):
                continue  # missing, a directory, or a FIFO that would block the read
            try:
                with open(path, 'rb') as fh:
                    hits = len(pat.findall(fh.read(50 * 1024 * 1024)))
            except OSError:
                continue
            if hits:
                try:
                    mode = os.stat(path).st_mode & 0o777
                except OSError:
                    mode = 0
                exposure = f' (mode {mode:o}: readable by other local users)' if mode & 0o004 else ''
                rep.add('WARN', 'mcp.server-log-credential',
                        f"project server '{name}' writes a debug log ({key}={tilde(path)}){exposure}; {hits} line(s) in it hold a credential from its launch arguments",
                        f'delete {tilde(path)} and remove {key} (and DEBUG) from the server env; rotate the credential if the file was shared')


def check_repo(rep):
    """In-repository check: the shared bin files are identical in both plugins. The sibling plugin
    is this plugin's neighbour folder, the one place the doctor looks outside its own folder."""
    sibling = os.path.join(os.path.dirname(PLUGIN_ROOT), 'jaiminho-jira')
    manifest, _ = load_json(os.path.join(sibling, '.claude-plugin', 'plugin.json'))
    if not (isinstance(manifest, dict) and manifest.get('name') == 'jaiminho-jira'):
        rep.add('INFO', 'repo.wrapper-copies', f'no jaiminho-jira folder next to {tilde(PLUGIN_ROOT)}; copy check skipped')
        return
    for name in SHARED_BIN:
        a = os.path.join(PLUGIN_ROOT, 'bin', name)
        b = os.path.join(sibling, 'bin', name)
        try:
            ha = hashlib.sha256(open(a, 'rb').read()).hexdigest()
            hb = hashlib.sha256(open(b, 'rb').read()).hexdigest()
        except OSError as exc:
            rep.add('FAIL', 'repo.wrapper-copies', f'shared file missing: {tilde(exc.filename)}', f'restore plugins/*/bin/{name} from git')
            continue
        if ha == hb:
            rep.add('OK', 'repo.wrapper-copies', f'plugins/*/bin/{name} identical (sha256 {ha[:12]})')
        else:
            rep.add('FAIL', 'repo.wrapper-copies', f'plugins/jaiminho/bin/{name} and plugins/jaiminho-jira/bin/{name} differ',
                    f'cp plugins/jaiminho/bin/{name} plugins/jaiminho-jira/bin/{name} (or the reverse), keeping the intended edit')


# ---------------------------------------------------------------------------------------------

def main(argv):
    ap = argparse.ArgumentParser(prog='doctor.sh', description='jaiminho preflight checks (read-only).')
    ap.add_argument('project', nargs='?', default=os.getcwd())
    ap.add_argument('--profile', choices=['work', 'personal', 'both'])
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--hook', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('--in-session', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('--assume-installed', action='store_true',
                    help='preview the checks as if bin/install.sh had installed the plugins (read-only)')
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    if not os.path.isdir(args.project):
        print(f'doctor: {args.project}: not a directory', file=sys.stderr)
        return 2
    profiles = ['work', 'personal'] if args.profile == 'both' else [args.profile or current_profile()]
    if args.hook:
        profiles = [current_profile()]
    project = Project(args.project)
    rep = Report()
    if not args.hook:
        check_repo(rep)
    check_project(rep, project, hook=args.hook)
    if not args.hook and project.is_repo:
        check_project_credentials(rep, project)
        check_mcp_logs(rep, project)
        check_server_logs(rep, project)
    here = current_profile()
    resolved = {}
    for prof in profiles:
        servers = check_profile(rep, prof, project, hook=args.hook, loaded=(args.hook or args.in_session) and prof == here,
                                assume=args.assume_installed and not args.hook)
        # Names, scopes, states and defining files only: never a command, argument or env value.
        resolved[prof] = [{'label': s['label'], 'scope': s['scope'], 'name': s['name'], 'status': s['status'],
                           'capabilities': sorted(s['caps']), 'file': tilde(s['origin']) if s.get('origin') and s['scope'] == 'project' else None}
                          for s in servers or []]
    if not args.hook:
        check_secrets_mode(rep)

    if args.hook:
        fails = [c for c in rep.checks if c['level'] == 'FAIL' or c['id'] in HOOK_ALSO]
        if not fails:
            return 0
        lines = [f"jaiminho: {c['message']}" + (f" Fix: {c['fix']}." if c['fix'] else '') for c in fails]
        if len(lines) > 3:
            lines = lines[:2] + [f'jaiminho: {len(fails) - 2} more failing check(s); run /jaiminho:doctor']
        else:
            lines[-1] += ' Run /jaiminho:doctor for details.'
        text = '\n'.join(lines)
        print(json.dumps({'systemMessage': text,
                          'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': 'jaiminho preflight failed:\n' + text}}))
        return 0

    if args.json:
        summary = {lvl: sum(1 for c in rep.checks if c['level'] == lvl) for lvl in ('OK', 'WARN', 'FAIL', 'INFO')}
        print(json.dumps({'schema': 1, 'project': project.root, 'profiles': profiles, 'checks': rep.checks,
                          'mcp_servers': resolved, 'summary': summary, 'exit_code': rep.exit_code()}, indent=2))
    else:
        for c in rep.checks:
            prof = f"[{c['profile']}] " if c['profile'] else ''
            line = f"{c['level']:<4} {c['id']}: {prof}{c['message']}"
            if c['fix'] and c['level'] in ('WARN', 'FAIL', 'INFO'):
                line += f" -- fix: {c['fix']}"
            print(line)
    return rep.exit_code()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
