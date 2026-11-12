#!/usr/bin/env bash
# Usage: bash wait-review.sh <pr-number-or-url> [--reviewer <login>] [--since <iso8601|commit-sha>]
#                            [--interval <seconds>] [--max-minutes <minutes>] [--json]
#
# Waits, polling, until an automated reviewer (default coderabbitai[bot]) has reviewed a pull
# request, for /jaiminho:workflow's option "Wait for automated PR review". Reads only, through
# gh (GitHub) or glab (GitLab). One call runs at most --max-minutes (default 9, at most 9), under
# the 10-minute limit of Claude Code's Bash tool; a longer wait is several calls.
# The rules and the output are described in wait-review.py, next to this file.
#
# Exit codes: 0 done (summary on stdout), 2 usage error, 3 timeout (summary with the last
# observed state), 4 gh/glab (or python3) not installed, 5 the pull request could not be read.
set -u
unset CDPATH
src=${BASH_SOURCE[0]}
case $src in */*) here=$(cd "${src%/*}" && pwd) ;; *) here=$(pwd) ;; esac
if ! command -v python3 >/dev/null 2>&1; then
  echo "wait-review: python3 not found on PATH; it needs Python 3.8 or later" >&2
  exit 4
fi
exec python3 -I "$here/wait-review.py" "$@"
