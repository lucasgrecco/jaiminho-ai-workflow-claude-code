#!/usr/bin/env bash
# Shim: the doctor lives in the plugin (plugins/jaiminho/bin/doctor.sh) so the jaiminho:doctor skill
# can reach it through ${CLAUDE_PLUGIN_ROOT}.
# Usage: bin/doctor.sh [project dir] [--profile work|personal|both] [--json]
src="${BASH_SOURCE[0]}"
while [ -L "$src" ]; do dir="$(cd "$(dirname "$src")" && pwd)"; src="$(readlink "$src")"; case "$src" in /*) ;; *) src="$dir/$src" ;; esac; done
repo="$(cd "$(dirname "$src")/.." && pwd)"
exec bash "$repo/plugins/jaiminho/bin/doctor.sh" "$@"
