#!/usr/bin/env python3
"""doc-check: deterministic facts about ticket documents, for the jaiminho:workflow judge.

Usage:
  python3 doc-check.py doc <document.md> [--ticket <ticket file>]
  python3 doc-check.py folder <ticket folder> --size small|standard
  python3 doc-check.py tree <repository> [--rev <revision>] -- <file> [<file> ...]

doc     Front matter, body hash, approval state and word count of one document. Prints key=value:
          front_matter=yes|no, status, approval, approved_on, approval_sha256 (as recorded),
          body_sha256, approval_check, words, and ticket_check with --ticket.
        The body is the text below the front matter without the sections only the judge writes:
        a level-2 heading starting with Approval, Commit, Judge verification, Judge disposition,
        Automated review or PR review (its older name) (an optional "N. " prefix is allowed) runs
        to the next level-2 heading. body_sha256 is the
        sha256 of that body; words counts the words in it.
        approval_check: match (approval approved or rejected, approved_on set, approval_sha256
        equal to body_sha256), mismatch (recorded hash differs: the body changed after the
        answer), missing (approved or rejected without approved_on or approval_sha256),
        pending (anything else).
        ticket_check (with --ticket, when the document records ticket_sha256): match or mismatch
        against the ticket file's body_sha256.
folder  Words per document, evidence file count and, for a small ticket, the budgets of
        documents.md: 01 under 300 words, 02 under 400, 04 under 500, 05 under 250, at most 5
        evidence files. Prints one line per item and budget=ok|over. Exit 0 either way.
tree    sha256 over the content of the named files (path, then content; a missing file counts as
        absent), in the working tree or, with --rev, at that revision. Compares what the user
        approved at gate 5 with what the commit holds.

Read-only. Python 3 standard library only. Exit 2 on usage errors.
"""
import hashlib
import os
import re
import subprocess
import sys

JUDGE_SECTIONS = re.compile(r'^## +(?:\d+\.\s*)?(Approval|Commit|Judge verification|Judge disposition|Automated review|PR review)\b', re.I)
WORD = re.compile(r"[A-Za-z0-9_]+(?:['’.\-][A-Za-z0-9_]+)*")
SMALL_BUDGET = {  # document name prefix -> words it must stay under
    '01-': 300,
    '02-': 400,
    '04-': 500,
    '05-': 250,
}
EVIDENCE_MAX = 5


def usage(msg):
    sys.stderr.write('doc-check: %s\n%s' % (msg, __doc__.split('\n\n')[1]))
    sys.exit(2)


def read(path):
    try:
        with open(path, 'rb') as fh:
            return fh.read().decode('utf-8', 'replace')
    except OSError as exc:
        usage('cannot read %s: %s' % (path, exc.strerror or exc))


def split_front_matter(text):
    """(front matter dict or None, body text)."""
    lines = text.split('\n')
    if not lines or lines[0].strip() != '---':
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == '---':
            fm = {}
            for line in lines[1:i]:
                m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*):\s?(.*)$', line)
                if m:
                    fm[m.group(1)] = m.group(2).strip()
            return fm, '\n'.join(lines[i + 1:])
    return None, text


def author_body(body):
    """The body without the sections only the judge writes. Headings inside code fences do not count."""
    out, skip, fence = [], False, False
    for line in body.split('\n'):
        if line.lstrip().startswith('```'):
            fence = not fence
        if not fence and line.startswith('## '):
            skip = bool(JUDGE_SECTIONS.match(line))
        if not skip:
            out.append(line)
    return '\n'.join(out).strip('\n') + '\n'


def facts(path):
    fm, body = split_front_matter(read(path))
    text = author_body(body)
    return fm, hashlib.sha256(text.encode('utf-8')).hexdigest(), len(WORD.findall(text))


def cmd_doc(args):
    ticket = None
    if '--ticket' in args:
        i = args.index('--ticket')
        if i + 1 >= len(args):
            usage('--ticket needs a file')
        ticket = args[i + 1]
        args = args[:i] + args[i + 2:]
    if len(args) != 1:
        usage('doc takes one document')
    fm, sha, words = facts(args[0])
    f = fm or {}
    approval, on, recorded = f.get('approval', ''), f.get('approved_on', ''), f.get('approval_sha256', '')
    if approval in ('approved', 'rejected'):
        if not on or not recorded:
            check = 'missing'
        else:
            check = 'match' if recorded == sha else 'mismatch'
    else:
        check = 'pending'
    print('file=%s' % args[0])
    print('front_matter=%s' % ('yes' if fm is not None else 'no'))
    for key in ('status', 'approval', 'approved_on'):
        print('%s=%s' % (key, f.get(key, '')))
    print('approval_sha256=%s' % recorded)
    print('body_sha256=%s' % sha)
    print('approval_check=%s' % check)
    print('words=%d' % words)
    if ticket is not None and f.get('ticket_sha256'):
        _, tsha, _ = facts(ticket)
        print('ticket_sha256=%s' % f['ticket_sha256'])
        print('ticket_check=%s' % ('match' if tsha == f['ticket_sha256'] else 'mismatch'))
    return 0


def cmd_folder(args):
    size = None
    if '--size' in args:
        i = args.index('--size')
        size = args[i + 1] if i + 1 < len(args) else None
        args = args[:i] + args[i + 2:]
    if len(args) != 1 or size not in ('small', 'standard'):
        usage('folder takes one ticket folder and --size small|standard')
    folder = args[0]
    if not os.path.isdir(folder):
        usage('%s is not a directory' % folder)
    over = False
    for name in sorted(os.listdir(folder)):
        if not re.match(r'^0\d-.*\.md$', name):
            continue
        _, _, words = facts(os.path.join(folder, name))
        cap = SMALL_BUDGET.get(name[:3]) if size == 'small' else None
        bad = cap is not None and words >= cap
        over |= bad
        print('doc=%s words=%d budget=%s over=%s' % (name, words, ('under %d' % cap) if cap else '-', 'yes' if bad else 'no'))
    n = 0
    ev = os.path.join(folder, 'evidence')
    for dp, _, fn in os.walk(ev):
        n += sum(1 for f in fn if os.path.isfile(os.path.join(dp, f)))
    bad = size == 'small' and n > EVIDENCE_MAX
    over |= bad
    print('evidence_files=%d budget=%s over=%s' % (n, ('at most %d' % EVIDENCE_MAX) if size == 'small' else '-', 'yes' if bad else 'no'))
    print('budget=%s' % ('over' if over else 'ok'))
    return 0


def cmd_tree(args):
    rev = None
    if '--' not in args:
        usage('tree needs -- before the file list')
    i = args.index('--')
    head, files = args[:i], args[i + 1:]
    if '--rev' in head:
        j = head.index('--rev')
        rev = head[j + 1] if j + 1 < len(head) else None
        head = head[:j] + head[j + 2:]
        if not rev:
            usage('--rev needs a revision')
    if len(head) != 1 or not files:
        usage('tree takes one repository and at least one file')
    repo = head[0]
    h = hashlib.sha256()
    for rel in sorted(set(files)):
        if rev:
            p = subprocess.run(['git', '-C', repo, 'show', '%s:%s' % (rev, rel)], capture_output=True)
            data = p.stdout if p.returncode == 0 else None
        else:
            path = os.path.join(repo, rel)
            data = open(path, 'rb').read() if os.path.isfile(path) else None
        h.update(rel.encode('utf-8') + b'\0')
        h.update(b'absent\0' if data is None else b'present\0' + hashlib.sha256(data).digest())
        print('file=%s state=%s' % (rel, 'absent' if data is None else 'present'))
    print('tree_sha256=%s' % h.hexdigest())
    return 0


def main(argv):
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        sys.stdout.write(__doc__)
        return 0 if len(argv) >= 2 else 2
    cmd, args = argv[1], argv[2:]
    if cmd == 'doc':
        return cmd_doc(args)
    if cmd == 'folder':
        return cmd_folder(args)
    if cmd == 'tree':
        return cmd_tree(args)
    usage('unknown command %s' % cmd)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
