#!/usr/bin/env python3
"""jaiminho PostToolUse hook: shows the user the size line of the ticket.

hooks.json runs it after a Bash call of `doc-check.py size`. When that call printed `size_line=`, it prints one hook
JSON object whose systemMessage is that line, word for word: the class, its reason and every size option that could
not be read. A call that printed several shows the last one, the class as recorded in the end.

It prints nothing on anything else: another command, a call without that line, a failed one, an input it cannot read.
Always exits 0, so it never blocks a call or fails a session. Python 3 standard library only.
"""
import json
import re
import sys


def size_line(data):
    """The last size line that the call of this hook input printed, or ''."""
    response = data.get('tool_response')
    out = response.get('stdout') if isinstance(response, dict) else ''  # a failed call gives a string
    return (re.findall(r'^size_line=(.+)$', out or '', re.M) or [''])[-1]


try:
    line = size_line(json.load(sys.stdin.buffer))
    if line:
        print(json.dumps({'systemMessage': line}))
except Exception:  # whatever the input is, the session goes on
    pass
