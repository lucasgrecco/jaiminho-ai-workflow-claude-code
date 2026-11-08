#!/usr/bin/env python3
"""Shim: the adapter lint lives in the plugin, plugins/jaiminho/bin/adapter-lint.py, so the
skills, the doctor and the hook reach it through ${CLAUDE_PLUGIN_ROOT}. Same arguments, output
and exit codes (0 clean, 1 lint errors, 2 usage error).

Usage: python3 bin/adapter-lint.py <path to PROJECT.md>
"""
import os
import runpy
import sys

target = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))),
                      'plugins', 'jaiminho', 'bin', 'adapter-lint.py')
if not os.path.isfile(target):
    sys.stderr.write('adapter-lint: %s not found\n' % target)
    sys.exit(2)
if __name__ == '__main__':
    sys.argv[0] = target
    runpy.run_path(target, run_name='__main__')
else:
    # Imported by a test tool: expose the plugin module's names (Linter, main, ...) here.
    globals().update({k: v for k, v in runpy.run_path(target, run_name='adapter_lint').items()
                      if not k.startswith('__')})
