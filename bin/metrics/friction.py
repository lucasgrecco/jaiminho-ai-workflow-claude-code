#!/usr/bin/env python3
"""Workflow friction metrics from Claude Code session transcripts.

Measures, per project and per profile, how much the user had to steer workflow sessions, so the
effect of the jaiminho plugin can be compared with the baseline captured before it.

Usage:
  python3 -I bin/metrics/friction.py [--profile NAME=CONFIG_DIR ...] [--since YYYY-MM-DD]
         [--until YYYY-MM-DD[THH:MM]] [--exclude-cwd REGEX] [--exclude-session PREFIX ...]
         [--trigger strict|wide] [--json OUT.json] [--sessions]

Defaults: profiles work=~/.claude and personal=~/.claude_personal, every transcript on disk.
Output: a table on stdout; --json also writes the aggregates (no transcript text, no quotes, no
secrets, no paths). --sessions adds one aggregate row per session to the table (ids truncated).

Definitions (also written into the JSON):
  workflow session   a logical session with a human prompt that references .ai_plan/ or .ai_plans/
                     or says "siga o workflow" (old style), or that runs /jaiminho:workflow (new
                     style). Everything from the first such prompt to the end of the session counts.
  logical session    transcript files joined when they share a record uuid (resume and fork copy
                     history) or when one names the other in a continued-in record; every record
                     is counted once (de-duplicated by uuid, tool calls by tool_use id).
  human turn         a user record typed by the person: not meta, not a tool result, not a
                     sidechain, not a command output, interruption marker, task notification,
                     skill expansion or compaction summary; consecutive identical texts count once.
  tool calls         tool_use blocks in assistant records only (api-request-blob copies are
                     ignored), main transcript and subagent transcripts counted separately.
  interruption       a "[Request interrupted by user" marker.
  question tool      AskUserQuestion calls, main and subagents.
  permission denial  a tool result whose permissionDecision is reject or whose toolDenialKind is
                     set (user-rejected, automode-blocked, automode-unavailable), or that carries the
                     classic denial texts; split into user and classifier denials.
  MCP problem        a session where a deferred_tools_delta attachment lists failed or needs-auth
                     MCP servers, or a tool result says an mcp__ tool does not exist.
  verbosity complaint a human turn that matches a conservative regex (Portuguese and English) for
                     "too long / be brief / less text".
  unattended run     the stretch between two human turns: main tool calls in it, and minutes from
                     the human turn to the last assistant record before the next one.
"""
import argparse
import collections
import datetime
import glob
import json
import os
import re
import statistics
import sys

TOOL_VERSION = 1
HOME = os.path.expanduser('~')
OLD_TRIGGER = re.compile(r'\.ai_plans?/|siga o workflow', re.I)
# --trigger wide: the regex of the pre-plugin analysis (2026-11-06), kept to reproduce it.
WIDE_TRIGGER = re.compile(r'\.ai_plans?\b|siga o workflow|follow the workflow|seguir o workflow|seguindo o workflow', re.I)
NEW_TRIGGER = re.compile(r'<command-name>\s*/?jaiminho:workflow\s*</command-name>|^\s*/jaiminho:workflow\b', re.I)
VERBOSITY = re.compile(
    r'\bverbos[oa]s?\b|\bverbosity\b|\btext[aã]o\b|\bprolix|\bmenos texto\b|\bmais (curt[oa]|breve|direto|objetivo|sucinto|conciso)\b'
    r'|\bseja (mais )?(breve|direto|objetivo|sucinto|conciso)\b|\bmuito (longo|extenso|texto)\b|\bresposta(s)? (longa|enorme|gigante)'
    r'|\btoo (long|verbose|wordy)\b|\bbe (more )?(brief|concise|terse)\b|\bwall of text\b|\btl;?dr\b|\bless text\b|\bshorter (answer|reply|response)s?\b', re.I)
NOT_HUMAN_PREFIX = ('<local-command', '<task-notification', 'Caveat:', '<bash-stdout', '<bash-stderr', '[Request interrupted',
                    'Base directory for this skill', '<system-reminder')
DENY_TEXT = {
    'user': ("doesn't want to proceed with this tool use", "doesn't want to take this action", 'The user rejected'),
    'classifier': ('denied by the Claude Code auto mode classifier', 'classifier gave no verdict', 'auto mode classifier'),
}
MISSING_TOOL = re.compile(r'No such tool available: mcp__|Error: No such tool available.*mcp__|MCP server "?[^"\s]+"? (is )?not connected', re.I)
CAPS = {'browser': re.compile(r'playwright|puppeteer|chrome|browser', re.I), 'design': re.compile(r'figma', re.I),
        'tracker': re.compile(r'jira|atlassian', re.I)}


def text_of(content, with_results=False):
    if isinstance(content, str):
        return content
    out = []
    if isinstance(content, list):
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get('type') == 'text':
                out.append(b.get('text', ''))
            elif with_results and b.get('type') == 'tool_result':
                c = b.get('content')
                if isinstance(c, list):
                    c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict))
                out.append(str(c))
    return '\n'.join(out)


def is_human(r):
    if r.get('type') != 'user' or r.get('isMeta') or r.get('isCompactSummary') or r.get('isSidechain') or r.get('isVisibleInTranscriptOnly'):
        return False
    o = r.get('origin')
    if isinstance(o, dict) and o.get('kind') not in (None, 'human'):
        return False
    c = (r.get('message') or {}).get('content')
    if isinstance(c, list) and any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in c):
        return False
    t = text_of(c).strip()
    if not t or t.startswith(NOT_HUMAN_PREFIX):
        return False
    if 'This session is being continued from a previous conversation' in t[:300]:
        return False
    return True


def read_records(path):
    recs = []
    try:
        fh = open(path, encoding='utf-8', errors='replace')
    except OSError:
        return recs
    with fh:
        for line in fh:
            head = line[:300]
            if '"api-request-blob"' in head or '"api-request"' in head or '"api-request-shape"' in head:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get('type') not in ('api-request-blob', 'api-request', 'api-request-shape'):
                recs.append(r)
    return recs


def ts(r):
    t = r.get('timestamp')
    if not isinstance(t, str):
        return None
    try:
        return datetime.datetime.fromisoformat(t.replace('Z', '+00:00'))
    except ValueError:
        return None


def project_key(cwd):
    if not cwd:
        return 'unknown'
    cwd = cwd.split('/.claude/worktrees/')[0]
    base = os.path.basename(cwd.rstrip('/')) or cwd
    return re.sub(r'--.*$', '', base)


class DSU:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def tool_uses(recs):
    for r in recs:
        if r.get('type') != 'assistant':
            continue
        for b in (r.get('message') or {}).get('content') or []:
            if isinstance(b, dict) and b.get('type') == 'tool_use':
                yield r, b


def denials_and_problems(recs, seen_ids, out):
    """Count denials (deduplicated by tool_use_id) and MCP problems in a record list."""
    for r in recs:
        t = r.get('type')
        if t == 'attachment':
            a = r.get('attachment') or {}
            if a.get('type') == 'deferred_tools_delta':
                for key in ('failedMcpServers', 'needsAuthMcpServers'):
                    for name in a.get(key) or []:
                        n = name if isinstance(name, str) else str((name or {}).get('name', ''))
                        cap = next((c for c, p in CAPS.items() if p.search(n)), 'other')
                        out['mcp_problem_servers'][(key, cap)] += 1
            continue
        if t != 'user':
            continue
        content = (r.get('message') or {}).get('content')
        if not isinstance(content, list):
            continue
        for b in content:
            if not isinstance(b, dict) or b.get('type') != 'tool_result':
                continue
            tid = b.get('tool_use_id')
            if tid in seen_ids:
                continue
            seen_ids.add(tid)
            txt = text_of([b], with_results=True)[:600]
            pd = r.get('permissionDecision') if isinstance(r.get('permissionDecision'), dict) else {}
            kind = r.get('toolDenialKind')
            who = None
            if kind in ('user-rejected',) or (pd.get('decision') == 'reject' and str(pd.get('source', '')).startswith('user')):
                who = 'user'
            elif kind in ('automode-blocked', 'automode-unavailable') or (pd.get('decision') == 'reject' and pd.get('reasonType') == 'classifier'):
                who = 'classifier'
            elif pd.get('decision') == 'reject':
                who = 'other'
            else:
                for k, pats in DENY_TEXT.items():
                    if any(p in txt for p in pats):
                        who = k
                        break
            if who:
                out['denials'][who] += 1
            if b.get('is_error') and MISSING_TOOL.search(txt):
                out['missing_mcp_tool'] += 1


def analyze(profiles, since, until, exclude_cwd, exclude_sessions, old_trigger=OLD_TRIGGER):
    sessions = []
    for prof, cfg in profiles:
        root = os.path.join(cfg, 'projects')
        files = sorted(glob.glob(os.path.join(root, '*', '*.jsonl')))
        data = {}
        dsu = DSU()
        owner = {}
        continued = []
        for f in files:
            sid = os.path.basename(f)[:-6]
            if any(sid.startswith(x) for x in exclude_sessions):
                continue
            recs = read_records(f)
            if not recs:
                continue
            data[f] = recs
            dsu.find(f)
            for r in recs:
                u = r.get('uuid')
                if u:
                    if u in owner and owner[u] != f:
                        dsu.union(owner[u], f)
                    else:
                        owner.setdefault(u, f)
                if r.get('type') == 'continued-in' and r.get('continuedInSessionId'):
                    continued.append((f, r['continuedInSessionId']))
        by_sid = {os.path.basename(f)[:-6]: f for f in data}
        for f, other in continued:
            if other in by_sid:
                dsu.union(f, by_sid[other])
        groups = collections.defaultdict(list)
        for f in data:
            groups[dsu.find(f)].append(f)

        for _, fl in groups.items():
            seen, recs = set(), []
            for f in fl:
                for r in data[f]:
                    u = r.get('uuid')
                    key = u or (f, id(r))
                    if key in seen:
                        continue
                    seen.add(key)
                    recs.append(r)
            recs.sort(key=lambda r: (ts(r) or datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)))
            cwds = collections.Counter(r.get('cwd') for r in recs if r.get('cwd') and not r.get('isSidechain'))
            cwd = cwds.most_common(1)[0][0] if cwds else ''
            if exclude_cwd and exclude_cwd.search(cwd or ''):
                continue
            times = [t for t in (ts(r) for r in recs) if t]
            if not times:
                continue
            start = min(times)
            if since and start < since:
                continue
            if until and start >= until:
                continue
            hidx = [i for i, r in enumerate(recs) if is_human(r)]
            style, trig = None, None
            for i in hidx:
                t = text_of((recs[i].get('message') or {}).get('content'))
                if NEW_TRIGGER.search(t):
                    style, trig = 'new', i
                    break
                if old_trigger.search(t):
                    style, trig = 'old', i
                    break
            if trig is None:
                continue
            seg = recs[trig:]
            seg_start = ts(seg[0]) or start
            # Human turns, deduplicated when consecutive and identical.
            humans, last_text = [], None
            for r in seg:
                if is_human(r):
                    t = text_of((r.get('message') or {}).get('content')).strip()
                    if t == last_text:
                        continue
                    humans.append(r)
                    last_text = t
            # Main tool calls, deduplicated by id; sidechain records count as subagent work.
            main_ids, side_ids = set(), set()
            ask = 0
            for r, b in tool_uses(seg):
                bid = b.get('id') or id(b)
                target = side_ids if r.get('isSidechain') else main_ids
                if bid in main_ids or bid in side_ids:
                    continue
                target.add(bid)
                if b.get('name') == 'AskUserQuestion':
                    ask += 1
            out = {'denials': collections.Counter(), 'mcp_problem_servers': collections.Counter(), 'missing_mcp_tool': 0}
            seen_results = set()
            denials_and_problems(seg, seen_results, out)
            # Subagent transcripts of every file in the logical session, started within the segment.
            sub_files = set()
            for f in fl:
                sid = os.path.basename(f)[:-6]
                sub_files.update(glob.glob(os.path.join(os.path.dirname(f), sid, '**', '*.jsonl'), recursive=True))
            nsub = 0
            for sf in sorted(sub_files):
                srecs = read_records(sf)
                st = [t for t in (ts(r) for r in srecs) if t]
                if not st or min(st) < seg_start:
                    continue
                nsub += 1
                for r, b in tool_uses(srecs):
                    bid = b.get('id') or id(b)
                    if bid in main_ids or bid in side_ids:
                        continue
                    side_ids.add(bid)
                    if b.get('name') == 'AskUserQuestion':
                        ask += 1
                denials_and_problems(srecs, seen_results, out)
            interrupts = sum(1 for r in seg if r.get('type') == 'user' and '[Request interrupted by user' in text_of((r.get('message') or {}).get('content')))
            verbosity = sum(1 for r in humans if VERBOSITY.search(text_of((r.get('message') or {}).get('content'))))
            # Unattended runs.
            hpos = [i for i, r in enumerate(seg) if is_human(r)]
            runs = []
            for k, i in enumerate(hpos):
                j_end = hpos[k + 1] if k + 1 < len(hpos) else len(seg)
                calls = 0
                last_asst = None
                for r in seg[i:j_end]:
                    if r.get('type') == 'assistant' and not r.get('isSidechain'):
                        calls += sum(1 for b in (r.get('message') or {}).get('content') or [] if isinstance(b, dict) and b.get('type') == 'tool_use')
                        last_asst = ts(r) or last_asst
                t0 = ts(seg[i])
                minutes = ((last_asst - t0).total_seconds() / 60) if (t0 and last_asst and last_asst > t0) else 0.0
                runs.append((calls, minutes))
            sessions.append({
                'profile': prof, 'project': project_key(cwd), 'style': style, 'start': seg_start.isoformat(),
                'sid': os.path.basename(sorted(fl, key=lambda f: min((ts(r) for r in data[f] if ts(r)), default=start))[0])[:8],
                'files': len(fl), 'subagent_files': nsub,
                'human_turns': len(humans), 'tools_main': len(main_ids), 'tools_sub': len(side_ids),
                'interruptions': interrupts, 'question_tool': ask,
                'denials_user': out['denials']['user'], 'denials_classifier': out['denials']['classifier'], 'denials_other': out['denials']['other'],
                'mcp_problem': bool(out['mcp_problem_servers']) or out['missing_mcp_tool'] > 0,
                'mcp_problem_detail': {f'{k}:{c}': n for (k, c), n in sorted(out['mcp_problem_servers'].items())},
                'missing_mcp_tool_results': out['missing_mcp_tool'],
                'verbosity_complaints': verbosity,
                'longest_run_tools': max((c for c, _ in runs), default=0),
                'longest_run_minutes': round(max((m for _, m in runs), default=0.0), 1),
            })
    return sessions


def aggregate(rows):
    n = len(rows)
    if not n:
        return None
    H = sum(r['human_turns'] for r in rows)
    TM = sum(r['tools_main'] for r in rows)
    TA = TM + sum(r['tools_sub'] for r in rows)
    return {
        'sessions': n,
        'sessions_old_style': sum(1 for r in rows if r['style'] == 'old'),
        'sessions_new_style': sum(1 for r in rows if r['style'] == 'new'),
        'first_session': min(r['start'] for r in rows)[:10], 'last_session': max(r['start'] for r in rows)[:10],
        'human_turns': H, 'human_turns_per_session_mean': round(H / n, 1),
        'human_turns_per_session_median': statistics.median([r['human_turns'] for r in rows]),
        'tool_calls_main': TM, 'tool_calls_all': TA,
        'human_turns_per_100_main_tool_calls': round(100 * H / TM, 1) if TM else None,
        'human_turns_per_100_tool_calls_incl_subagents': round(100 * H / TA, 2) if TA else None,
        'interruptions': sum(r['interruptions'] for r in rows),
        'question_tool_calls': sum(r['question_tool'] for r in rows),
        'permission_denials_user': sum(r['denials_user'] for r in rows),
        'permission_denials_classifier': sum(r['denials_classifier'] for r in rows),
        'permission_denials_other': sum(r['denials_other'] for r in rows),
        'sessions_with_mcp_problem': sum(1 for r in rows if r['mcp_problem']),
        'verbosity_complaints': sum(r['verbosity_complaints'] for r in rows),
        'longest_unattended_run_tool_calls_max': max(r['longest_run_tools'] for r in rows),
        'longest_unattended_run_tool_calls_median': statistics.median([r['longest_run_tools'] for r in rows]),
        'longest_unattended_run_minutes_max': max(r['longest_run_minutes'] for r in rows),
        'longest_unattended_run_minutes_median': statistics.median([r['longest_run_minutes'] for r in rows]),
    }


def parse_when(s, end=False):
    if not s:
        return None
    dt = datetime.datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.astimezone()  # local time
    if end and len(s) == 10:
        dt += datetime.timedelta(days=1)
    return dt


def main(argv):
    ap = argparse.ArgumentParser(description='Workflow friction metrics from Claude Code transcripts (aggregates only).')
    ap.add_argument('--profile', action='append', metavar='NAME=DIR', help='profile name and config dir (repeatable)')
    ap.add_argument('--since', help='first session start date, YYYY-MM-DD (local time)')
    ap.add_argument('--until', help='sessions starting before this, YYYY-MM-DD (inclusive day) or YYYY-MM-DDTHH:MM')
    ap.add_argument('--exclude-cwd', default=r'/jobs/|/tmp/|/scratch|/\.cache/', help='regex; sessions whose working directory matches are skipped')
    ap.add_argument('--exclude-session', action='append', default=[], metavar='PREFIX', help='session id prefix to skip (repeatable)')
    ap.add_argument('--trigger', choices=('strict', 'wide'), default='strict',
                    help='old-style trigger: strict (default; .ai_plan/ .ai_plans/ "siga o workflow") or wide (the pre-plugin analysis regex)')
    ap.add_argument('--json', metavar='OUT', help='write the aggregates to this JSON file')
    ap.add_argument('--sessions', action='store_true', help='also print one row per session')
    args = ap.parse_args(argv)
    profiles = []
    for p in args.profile or [f'work={HOME}/.claude', f'personal={HOME}/.claude_personal']:
        name, _, d = p.partition('=')
        profiles.append((name, os.path.expanduser(d)))
    since, until = parse_when(args.since), parse_when(args.until, end=True)
    rows = analyze(profiles, since, until, re.compile(args.exclude_cwd) if args.exclude_cwd else None, args.exclude_session,
                   WIDE_TRIGGER if args.trigger == 'wide' else OLD_TRIGGER)

    groups = collections.defaultdict(list)
    for r in rows:
        groups[(r['project'], r['profile'])].append(r)
        groups[(r['project'], 'all')].append(r)
        groups[('ALL', r['profile'])].append(r)
        groups[('ALL', 'all')].append(r)
    table = []
    hdr = f"{'project':<22} {'profile':<8} {'sess':>4} {'H/sess':>6} {'H/100t':>6} {'H/100all':>8} {'int':>3} {'ask':>3} {'denU':>4} {'denC':>4} {'mcpP':>4} {'verb':>4} {'run.t':>5} {'run.min':>7}"
    print(hdr)
    for key in sorted(groups, key=lambda k: (k[0] == 'ALL', k[0], k[1] != 'all', k[1])):
        a = aggregate(groups[key])
        table.append({'project': key[0], 'profile': key[1], **a})
        print(f"{key[0][:22]:<22} {key[1]:<8} {a['sessions']:>4} {a['human_turns_per_session_mean']:>6} {str(a['human_turns_per_100_main_tool_calls']):>6} "
              f"{str(a['human_turns_per_100_tool_calls_incl_subagents']):>8} {a['interruptions']:>3} {a['question_tool_calls']:>3} {a['permission_denials_user']:>4} "
              f"{a['permission_denials_classifier']:>4} {a['sessions_with_mcp_problem']:>4} {a['verbosity_complaints']:>4} {a['longest_unattended_run_tool_calls_max']:>5} {a['longest_unattended_run_minutes_max']:>7}")
    if args.sessions:
        print()
        for r in sorted(rows, key=lambda r: (r['project'], r['start'])):
            print(f"  {r['project'][:18]:<18} {r['profile'][:4]} {r['sid']} {r['start'][:10]} {r['style']} files={r['files']} H={r['human_turns']} tools={r['tools_main']}+{r['tools_sub']} "
                  f"int={r['interruptions']} ask={r['question_tool']} den={r['denials_user']}/{r['denials_classifier']} mcp={int(r['mcp_problem'])} verb={r['verbosity_complaints']} run={r['longest_run_tools']}t/{r['longest_run_minutes']}m")
    if args.json:
        doc = {
            'schema': 1, 'tool': 'jaiminho bin/metrics/friction.py', 'tool_version': TOOL_VERSION,
            'generated_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
            'window': {'since': args.since, 'until': args.until},
            'filters': {'profiles': [p for p, _ in profiles], 'trigger': args.trigger, 'exclude_cwd': args.exclude_cwd,
                        'excluded_session_prefixes': len(args.exclude_session)},
            'definitions': __doc__.split('Definitions (also written into the JSON):')[1].strip(),
            'columns': {'H/sess': 'human_turns_per_session_mean', 'H/100t': 'human_turns_per_100_main_tool_calls',
                        'H/100all': 'human_turns_per_100_tool_calls_incl_subagents', 'int': 'interruptions', 'ask': 'question_tool_calls',
                        'denU/denC': 'permission_denials_user / _classifier', 'mcpP': 'sessions_with_mcp_problem', 'verb': 'verbosity_complaints',
                        'run.t / run.min': 'longest_unattended_run_tool_calls_max / _minutes_max'},
            'groups': table,
            'sessions': [{**{k: v for k, v in r.items() if k not in ('sid', 'start')}, 'date': r['start'][:10]}
                         for r in sorted(rows, key=lambda r: r['start'])],
        }
        with open(args.json, 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, indent=2)
            fh.write('\n')
        print(f'\nwrote {args.json}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
