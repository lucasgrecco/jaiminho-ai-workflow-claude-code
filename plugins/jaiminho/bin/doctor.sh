#!/usr/bin/env bash
# jaiminho doctor. Usage: doctor.sh [project dir] [--profile work|personal|both] [--json]
# Read-only preflight checks; see doctor.py for the list. Exit 0 = nothing blocks the workflow.
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if ! command -v python3 >/dev/null 2>&1; then
  echo "FAIL doctor: python3 not found on PATH; the doctor needs Python 3.8 or later" >&2
  exit 1
fi
exec python3 -I "$here/doctor.py" "$@"
