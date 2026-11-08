#!/usr/bin/env bash
# Usage: bash probe.sh [--out <dir>] [--timeout <seconds>] <label> -- <command...>
#
# Runs one verification command for /jaiminho:onboard (and the workflow) and reports its real
# exit status, so a Run and verify row never records an exit code read from output text.
#
#   - The command runs with `bash -o pipefail -c`: one argument after `--` is the script as is
#     (pipes allowed); several arguments are quoted one by one and joined.
#   - stdout and stderr go to one capture file, <plans dir>/.probes/<UTC time>-<label>.log. The
#     plans dir comes from plans-dir.sh for the current directory. It must be ignored by git
#     (exclude-plans-dir.sh --check prints IGNORED); otherwise nothing runs. .probes/ is created.
#   - --out <dir> (onboarding dry-run): the capture goes to <dir>/.probes/ instead; <dir> must be
#     outside the repository (both the current checkout and the main checkout).
#   - Nothing is written to /tmp or to TMPDIR by this script.
#   - --timeout: seconds before the command is stopped (default 120; needs `timeout`). Exit 124.
#
# Output (stdout), then the last 15 lines of the command's output, ANSI colors removed:
#   probe: <label>
#   output: <capture file>
#   exit: <exit status of the command>
#   duration: <seconds>s
# The script exits with the command's exit status. Its own refusals print one line starting
# with "probe: REFUSED" on stderr, print no "exit:" line, and exit 64.
#
# The capture file keeps the full output: never pass a command that prints a secret.
set -u
unset CDPATH

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
refuse() { echo "probe: REFUSED: $*" >&2; exit 64; }
usage="usage: probe.sh [--out <dir>] [--timeout <seconds>] <label> -- <command...>"

out_base='' limit=120
while [ $# -gt 0 ]; do
  case $1 in
    --out) [ $# -ge 2 ] || refuse "$usage"; out_base=$2; shift 2 ;;
    --timeout) [ $# -ge 2 ] || refuse "$usage"; limit=$2; shift 2 ;;
    --) refuse "$usage" ;;
    -*) refuse "unknown option $1; $usage" ;;
    *) break ;;
  esac
done
[ $# -ge 3 ] && [ "$2" = "--" ] || refuse "$usage"
label=$1
shift 2
case $limit in ''|*[!0-9]*) refuse "--timeout must be a whole number of seconds" ;; esac
safe_label=$(printf '%s' "$label" | tr -c 'A-Za-z0-9._-' '-' | cut -c1-60)
[ -n "$safe_label" ] || refuse "empty label"

if [ $# -eq 1 ]; then
  script=$1
else
  script=$(printf '%q ' "$@")
  script=${script% }
fi

info=$(bash "$here/plans-dir.sh" . 2>&1) || refuse "${info:-the current directory is not inside a git work tree}"
get() { printf '%s\n' "$info" | sed -n "s/^$1=//p"; }
root=$(get root) main=$(get main) plans=$(get plans_dir) name=$(get name) checkout=$(get checkout)

if [ -n "$out_base" ]; then
  case $out_base in /*) ;; *) out_base="$PWD/$out_base" ;; esac
  mkdir -p "$out_base" 2>/dev/null || refuse "cannot create $out_base"
  real_out=$(cd "$out_base" && pwd -P)
  for repo in "$root" "$main"; do
    real_repo=$(cd "$repo" && pwd -P)
    case "$real_out/" in "$real_repo/"*) refuse "--out $out_base is inside the repository $repo; pass a directory outside it" ;; esac
  done
  dir="$real_out/.probes"
else
  check=$(bash "$here/exclude-plans-dir.sh" --check "$checkout" "$name" 2>&1)
  case $check in
    IGNORED:*) ;;
    *) refuse "the plans dir $plans is not ignored by git, so captures could be committed (${check%%;*}). Run: bash $here/exclude-plans-dir.sh $checkout $name" ;;
  esac
  dir="$plans/.probes"
fi
mkdir -p "$dir" || refuse "cannot create $dir"

stamp=$(date -u +%Y%m%dT%H%M%SZ)
file="$dir/$stamp-$safe_label.log"
n=1
while [ -e "$file" ]; do n=$((n + 1)); file="$dir/$stamp-$safe_label-$n.log"; done

{
  printf 'label: %s\ncwd: %s\nstarted: %s\ncommand: %s\n--- output ---\n' "$label" "$PWD" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$script"
} > "$file" || refuse "cannot write $file"
offset=$(wc -c < "$file")

now() { if [ -n "${EPOCHREALTIME:-}" ]; then printf '%s' "${EPOCHREALTIME/,/.}"; else date +%s; fi; }
t0=$(now)
if [ "$limit" -gt 0 ] && command -v timeout >/dev/null 2>&1; then
  timeout "$limit" bash -o pipefail -c "$script" < /dev/null >> "$file" 2>&1
  rc=$?
else
  bash -o pipefail -c "$script" < /dev/null >> "$file" 2>&1
  rc=$?
fi
t1=$(now)
duration=$(LC_ALL=C awk -v a="$t0" -v b="$t1" 'BEGIN { printf "%.2f", b - a }')
note=''
[ "$rc" = 124 ] && [ "$limit" -gt 0 ] && command -v timeout >/dev/null 2>&1 && note=" (stopped after ${limit}s)"
# Output that does not end with a newline (curl -w) gets one, on screen and in the file.
nl=''
if [ "$(wc -c < "$file")" -gt "$offset" ] && [ -n "$(tail -c 1 "$file")" ]; then nl=$'\n'; fi
esc=$(printf '\033')
printf 'probe: %s\noutput: %s\nexit: %s%s\nduration: %ss\n--- last 15 lines ---\n' "$label" "$file" "$rc" "$note" "$duration"
tail -c +"$((offset + 1))" "$file" | tail -n 15 | sed "s/${esc}\[[0-9;?]*[A-Za-z]//g"
printf '%s' "$nl"
printf -- '%s--- end ---\nexit: %s%s\nduration: %ss\n' "$nl" "$rc" "$note" "$duration" >> "$file"
exit "$rc"
