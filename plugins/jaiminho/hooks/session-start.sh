#!/usr/bin/env bash
# jaiminho SessionStart hook: the fast subset of the doctor.
#
# Runs in every session in every directory, so it must be cheap and must never fail:
# - outside a git repository, or in a repository without a plans dir, it exits 0 after one git
#   call and prints nothing. The plans dir is resolved by bin/plans-dir.sh, the rule shared with
#   the skills and the doctor: one plans dir per repository, in the main checkout, so a session
#   in a linked worktree finds it too;
# - otherwise it runs `doctor.py --hook`, which prints nothing when all fast checks pass, and
#   otherwise one hook JSON object whose message has at most three lines.
# Always exits 0: a SessionStart hook's output is dropped on any other exit code.

input=""
if [ ! -t 0 ]; then input="$(cat 2>/dev/null)"; fi
dir="${CLAUDE_PROJECT_DIR:-}"
if [ -z "$dir" ]; then
  dir="$(printf '%s' "$input" | sed -n 's/.*"cwd"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1)"
fi
[ -n "$dir" ] && [ -d "$dir" ] || dir="$PWD"

root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
plans="$(bash "$root/bin/plans-dir.sh" "$dir" 2>/dev/null)" || exit 0
case "$plans" in *"exists=yes"*) ;; *) exit 0 ;; esac

command -v python3 >/dev/null 2>&1 || exit 0
if command -v timeout >/dev/null 2>&1; then
  out="$(timeout 5 python3 -I "$root/bin/doctor.py" "$dir" --hook 2>/dev/null)"
else
  out="$(python3 -I "$root/bin/doctor.py" "$dir" --hook 2>/dev/null)"
fi
[ -n "$out" ] && printf '%s\n' "$out"
exit 0
