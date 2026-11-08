#!/usr/bin/env bash
# Usage: bash exclude-plans-dir.sh [--check] <dir> <plans dir name>
#
# Keeps the jaiminho plans dir out of git without touching tracked files. <dir> is any directory
# of the repository (the `checkout` value of plans-dir.sh, a subdirectory, a linked worktree);
# the script resolves the repository's plans dir with plans-dir.sh and refuses, before writing
# anything, when <plans dir name> is not the name of that plans dir. Then:
#   - the repository tracks the plans dir -> prints TRACKED and the fix, changes nothing, exit 3
#   - its ignore rules already cover it    -> prints IGNORED and the rule, changes nothing
#   - otherwise                            -> appends "/<name>/" to the repository's
#                                             info/exclude and prints ADDED and the rule
# --check changes nothing in any case: the last case prints NOT-IGNORED and the command to run.
# info/exclude is located with `git rev-parse --git-path`, so inside a linked worktree it is the
# shared file of the main repository. .gitignore is never edited.
#
# The TRACKED line is the one text that /jaiminho:onboard, /jaiminho:ticket and the doctor show.
# Exit codes: 0 IGNORED, ADDED or NOT-IGNORED; 3 TRACKED; 64 usage or refused; 1 other failure.
set -euo pipefail
unset CDPATH

check=0
if [ "${1:-}" = --check ]; then check=1; shift; fi
usage="usage: exclude-plans-dir.sh [--check] <dir> <plans dir name>"
dir=${1:?$usage}
name=${2:?$usage}
case "$name" in
  .ai_plans|.ai_plan) ;;
  *) echo "REFUSED: '$name' is not a plans dir name (.ai_plans or .ai_plan)" >&2; exit 64 ;;
esac

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if ! info=$(bash "$here/plans-dir.sh" "$dir" 2>/dev/null); then
  echo "REFUSED: $dir is not inside a git work tree; nothing changed" >&2
  exit 64
fi
get() { printf '%s\n' "$info" | sed -n "s/^$1=//p"; }
checkout=$(get checkout)
resolved=$(get name)
if [ "$resolved" != "$name" ]; then
  echo "REFUSED: the plans dir of this repository is $resolved in $checkout, not $name; nothing changed" >&2
  exit 64
fi
cd "$checkout"

# A path below the plans dir; it does not need to exist for check-ignore.
probe="$name/.jaiminho-ignore-probe"

tracked=$(git ls-files -- "$name" | wc -l | tr -d ' ')
if [ "$tracked" != 0 ]; then
  echo "TRACKED: $name/ in $checkout is tracked by the team repository ($tracked file(s)); jaiminho keeps plans local to the developer and writes nothing there. Fix: the team decides; nothing was changed. To keep plans local, stop tracking the plans dir in a commit you control (\`git -C $checkout rm -r --cached $name\`), then run /jaiminho:onboard."
  exit 3
fi

if rule=$(git check-ignore -v -- "$probe"); then
  echo "IGNORED: already covered by $rule; nothing changed"
  exit 0
fi

exclude=$(git rev-parse --path-format=absolute --git-path info/exclude)
if [ "$check" = 1 ]; then
  echo "NOT-IGNORED: $name/ in $checkout is not ignored by git; nothing changed. Fix: bash $here/exclude-plans-dir.sh $checkout $name (appends /$name/ to $exclude)"
  exit 0
fi
mkdir -p "$(dirname "$exclude")"
# Keep the existing lines; add a newline first if the file does not end with one.
if [ -s "$exclude" ] && [ -n "$(tail -c 1 "$exclude")" ]; then
  echo >> "$exclude"
fi
echo "/$name/" >> "$exclude"

if rule=$(git check-ignore -v -- "$probe"); then
  echo "ADDED: /$name/ to $exclude; now covered by $rule"
else
  echo "FAILED: /$name/ was added to $exclude but $name/ is still not ignored" >&2
  exit 1
fi
