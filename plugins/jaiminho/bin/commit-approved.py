#!/usr/bin/env python3
"""commit-approved: commit exactly what the user approved, and record it in the document.

Usage:
  python3 commit-approved.py <document.md> --repo <work directory> --message <text> [--follow-up]

document     04-implementation-report.md, or 01-change.md on the trivial path. Its front matter gives
             `files` (comma separated, relative to the repository top), `tree_sha256` and `branch`.
--follow-up  a further commit on a document whose `commit` is recorded (a fix after the PR review,
             approved again at the gate). `commit` stays; `head` and the Commit section are updated.

Refuses, and changes nothing, unless: the document can be written, the approval is recorded and matches
the document's text (approval: approved, approval_check=match), every listed file is a file of HEAD or
of the work directory (a deletion is in HEAD, a rename is its old and its new name), their content
hashes to `tree_sha256`, the current branch is `branch`, no other file is staged, and no listed file is
under a plans dir. The first commit of 01-change.md is refused too when the ticket's Overrides or the
adapter do not allow trivial (allowed_sizes of `doc-check size`) and the user did not decide it: the
ticket file next to the document has neither `size: trivial` with `size_set_by: user` nor the Override
`Size: trivial`. The adapter is PROJECT.md in the plans dir that holds the ticket folder; without one it
is refused. A --follow-up is not: it belongs to a change that was committed. Names are plain, as the
`diff_file=` lines of `doc-check size --diff` print them, not quoted as `git status` prints them; a
name with a comma cannot be listed. Then it stages the listed files, commits them with the message
(hooks run, nothing is pushed) and checks that the commit holds exactly the entries it staged (mode and
blob) and that every listed file equals HEAD. On success it writes `commit` and `head` in the front
matter and the Commit section, which the approval hash leaves out. On any failure once `git commit`
ran, HEAD goes back to where it was with a soft reset and nothing stays staged; the files stay as a
hook left them (a hook that switched the branch or rewrote history is only reported). When an earlier
run committed and was interrupted before it wrote the document (the files equal HEAD, whose commit
changes only listed files and has the same message), it records that commit; with --follow-up only when
its parent is the recorded `head`.

Prints key=value lines: commit=<hash>, the --stat, result=committed. Exit 0 committed, 2 usage,
3 refused (reason=...), 4 git or a hook failed or changed the content (nothing committed).
Python 3 standard library only.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location(
    'doc_check', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'doc-check.py'))
dc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dc)

COMMIT_SECTION = re.compile(r'^## +(?:\d+\.\s*)?Commit\b', re.I)
APPROVAL_SECTION = re.compile(r'^## +(?:\d+\.\s*)?Approval\b', re.I)
NOTHING = 'nothing to commit: the files equal HEAD'
PLANS_DIRS = ('.ai_plans', '.ai_plan')
COLUMNS = ('TODO', 'IN-PROGRESS', 'DONE')  # of the board layout
LITERAL = dict(os.environ, GIT_LITERAL_PATHSPECS='1')  # file names are never patterns
PLAIN = {k: v for k, v in os.environ.items() if k != 'GIT_LITERAL_PATHSPECS'}  # for hooks, which inherit it


def usage(msg):
    sys.stderr.write('commit-approved: %s\n%s\n' % (msg, __doc__.split('\n\n')[1]))
    sys.exit(2)


def stop(code, reason):
    print('result=%s' % ('refused' if code == 3 else 'failed'))
    print('reason=%s' % reason)
    sys.exit(code)


def git(repo, *args, env=LITERAL):
    return subprocess.run(['git', '-C', repo] + list(args), capture_output=True, text=True,
                          errors='replace', env=env)


def names(proc):
    return [x for x in proc.stdout.split('\0') if x]


def trivial_refused(doc):
    """Why the size rule forbids to commit this 01-change.md, or None."""
    folder = os.path.dirname(os.path.abspath(doc))
    ticket = os.path.join(folder, re.sub(r'^\d+-', '', os.path.basename(folder)) + '.md')
    fm, body = dc.split_front_matter(dc.read(ticket)) if os.path.isfile(ticket) else (None, '')
    decision = dc.size_decision(fm or {}, body)
    if not dc.size_refused('trivial', decision, ()):
        return None
    plans = os.path.dirname(folder)
    if os.path.basename(plans) in COLUMNS:
        plans = os.path.dirname(plans)
    adapter = os.path.join(plans, 'PROJECT.md')
    if not os.path.isfile(adapter):
        return 'no adapter at %s, so nothing says that the trivial path is allowed: run /jaiminho:onboard' % adapter
    allowed, rows, _ = dc.allowed_sizes(adapter, body)
    if not dc.size_refused('trivial', decision, allowed):
        return None
    return ('the trivial path is not allowed without the user (%s: %s), and %s says size: %s, '
            'size_set_by: %s. The user decides: the word "trivial" in the chat, recorded as size_set_by: user, and '
            'this commit runs again; or the word "%s", and the ticket escalates to it'
            % ('; '.join(rows), adapter, ticket, decision[1], decision[2], allowed[0]))


def unstage(top):
    staged = names(git(top, 'diff', '--cached', '--name-only', '--no-renames', '-z'))
    if staged:
        git(top, 'reset', '-q', '--', *staged)


def undo(top, before, branch):
    """HEAD back at `before` and nothing staged, after git commit ran. Returns what to tell the user."""
    head = git(top, 'rev-parse', 'HEAD').stdout.strip()
    if head != before:
        if (git(top, 'branch', '--show-current').stdout.strip() != branch
                or git(top, 'merge-base', '--is-ancestor', before, head).returncode != 0):
            return 'HEAD was %s and a hook moved it to %s: NOT undone, the user must look' % (before, head)
        git(top, 'reset', '-q', '--soft', before)
    unstage(top)
    return 'nothing committed, HEAD is still %s' % before[:12]


def entries(proc):
    """{path: (mode, blob)} from `ls-files -s -z` or `ls-tree -r -z`."""
    out = {}
    for line in names(proc):
        meta, path = line.split('\t', 1)
        meta = meta.split()
        out[path] = (meta[0], meta[2] if meta[1] in ('blob', 'commit') else meta[1])
    return out


def interrupted(top, files, head, message):
    """Why HEAD is not the commit of an earlier run that did not record it, or None when it is. The
    caller has checked that the listed files hold the approved content and equal HEAD."""
    if len(git(top, 'rev-list', '--parents', '-n', '1', head).stdout.split()) != 2:
        return NOTHING
    held = names(git(top, 'diff', '--name-only', '--no-renames', '-z', head + '^', head))
    if not held or not set(held) <= set(files):
        return NOTHING
    said = git(top, 'log', '-1', '--format=%B', head).stdout.strip()
    clean = subprocess.run(['git', 'stripspace'], input=message, capture_output=True, text=True).stdout.strip()
    if said != clean:
        return ('nothing to commit: HEAD (%s) already holds the approved content under another message. If it is this '
                'commit, run again with exactly that message to record it: %s' % (head[:12], said))
    return None


def record(path, commit, message, stat, follow_up):
    """Write commit and head in the front matter and the Commit section."""
    lines = dc.read(path).split('\n')
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == '---')
    for key in (('head',) if follow_up else ('commit', 'head')):
        for i in range(1, end):
            if re.match(r'^%s:' % key, lines[i]):
                lines[i] = '%s: %s' % (key, commit)
                break
        else:
            lines.insert(end, '%s: %s' % (key, commit))
            end += 1
    block = ['', '```', commit, message.strip(), '', stat, '```', '']
    heads, fence = [], False
    for i in range(end + 1, len(lines)):
        if lines[i].lstrip().startswith('```'):
            fence = not fence
        elif not fence and lines[i].startswith('## '):
            heads.append(i)
    at = next((i for i in heads if COMMIT_SECTION.match(lines[i])), None)
    if at is not None:
        nxt = next((i for i in heads if i > at), len(lines))
        if follow_up:
            lines[nxt:nxt] = block[1:]
        else:
            lines[at + 1:nxt] = block
    else:
        nxt = next((i for i in heads if not APPROVAL_SECTION.match(lines[i])), len(lines))
        lines[nxt:nxt] = ['## Commit'] + block
    path = os.path.realpath(path)
    fd, tmp = tempfile.mkstemp(prefix='.commit-approved-', dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as fh:
            fh.write('\n'.join(lines))
            fh.flush()
            os.fsync(fh.fileno())
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def main(argv):
    if len(argv) >= 2 and argv[1] in ('-h', '--help'):
        sys.stdout.write(__doc__)
        return 0
    opts, rest, follow_up, i = {'--repo': None, '--message': None}, [], False, 1
    while i < len(argv):
        if argv[i] in opts:
            if i + 1 >= len(argv):
                usage('%s needs a value' % argv[i])
            opts[argv[i]] = argv[i + 1]
            i += 2
            continue
        if argv[i] == '--follow-up':
            follow_up = True
        elif argv[i].startswith('--'):
            usage('unknown option %s' % argv[i])
        else:
            rest.append(argv[i])
        i += 1
    if len(rest) != 1 or not os.path.isfile(rest[0]):
        usage('takes one document')
    if not opts['--repo'] or not (opts['--message'] or '').strip():
        usage('--repo and a non-empty --message are required')
    doc, message = rest[0], opts['--message']
    real = os.path.realpath(doc)
    if not os.access(real, os.W_OK) or not os.access(os.path.dirname(real), os.W_OK):
        stop(3, 'the document or its folder is read-only: %s' % doc)

    fm, sha, _ = dc.facts(doc)
    fm = fm or {}
    if fm.get('approval') != 'approved' or not fm.get('approved_on') or not fm.get('approval_sha256'):
        stop(3, 'no recorded approval in %s: run the gate' % doc)
    if fm['approval_sha256'] != sha:
        stop(3, 'the document changed after the approval: run the gate again')
    if fm.get('commit') and not follow_up:
        stop(3, 'commit %s is already recorded' % fm['commit'])
    if follow_up and not fm.get('commit'):
        stop(3, '--follow-up needs a recorded commit')
    trivial = dc.TRIVIAL_DOC in (os.path.basename(doc), os.path.basename(real))
    why = trivial_refused(doc) if trivial and not follow_up else None
    if why:
        stop(3, why)
    files = sorted({f.strip().strip('`') for f in fm.get('files', '').split(',') if f.strip().strip('`')})
    if not files or not fm.get('tree_sha256'):
        stop(3, 'the front matter has no files or no tree_sha256')
    for f in files:
        parts = f.split('/')
        if os.path.isabs(f) or '..' in parts or any(p in PLANS_DIRS for p in parts):
            stop(3, 'not a file this script commits: %s' % f)

    p = git(opts['--repo'], 'rev-parse', '--show-toplevel')
    if p.returncode != 0:
        stop(3, '%s is not a git work directory' % opts['--repo'])
    top = p.stdout.strip()
    branch = git(top, 'branch', '--show-current').stdout.strip()
    if fm.get('branch') and fm['branch'] != branch:
        stop(3, 'the current branch is %s, the approved one is %s' % (branch or '(detached)', fm['branch']))
    before = git(top, 'rev-parse', '--verify', 'HEAD').stdout.strip()
    if not before:
        stop(3, 'the branch has no commit yet')
    changed = names(git(top, 'diff', '--name-only', '--no-renames', '-z', 'HEAD'))
    changed += names(git(top, 'ls-files', '--others', '--exclude-standard', '-z'))
    comma = [c for c in changed if ',' in c and {x.strip() for x in c.split(',') if x.strip()} <= set(files)]
    if comma:
        stop(3, 'a name with a comma cannot be listed in `files`; the user renames or commits it: %s' % comma[0])
    in_head = set(names(git(top, 'ls-tree', '-r', '-z', '--name-only', 'HEAD', '--', *files)))
    missing = [f for f in files if f not in in_head and not os.path.isfile(os.path.join(top, f))
               and not os.path.islink(os.path.join(top, f))]
    if missing:
        stop(3, 'not a file of HEAD or of the work directory: %s. Write the plain names that the diff_file= lines '
                'of doc-check size --diff print, then run the gate again' % ', '.join(missing))
    if dc.tree_hash(top, files)[0] != fm['tree_sha256']:
        stop(3, 'the files changed after the approval: run the gate again')
    others = [f for f in names(git(top, 'diff', '--cached', '--name-only', '--no-renames', '-z')) if f not in files]
    if others:
        stop(3, 'other files are staged: %s' % ', '.join(others))

    known = set(names(git(top, 'ls-files', '-z', '--', *files)))
    add = [f for f in files if f in known or os.path.lexists(os.path.join(top, f))]
    p = git(top, 'add', '-A', '--', *add) if add else None
    if p is not None and p.returncode != 0:
        unstage(top)
        stop(4, 'git add failed: %s' % p.stderr.strip())
    note = None
    if git(top, 'diff', '--cached', '--quiet').returncode == 0:
        head = before
        parent = git(top, 'rev-parse', head + '^').stdout.strip()
        why = NOTHING if follow_up and parent != fm.get('head') else interrupted(top, files, head, message)
        if why:
            stop(3, why)
        note = 'an earlier run made this commit and did not record it'
    else:
        staged = entries(git(top, 'ls-files', '-s', '-z', '--', *files))
        p = git(top, 'commit', '-m', message, env=PLAIN)
        said = (p.stdout + p.stderr).strip()
        head = git(top, 'rev-parse', 'HEAD').stdout.strip()
        if p.returncode != 0 or head == before:
            stop(4, 'git commit failed; %s:\n%s' % (undo(top, before, branch), said))
        held = names(git(top, 'diff', '--name-only', '--no-renames', '-z', before, head))
        left = git(top, 'status', '--porcelain', '--untracked-files=all', '--', *files).stdout.strip()
        if entries(git(top, 'ls-tree', '-r', '-z', 'HEAD', '--', *files)) != staged or not set(held) <= set(files) or left:
            stop(4, 'the commit did not hold exactly the approved files (a hook changed them, for example); %s; the '
                    'files are as they were left. Run the gate again.\n%s' % (undo(top, before, branch), said))
    stat = git(top, 'show', '--stat', '--format=', head).stdout.strip('\n')
    try:
        record(doc, head, message, stat, follow_up)
    except OSError as exc:
        stop(4, 'cannot write %s (%s); %s' % (doc, exc.strerror or exc, undo(top, before, branch)))
    print('commit=%s' % head)
    print(stat)
    if note:
        print('note=%s' % note)
    print('result=committed')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
