#!/usr/bin/env bash
# jaiminho installer.
#
# Usage: bin/install.sh [--profile work|personal|both] [--no-output-style] [--dry-run] [--uninstall]
#                       [--allow-skill-permission]
#
# Install (default: both profiles):
#   - adds this repository as the local marketplace "jaiminho-ai-workflow" (Claude Code then reads
#     the plugins live from this path: do not move or delete the repository);
#   - installs jaiminho in every selected profile, and jaiminho-jira in the personal profile only;
#   - sets "outputStyle": "Concise" in the profile's user settings.json, after a timestamped backup,
#     and records the previous value so --uninstall restores it (skip with --no-output-style);
#   - creates the secrets file from secrets.env.example with mode 600 when it is absent (never
#     overwrites it);
#   - prints every file it changed.
# It writes no permission rule unless you pass --allow-skill-permission (optional): that adds
# "Skill(jaiminho:*)" to permissions.allow, which lets the model start jaiminho skills by itself in
# the default permission mode. Typed slash commands (/jaiminho:workflow ...) work without it.
#
# Re-running is safe: steps already done are skipped. --dry-run prints the plan and changes nothing:
# its `claude plugin validate` runs against a throwaway config dir, so no profile file is touched.
# --uninstall removes the plugins and the marketplace, restores outputStyle (and removes the
# permission rule) as recorded at install time, deletes the plugin cache, and keeps the secrets file.
# A settings.json that is a symbolic link stays a link: the target file is written in place.
#
# Profiles: work = ~/.claude, personal = ~/.claude_personal. Override with JAIMINHO_PROFILE_WORK_DIR
# and JAIMINHO_PROFILE_PERSONAL_DIR (the tests point them at throwaway directories). The secrets file
# is ${JAIMINHO_SECRETS_FILE:-~/.config/jaiminho/secrets.env}.

set -u
set -o pipefail

MK="jaiminho-ai-workflow"
STATE_NAME="jaiminho-install-state.json"
src="${BASH_SOURCE[0]}"
while [ -L "$src" ]; do d="$(cd "$(dirname "$src")" && pwd)"; src="$(readlink "$src")"; case "$src" in /*) ;; *) src="$d/$src" ;; esac; done
REPO="$(cd "$(dirname "$src")/.." && pwd)"

profile="both"; style=1; dry=0; uninstall=0; perm=0
while [ $# -gt 0 ]; do
  case "$1" in
    --profile) profile="${2:-}"; shift ;;
    --profile=*) profile="${1#--profile=}" ;;
    --no-output-style) style=0 ;;
    --dry-run) dry=1 ;;
    --uninstall) uninstall=1 ;;
    --allow-skill-permission) perm=1 ;;
    -h|--help) sed -n '2,/^$/p' "$src" | sed -n '/^#/p' | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "install.sh: unknown argument: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done
case "$profile" in work) profiles=(work) ;; personal) profiles=(personal) ;; both) profiles=(work personal) ;;
  *) echo "install.sh: --profile must be work, personal or both" >&2; exit 2 ;; esac

command -v python3 >/dev/null 2>&1 || { echo "install.sh: python3 is required" >&2; exit 1; }
command -v claude >/dev/null 2>&1 || { echo "install.sh: the claude CLI is not on PATH" >&2; exit 1; }

read -r -d '' PY <<'PYEOF'
import hashlib, json, os, shutil, sys, tempfile

def load(path):
    """(data, exists). Exit 3 on an unparsable file: never write over something we cannot read."""
    if not os.path.exists(path):
        return {}, False
    try:
        with open(path, encoding='utf-8') as fh:
            text = fh.read()
        data = json.loads(text) if text.strip() else {}
    except (OSError, ValueError) as exc:
        print(f'ERROR {path} is not valid JSON ({type(exc).__name__}); nothing was changed in it', file=sys.stderr)
        sys.exit(3)
    if not isinstance(data, dict):
        print(f'ERROR {path} is not a JSON object; nothing was changed in it', file=sys.stderr)
        sys.exit(3)
    return data, True

def save(path, data, like=None):
    """Atomic write, 2-space JSON like Claude Code writes, original mode kept.

    A symbolic link is followed: the file it points at is replaced, the link itself stays."""
    path = os.path.realpath(path)
    mode = os.stat(path).st_mode & 0o7777 if os.path.exists(path) else 0o600
    trailing = True
    if like and os.path.exists(like):
        with open(like, 'rb') as fh:
            raw = fh.read()
        trailing = raw.endswith(b'\n')
    text = json.dumps(data, indent=2, ensure_ascii=False) + ('\n' if trailing else '')
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or '.', prefix='.jaiminho-')
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(tmp, mode)
    os.replace(tmp, path)

def snap(out, root, *extra):
    files = {}
    for dp, dn, fn in os.walk(root):
        if os.path.abspath(dp) == os.path.abspath(root):
            dn[:] = [d for d in dn if d not in ('projects', 'jobs', 'file-history', 'shell-snapshots', 'session-env', 'todos', 'debug', 'paste-cache')]
        for f in fn:
            p = os.path.join(dp, f)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            files[p] = [st.st_size, st.st_mtime_ns]
    for p in extra:
        if os.path.exists(p):
            st = os.lstat(p)
            files[p] = [st.st_size, st.st_mtime_ns]
    with open(out, 'w') as fh:
        json.dump(files, fh)

def diff(before, after):
    a = json.load(open(before)); b = json.load(open(after))
    home = os.path.expanduser('~')
    t = lambda p: '~' + p[len(home):] if p.startswith(home + os.sep) else p
    import re
    lines, groups = [], {}
    for p in sorted(set(a) | set(b)):
        kind = 'created' if p not in a else ('deleted' if p not in b else ('modified' if a[p] != b[p] else None))
        if not kind:
            continue
        m = re.match(r'^(.*/plugins/cache/[^/]+/[^/]+/[^/]+/)', p)
        if m:  # one line per plugin cache copy
            key = (kind, m.group(1)); groups[key] = groups.get(key, 0) + 1
            if groups[key] == 1: lines.append(key)
            continue
        lines.append(f'  {kind:<9} {t(p)}')
    out = [f'  {k[0]:<9} {t(k[1])} ({groups[k]} files)' if isinstance(k, tuple) else k for k in lines]
    print('\n'.join(out) if out else '  (no file changed)')

def has_marketplace(cfg, mk, repo):
    km, _ = load(os.path.join(cfg, 'plugins', 'known_marketplaces.json'))
    st, _ = load(os.path.join(cfg, 'settings.json'))
    loc = (km.get(mk) or {}).get('installLocation')
    declared = (((st.get('extraKnownMarketplaces') or {}).get(mk) or {}).get('source') or {}).get('path')
    ok = loc and os.path.realpath(loc) == os.path.realpath(repo) and declared and os.path.realpath(declared) == os.path.realpath(repo)
    sys.exit(0 if ok else 1)

def has_plugin(cfg, pid, mode='enabled'):
    ip, _ = load(os.path.join(cfg, 'plugins', 'installed_plugins.json'))
    st, _ = load(os.path.join(cfg, 'settings.json'))
    inst = bool((ip.get('plugins') or {}).get(pid))
    en = (st.get('enabledPlugins') or {}).get(pid)
    ok = (inst and en is True) if mode == 'enabled' else (inst or en is not None)
    sys.exit(0 if ok else 1)

def record(cfg, ts, dry):
    """Before the first install in this profile: back up settings.json and note what existed."""
    sp = os.path.join(cfg, 'settings.json'); state_p = os.path.join(cfg, sys.argv[-1])
    if os.path.exists(state_p):
        load(state_p); print('  install record exists: kept (first-install values are preserved)'); return
    data, exists = load(sp)
    state = {'schema': 1, 'settings_existed': exists,
             'keys_before': sorted(k for k in ('enabledPlugins', 'extraKnownMarketplaces', 'permissions', 'outputStyle') if k in data),
             'files_before': {f: os.path.exists(os.path.join(cfg, 'plugins', f)) for f in ('installed_plugins.json', 'known_marketplaces.json')},
             'outputStyle': None, 'permissions_added': [], 'backup': None}
    if exists:
        bk = sp + '.jaiminho-backup-' + ts
        state['backup'] = os.path.basename(bk)
        state['backup_sha256'] = hashlib.sha256(open(sp, 'rb').read()).hexdigest()
        if not dry:
            shutil.copy2(sp, bk)
        print(f'  backup of settings.json -> {os.path.basename(bk)}')
    if not dry:
        save(state_p, state)
    print('  install record written: ' + os.path.basename(state_p))

def set_style(cfg, value, dry):
    sp = os.path.join(cfg, 'settings.json'); state_p = os.path.join(cfg, sys.argv[-1])
    data, _ = load(sp); state, sexists = load(state_p)
    if not sexists and not dry:
        print('ERROR no install record; refusing to change outputStyle', file=sys.stderr); sys.exit(3)
    if state.get('outputStyle') is None:
        state['outputStyle'] = {'present': 'outputStyle' in data, 'value': data.get('outputStyle')}
        print(f"  previous outputStyle recorded: {json.dumps(data['outputStyle']) if 'outputStyle' in data else '(absent)'}")
        if not dry: save(state_p, state)
    if data.get('outputStyle') == value:
        print(f'  outputStyle already {json.dumps(value)}: unchanged')
    else:
        data['outputStyle'] = value
        print(f'  outputStyle -> {json.dumps(value)}')
        if not dry: save(sp, data, like=sp)

def add_perm(cfg, rule, dry):
    sp = os.path.join(cfg, 'settings.json'); state_p = os.path.join(cfg, sys.argv[-1])
    data, _ = load(sp); state, _ = load(state_p)
    perms = data.setdefault('permissions', {})
    allow = perms.setdefault('allow', [])
    if rule in allow:
        print(f'  permission rule {rule} already present: unchanged')
    else:
        allow.append(rule)
        state.setdefault('permissions_added', []).append(rule)
        print(f'  permission rule added: {rule}')
        if not dry: save(sp, data, like=sp); save(state_p, state)

def restore(cfg, mk, dry):
    sp = os.path.join(cfg, 'settings.json'); state_p = os.path.join(cfg, sys.argv[-1])
    state, sexists = load(state_p)
    data, exists = load(sp)
    if not sexists:
        print('  no install record: outputStyle and permissions left as they are')
    else:
        st = state.get('outputStyle')
        if st is not None:
            if data.get('outputStyle') != 'Concise':
                print(f"  outputStyle is now {json.dumps(data.get('outputStyle'))}, not the installed \"Concise\": left as is")
            elif st.get('present'):
                data['outputStyle'] = st.get('value'); print(f"  outputStyle restored to {json.dumps(st.get('value'))}")
            else:
                data.pop('outputStyle', None); print('  outputStyle removed (it was absent before install)')
        for rule in state.get('permissions_added') or []:
            allow = (data.get('permissions') or {}).get('allow') or []
            if rule in allow:
                allow.remove(rule); print(f'  permission rule removed: {rule}')
            if not allow and 'allow' in (data.get('permissions') or {}) and 'permissions' not in state.get('keys_before', []):
                data['permissions'].pop('allow')
            if data.get('permissions') == {} and 'permissions' not in state.get('keys_before', []):
                data.pop('permissions')
        for key in ('enabledPlugins', 'extraKnownMarketplaces'):
            if data.get(key) == {} and key not in state.get('keys_before', []):
                data.pop(key); print(f'  removed empty {key} (absent before install)')
        bk = os.path.join(cfg, state['backup']) if state.get('backup') else None
        if bk and os.path.exists(bk):
            before, _ = load(bk)
            if before == data:
                if not dry:
                    shutil.copyfile(bk, os.path.realpath(sp))  # through a link, into its target
                    os.remove(bk)
                print(f'  settings.json equals the pre-install backup: restored byte for byte from {state["backup"]}, backup removed')
            else:
                if not dry: save(sp, data, like=sp)
                print(f'  settings.json has changes made after install: kept them; backup kept at {state["backup"]}')
        elif not state.get('settings_existed') and data == {}:
            if not dry and os.path.exists(sp) and not os.path.islink(sp): os.remove(sp)
            print('  settings.json removed (it did not exist before install)')
        elif not dry and exists:
            save(sp, data, like=sp)
        for f, existed in (state.get('files_before') or {}).items():
            fp = os.path.join(cfg, 'plugins', f)
            if not existed and os.path.exists(fp):
                d, _ = load(fp)
                empty = (d == {}) or (f == 'installed_plugins.json' and not d.get('plugins'))
                if empty:
                    if not dry: os.remove(fp)
                    print(f'  removed plugins/{f} (created by install, now empty)')
        if not dry: os.remove(state_p)
        print('  install record removed')
    cache = os.path.join(cfg, 'plugins', 'cache', mk)
    if os.path.isdir(cache):
        if not dry: shutil.rmtree(cache)
        print(f'  removed plugin cache plugins/cache/{mk}/')

def relink(cfg, target, dry):
    """Claude Code rewrites settings.json by replacing the file. When it was a link before, copy the
    new content into the link's target and put the link back."""
    sp = os.path.join(cfg, 'settings.json')
    if not target or os.path.islink(sp) or not os.path.exists(sp):
        return
    if dry:
        print(f'  would: restore settings.json as a link to {target}'); return
    shutil.copyfile(sp, target)
    tmp = sp + '.jaiminho-link'
    if os.path.lexists(tmp): os.remove(tmp)
    os.symlink(target, tmp)
    os.replace(tmp, sp)
    print(f'  settings.json was replaced by the claude CLI: content copied into {target}, link restored')

cmd = sys.argv[1]; a = sys.argv[2:]
if cmd == 'relink': relink(a[0], a[1], a[2] == '1')
elif cmd == 'snap': snap(*a)
elif cmd == 'diff': diff(*a)
elif cmd == 'has-marketplace': has_marketplace(*a)
elif cmd == 'has-plugin': has_plugin(*a)
elif cmd == 'record': record(a[0], a[1], a[2] == '1')
elif cmd == 'style': set_style(a[0], a[1], a[2] == '1')
elif cmd == 'perm': add_perm(a[0], a[1], a[2] == '1')
elif cmd == 'restore': restore(a[0], a[1], a[2] == '1')
PYEOF

py() { python3 -I -c "$PY" "$@"; }
pyx() {  # a state-changing helper step; in a dry run its lines read "would: ..."
  if [ "$dry" = 1 ]; then py "$@" | sed 's/^  /  would: /'; else py "$@"; fi
}
STRIP=(-u CLAUDECODE -u CLAUDE_CODE_SESSION_ID -u CLAUDE_CODE_CHILD_SESSION -u CLAUDE_CODE_MESSAGING_SOCKET
       -u CLAUDE_CODE_MESSAGING_TOKEN -u CLAUDE_JOB_DIR -u CLAUDE_CODE_AGENT -u CLAUDE_PID -u CLAUDE_EFFORT
       -u CLAUDE_CODE_MAX_OUTPUT_TOKENS -u CLAUDE_CODE_SESSION_ATTENDED -u CLAUDE_CODE_ENTRYPOINT
       -u CLAUDE_CODE_EXECPATH -u CLAUDE_CODE_HOST_SHORT_TEMP_DIRS -u CLAUDE_CONFIG_DIR)

cfg_of() {
  if [ "$1" = work ]; then echo "${JAIMINHO_PROFILE_WORK_DIR:-$HOME/.claude}"; else echo "${JAIMINHO_PROFILE_PERSONAL_DIR:-$HOME/.claude_personal}"; fi
}
gconf_of() {  # the profile's .claude.json, which the claude CLI may also touch
  if [ "$(cd "$1" 2>/dev/null && pwd -P)" = "$(cd "$HOME/.claude" 2>/dev/null && pwd -P)" ]; then echo "$HOME/.claude.json"; else echo "$1/.claude.json"; fi
}
cc() {  # run the claude CLI against one profile
  local cfg="$1"; shift
  if [ "$(cd "$cfg" 2>/dev/null && pwd -P)" = "$(cd "$HOME/.claude" 2>/dev/null && pwd -P)" ]; then
    env "${STRIP[@]}" claude "$@"
  else
    env "${STRIP[@]}" CLAUDE_CONFIG_DIR="$cfg" claude "$@"
  fi
}
step() { if [ "$dry" = 1 ]; then echo "  would run: claude $*"; else echo "  claude $*"; fi; }

secrets="${JAIMINHO_SECRETS_FILE:-$HOME/.config/jaiminho/secrets.env}"
ts="$(date +%Y%m%d-%H%M%S)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
rc=0
# settings_link CFG: the target of CFG/settings.json when it is a symbolic link, else nothing.
settings_link() { if [ -L "$1/settings.json" ]; then python3 -I -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$1/settings.json"; fi; }

if [ "$uninstall" = 0 ]; then
  for f in with-secrets setup-stub.cjs; do
    a="$REPO/plugins/jaiminho/bin/$f"; b="$REPO/plugins/jaiminho-jira/bin/$f"
    if ! cmp -s "$a" "$b"; then
      echo "install.sh: plugins/jaiminho/bin/$f and plugins/jaiminho-jira/bin/$f differ (or one is missing); make them identical first" >&2
      exit 1
    fi
  done
  # Validate against a throwaway config dir: a claude CLI call against a real profile rewrites
  # files there (the work profile's org policy refresh), and a dry run must change nothing.
  vcfg="$tmp/validate-config"; mkdir -p "$vcfg"
  if ! out="$(env "${STRIP[@]}" CLAUDE_CONFIG_DIR="$vcfg" claude plugin validate "$REPO" 2>&1)"; then
    echo "install.sh: claude plugin validate failed for $REPO:" >&2; echo "$out" >&2; exit 1
  fi
fi

[ "$dry" = 1 ] && echo "DRY RUN: nothing is changed."
for p in "${profiles[@]}"; do
  cfg="$(cfg_of "$p")"
  echo "== $p profile ($cfg)"
  if [ ! -d "$cfg" ]; then
    if [ "$uninstall" = 1 ]; then echo "  config dir does not exist: nothing to uninstall"; continue; fi
    echo "  config dir does not exist; it will be created by the claude CLI"
    [ "$dry" = 1 ] || mkdir -p "$cfg"
  fi
  gconf="$(gconf_of "$cfg")"
  link="$(settings_link "$cfg")"
  [ -n "$link" ] && echo "  settings.json is a link to $link: writes go to that file, the link stays"
  py snap "$tmp/before-$p.json" "$cfg" "$gconf" ${link:+"$link"}

  if [ "$uninstall" = 0 ]; then
    pyx record "$cfg" "$ts" "$dry" "$STATE_NAME" || { echo "  aborted for this profile: settings.json could not be read" >&2; rc=1; continue; }
    if py has-marketplace "$cfg" "$MK" "$REPO"; then
      echo "  marketplace $MK already added from $REPO"
    else
      step plugin marketplace add "$REPO"
      [ "$dry" = 1 ] || cc "$cfg" plugin marketplace add "$REPO" | sed 's/^/    /' || rc=1
      [ "$dry" = 1 ] || py relink "$cfg" "$link" "$dry"
    fi
    plugins=(jaiminho); [ "$p" = personal ] && plugins+=(jaiminho-jira)
    for pl in "${plugins[@]}"; do
      if py has-plugin "$cfg" "$pl@$MK"; then
        echo "  $pl@$MK already installed and enabled"
      else
        step plugin install "$pl@$MK" --scope user
        [ "$dry" = 1 ] || cc "$cfg" plugin install "$pl@$MK" --scope user | sed 's/^/    /' || rc=1
        [ "$dry" = 1 ] || py relink "$cfg" "$link" "$dry"
      fi
    done
    if [ "$style" = 1 ]; then
      pyx style "$cfg" Concise "$dry" "$STATE_NAME" || rc=1
    else
      echo "  outputStyle not touched (--no-output-style)"
    fi
    if [ "$perm" = 1 ]; then
      pyx perm "$cfg" 'Skill(jaiminho:*)' "$dry" "$STATE_NAME" || rc=1
    fi
  else
    for pl in jaiminho-jira jaiminho; do
      if py has-plugin "$cfg" "$pl@$MK" any; then
        step plugin uninstall "$pl@$MK"
        [ "$dry" = 1 ] || cc "$cfg" plugin uninstall "$pl@$MK" | sed 's/^/    /' || rc=1
        [ "$dry" = 1 ] || py relink "$cfg" "$link" "$dry"
      fi
    done
    if [ -f "$cfg/plugins/known_marketplaces.json" ] && grep -q "\"$MK\"" "$cfg/plugins/known_marketplaces.json"; then
      step plugin marketplace remove "$MK"
      [ "$dry" = 1 ] || cc "$cfg" plugin marketplace remove "$MK" | sed 's/^/    /' || rc=1
      [ "$dry" = 1 ] || py relink "$cfg" "$link" "$dry"
    fi
    pyx restore "$cfg" "$MK" "$dry" "$STATE_NAME" || rc=1
  fi

  py snap "$tmp/after-$p.json" "$cfg" "$gconf" ${link:+"$link"}
  echo "  files changed in the $p profile:"
  py diff "$tmp/before-$p.json" "$tmp/after-$p.json"
done

if [ "$uninstall" = 0 ]; then
  echo "== secrets file ($secrets)"
  if [ -e "$secrets" ]; then
    mode="$(stat -c %a "$secrets" 2>/dev/null || stat -f %Lp "$secrets" 2>/dev/null)"
    echo "  exists: left untouched (mode $mode)"
    [ "$mode" = 600 ] || echo "  warning: mode $mode; run chmod 600 $secrets"
  elif [ "$dry" = 1 ]; then
    echo "  would create it from secrets.env.example with mode 600"
  else
    sdir="$(dirname "$secrets")"
    [ -d "$sdir" ] || { mkdir -p "$sdir" && chmod 700 "$sdir"; }
    (umask 077 && cp "$REPO/secrets.env.example" "$secrets") && chmod 600 "$secrets"
    echo "  created   $secrets (mode 600). Fill in the values; see README.md, Secrets."
  fi
else
  echo "== secrets file kept: $secrets (delete it by hand if you no longer need it)"
fi
exit "$rc"
