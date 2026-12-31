#!/usr/bin/env python3
"""new-round: start a new round of a ticket that the user says came back (a QA return, a reopened issue).

Usage:
  python3 new-round.py check <ticket folder> [--text "<the user's words>" [--reopened]]
  python3 new-round.py open <ticket folder> [--reopened]

The current round's documents are at the top of the ticket folder; each earlier round is archived whole in
round-<n>/.

check  Read-only. Prints key=value lines:
         ticket=<file>|none, interrupted=yes|no   yes: an open was killed. Nothing else is printed: run open again
         status, finished=yes|no   `status: done`, or the folder is in DONE/
         delivered=yes|no   finished; or a report at the top records a commit, or says `commit: none` (no file
                changed) and is approved as it stands, or is older than this workflow (a 04-*.md, 05-*.md or
                01-change.md, front matter in no document, `status` empty or todo), and no approval or review fix
                of the current documents is pending
         documents=yes|no, round   of the current round: does it have a step document, and its number
         since=<date>|unknown   the committer date of this round's first commit (`commit`, not a later review
                fix): a tracker comment newer than it may be what came back
         last=<document>|none, last_branch, last_head   the newest 04-implementation-report.md or 01-change.md
                with a recorded commit: pull-request.py find takes it. none also when a round after it has
                neither a commit nor `commit: none`: nothing says where its work is
         action=<word>   with --text only: what the words after the key do, see below
open   Moves the documents and evidence/ of the current round to round-<n>/, their content unchanged, so their
       approvals and the links between them hold: the numbered files (01-*, 04b-*, 10-*, of any type),
       approved.md, and OLD_NAMES below. Every other file stays; with nothing to move there is no round-<n>/. A
       folder in DONE/ goes to IN-PROGRESS/. In the ticket file: `round` is the next number, `status: todo`, the
       size keys are empty, and "Size: <class>" in the Overrides becomes "Size (round <n>): <class>", which no
       longer applies. Prints archived, folder, ticket, round, result=opened. A failure puts everything back.
       round-<n>.partial/ is there from the first step to the last: the next open completes a killed run.
       Refuses when the ticket is not delivered, its file is missing or not UTF-8, or another folder of the
       board holds its key.
--reopened   the user's words say, in any language, that the ticket is reopened, came back or was returned. `open`
       then takes a ticket that is not delivered too, whatever it holds.

action   the one place that decides what the words after the key do. The user's word that a ticket is reopened wins
over every record. An empty --text is a usage error.
         new-round   open a round
         repeated    the ticket file holds these words already: go on as without text
         add         the round has just been opened: the words join what it has to do
         request     nothing is written yet: the words are what the round has to do
         ask         a new round, or a change to this one: only the user knows
       With --reopened: new-round. Except in a round from 2 on that is neither delivered nor stopped for good: repeated
       when its section quotes the words, else add when it has no step document.
       Without it, the first that applies: repeated when the ticket file quotes the words and the ticket is neither
       finished nor stopped for good; new-round when it is delivered; request when it has no step document; ask.
       Stopped for good: a run without text only repeats the stop. Rejected (`status: rejected`, or 02, 04 or
       01-change.md with `approval: rejected`), or 01-change.md with `status: failed`.
       Quoted: a whole quote of `## Round <n>`, in round 1 of User comments, is these words and no more. Upper case,
       spaces, line ends, quote marks, a ">" before a word and the ticket key do not count, nor the source that ends
       the quote: "(user, <date>[, <note>])" or "(comment <id>, <author>, <date>)", never another parenthesis.

Exit 0 done, 2 usage, 3 refused (reason=...), 4 failed (reason=...). Python 3 standard library only.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location(
    'doc_check', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'doc-check.py'))
dc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dc)

COLUMNS = ('TODO', 'IN-PROGRESS', 'DONE')
OLD_NAMES = ('functional-analysis', 'technical-analysis', 'technical-plan', 'plan', 'implementation',
             'implementation-report', 'verification', 'pr')
DOCUMENT = re.compile(r'\d\d[a-z]?-.*|(?:approved|%s)\.md' % '|'.join(OLD_NAMES))
LATE_DOCUMENT = re.compile(r'0[45][a-z]?-.*\.md|' + re.escape(dc.TRIVIAL_DOC))  # after the implementation
REPORTS = ('04-implementation-report.md', dc.TRIVIAL_DOC)
QUOTE_MARKS = dict.fromkeys(map(ord, '"\'`\u00b4\u00ab\u00bb\u2018\u2019\u201a\u201b\u201c\u201d\u201e\u201f\u2039\u203a'))
# The source at the end of a quote: (user, <date>[, <note>]) or (comment <id>, <author>, <date>). Author and note may
# hold commas and closed parentheses. Without a date it is a parenthesis of the words.
DATE, TEXT = r'\d+[-/.]\d+[-/.]\d+', r'(?:[^()]|\((?:[^()]|\([^()]*\))*\))*'
SOURCE = re.compile(r'\((?:user,\s*%s|comment\b[^,()]*,%s\b%s)%s\)\s*$' % (DATE, TEXT, DATE, TEXT), re.I)


def stop(code, reason):
    print('result=%s' % ('refused' if code == 3 else 'failed'))
    print('reason=%s' % reason)
    sys.exit(code)


def numbers(folder, name_re):
    found = (re.fullmatch(name_re, name) for name in os.listdir(folder) if os.path.isdir(os.path.join(folder, name)))
    return sorted(int(m.group(1)) for m in found if m)


def recorded(folder):
    """(document, front matter) of the report in this folder that records a commit; else (None, {}), or
    (None, {'commit': 'none'}) when one says that no file changed."""
    unchanged = {}
    for name in REPORTS:
        path = os.path.join(folder, name)
        fm = (dc.split_front_matter(dc.read(path))[0] or {}) if os.path.isfile(path) else {}
        if fm.get('commit') == 'none':
            unchanged = {'commit': 'none'}
        elif fm.get('commit'):
            return path, fm
    return None, unchanged


def approved_unchanged(folder):
    """True when the user approved, as it stands, a report in this folder that says that no file changed."""
    for name in REPORTS:
        path = os.path.join(folder, name)
        fm, sha, _ = dc.facts(path) if os.path.isfile(path) else (None, '', 0)
        if fm and fm.get('commit') == 'none' and fm.get('approval') == 'approved' and dc.approval_check(fm, sha) == 'match':
            return True
    return False


def pending(folder):
    """True when an approval of the current documents, or a fix of their review, is not settled."""
    for name in ('02-technical-plan.md', '05-pr.md') + REPORTS:
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            fm, sha, _ = dc.facts(path)
            asked = fm and fm.get('approval') and fm.get('status') != 'escalated'
            if asked and dc.approval_check(fm, sha) != 'match' or re.search('^State: fixes pending', dc.read(path), re.M):
                return True
    return False


def stopped_for_good(folder):
    """True when the user rejected a current document that has a gate, or the trivial change failed."""
    for name in ('02-technical-plan.md',) + REPORTS:
        path = os.path.join(folder, name)
        fm = (dc.split_front_matter(dc.read(path))[0] or {}) if os.path.isfile(path) else {}
        if fm.get('approval') == 'rejected' or name == dc.TRIVIAL_DOC and fm.get('status') == 'failed':
            return True
    return False


class Ticket:
    def __init__(self, folder):
        self.folder = os.path.realpath(folder)
        self.key = re.sub(r'^\d+-', '', os.path.basename(self.folder))
        self.file = os.path.join(self.folder, self.key + '.md')
        self.fm = (dc.split_front_matter(dc.read(self.file))[0] or {}) if os.path.isfile(self.file) else {}
        self.column = os.path.basename(os.path.dirname(self.folder))
        self.finished = self.fm.get('status') == 'done' or self.column == 'DONE'
        names = sorted(n for n in os.listdir(self.folder) if DOCUMENT.fullmatch(n) and n != self.key + '.md'
                       and not os.path.isdir(os.path.join(self.folder, n)))
        self.has_document = any(n.endswith('.md') for n in names)
        self.content = names + ['evidence'] * os.path.lexists(os.path.join(self.folder, 'evidence'))
        old = self.fm.get('status', '') in ('', 'todo') and any(map(LATE_DOCUMENT.fullmatch, names)) and not any(
            dc.facts(os.path.join(self.folder, n))[0] for n in names if n.endswith('.md'))
        done = recorded(self.folder)[0] or approved_unchanged(self.folder) or old
        self.delivered = self.finished or bool(done) and not pending(self.folder)
        self.stopped = self.fm.get('status') == 'rejected' or stopped_for_good(self.folder)
        self.archived, self.partial = (numbers(self.folder, 'round-([1-9]\\d*)' + end) for end in ('', r'\.partial'))
        self.number = dc.round_number(self.fm)
        # An archive that the ticket file does not count was made by hand: the documents here are the next round's.
        newest = self.archived[-1] + bool(self.content) if self.archived else 0
        self.round = self.partial[0] if self.partial else max(self.number, newest)

    def last(self):
        """(round, document, front matter) of the newest recorded commit, round '' at the top. The document is None
        without one, or when a round between it and the current one says nothing about a commit."""
        for n in ['', *range(self.round, 0, -1)]:
            if n != self.round or n in self.archived:
                path, fm = recorded(os.path.join(self.folder, n and 'round-%d' % n))
                if path or n and not fm:
                    return n, path, fm
        return '', None, {}


def bare(words, key):
    """The words without what the comparison of quotes ignores."""
    words = unicodedata.normalize('NFC', words).translate(QUOTE_MARKS)
    # On one line, the ">" of a quoted line looks like the one of "a > b": both go, on both sides of the comparison.
    words = re.sub(r'(?<!\S)>+', ' ', words)
    return ' '.join(re.sub(r'(?<![\w-])%s(?![\w-]):?' % re.escape(key), ' ', words, flags=re.I).casefold().split())


def quoted(t, words):
    """True when the ticket file has these words, already bare, as a whole quote of the current round."""
    if not os.path.isfile(t.file):
        return False
    heading = r'^## +Round +%d\b' % t.round if t.round > 1 else r'^## +(?:\d+\.\s*)?User comments\b'
    section = dc.sections_matching(dc.split_front_matter(dc.read(t.file))[1], re.compile(heading, re.I))
    # A quote ends at an empty line, at its source and where "> " starts. Words with an empty line: several in a row.
    quotes, last = [''], ''
    for line in section.split('\n'):
        mark = line.strip()[:1]
        if not mark or mark == '>' != last:
            quotes.append('')
        quotes[-1] += line + '\n'
        last = mark
        if SOURCE.search(line):
            quotes.append('')
    # Each quote without its source, and as it stands: the user may paste it whole.
    quotes = [{bare(SOURCE.sub('', q), t.key), bare(q, t.key)} for q in quotes if bare(q, t.key)]
    for i in range(len(quotes)):
        starts = {''}
        for q in quotes[i:]:
            starts = {s for s in ((a + ' ' + b).strip() for a in starts for b in q) if words.startswith(s)}
            if words in starts:
                return True
            if not starts:
                break
    return False


def action(t, words, reopened):
    """What the user's words after the key do; `reopened`: they say that the ticket came back."""
    if reopened:
        if t.round == 1 or t.delivered or t.stopped:
            return 'new-round'
        return 'repeated' if quoted(t, words) else 'new-round' if t.has_document else 'add'
    if not t.finished and not t.stopped and quoted(t, words):
        return 'repeated'
    return 'new-round' if t.delivered else 'ask' if t.has_document else 'request'


def check(t, words='', reopened=False):
    print('ticket=%s\ninterrupted=%s' % (t.file if os.path.isfile(t.file) else 'none', 'yes' if t.partial else 'no'))
    if t.partial:
        return
    n, path, fm = t.last()
    commit, since = fm.get('commit', ''), ''
    if n in ('', t.round) and re.fullmatch(r'[0-9a-f]{7,64}', commit):  # else this round committed nothing
        p = subprocess.run(['git', '-C', t.folder, 'show', '-s', '--format=%cI', commit + '^{commit}'],
                           capture_output=True, text=True)
        since = p.stdout.strip() if p.returncode == 0 else ''
    print('status=%s' % t.fm.get('status', ''))
    print('finished=%s\ndelivered=%s\ndocuments=%s' % tuple('yes' if x else 'no' for x in (
        t.finished, t.delivered, t.has_document)))
    print('round=%d' % t.round)
    print('since=%s' % (since or 'unknown'))
    print('last=%s\nlast_branch=%s\nlast_head=%s' % (path or 'none', fm.get('branch') or 'none', fm.get('head') or commit or 'none'))
    if words:
        print('action=%s' % action(t, words, reopened))


def with_keys(text, key, values):
    """The ticket file's text with these front matter keys set, in the file's line ending."""
    cr = '\r' if text.split('\n', 1)[0].endswith('\r') else ''
    if dc.split_front_matter(text)[0] is None:
        text = '\n'.join(line + cr for line in ('---', 'ticket: ' + key, '---', '')) + '\n' + text
    lines = text.split('\n')
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == '---')
    for name, value in values.items():
        line = ('%s: %s' % (name, value)).rstrip()
        at = next((i for i in range(1, end) if re.match(r'%s:' % name, lines[i])), None)
        if at is None:
            lines.insert(end, line + cr)
            end += 1
        else:
            lines[at] = line + ('\r' if lines[at].endswith('\r') else '')
    return '\n'.join(lines)


def size_overrides_marked(text, number):
    """The text with each "Size: <class>" that doc-check reads in the Overrides as "Size (round <number>): <class>"."""
    # Comments and other sections become spaces of the same length: what doc-check reads, at the same positions.
    lines, inside, fence = [], False, False
    for line in re.sub(r'<!--.*?-->', lambda m: ' ' * len(m[0]), text, flags=re.S).split('\n'):
        fence ^= line.lstrip().startswith('```')
        heading = not fence and line.startswith('## ')
        if heading:
            inside = bool(re.match(r'## +Overrides\b', line, re.I))
        lines.append(line if inside and not heading else ' ' * len(line))
    for m in reversed(list(dc.SIZE_OVERRIDE_RE.finditer('\n'.join(lines)))):
        end = m.start() + re.search('size', m[0], re.I).end()
        text = '%s (round %d)%s' % (text[:end], number, text[end:])
    return text


def replace(path, text):
    fd, tmp = tempfile.mkstemp(prefix='.new-round-', dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def open_round(t, reopened=False):
    if not (t.delivered or t.partial or reopened):
        stop(3, '%s is not delivered (status: %s): --reopened opens it, on the user\'s word' % (
            t.key, t.fm.get('status') or 'none'))
    folder, board = t.folder, os.path.dirname(os.path.dirname(t.folder))
    for column in COLUMNS if t.column in COLUMNS else ():
        place = os.path.join(board, column)
        for other in [os.path.join(place, n) for n in os.listdir(place)] if os.path.isdir(place) else ():
            if re.sub(r'^\d+-', '', os.path.basename(other)) == t.key and os.path.isdir(other) and not os.path.samefile(other, folder):
                stop(3, 'another folder holds %s: %s' % (t.key, other))
    try:
        with open(t.file, encoding='utf-8', newline='') as fh:
            text = fh.read()  # read before anything moves
    except (FileNotFoundError, UnicodeDecodeError) as exc:
        stop(3, '%s is missing or not UTF-8: %s' % (t.file, exc))
    done = []               # (function, arguments) that put a step back, the last step first

    def move(src, dst):
        if os.path.lexists(dst):
            raise OSError('%s already exists' % dst)
        os.rename(src, dst)
        done.insert(0, (os.rename, (dst, src)))

    archive = 'round-%d' % t.round
    marker = os.path.join(folder, archive + '.partial')  # until the last step, so that no killed run reads as a finished one
    try:
        if not t.partial:
            os.mkdir(marker)
            done.insert(0, (os.rmdir, (marker,)))
        for name in t.content:
            move(os.path.join(folder, name), os.path.join(marker, name))
        moved = sorted(os.listdir(marker))
        if t.column == 'DONE':
            folder = os.path.join(board, 'IN-PROGRESS', os.path.basename(folder))
            os.makedirs(os.path.dirname(folder), exist_ok=True)
            move(t.folder, folder)
        ticket, marker = (os.path.join(folder, os.path.basename(p)) for p in (t.file, marker))
        if t.number <= t.round:  # else the killed run wrote it
            replace(ticket, with_keys(size_overrides_marked(text, t.round), t.key, {
                'round': str(t.round + 1), 'status': 'todo', 'size': '', 'size_reason': '', 'size_set_by': ''}))
            done.insert(0, (replace, (ticket, text)))
        if moved:
            move(marker, os.path.join(folder, archive))
        else:
            os.rmdir(marker)
    except OSError as exc:
        left = 'everything is as it was'
        try:
            for undo, args in done:
                undo(*args)
        except OSError as again:
            left = 'NOT put back: %s' % again
        stop(4, '%s; %s' % (exc, left))
    print('archived=%s' % ('%s: %s' % (os.path.join(folder, archive), ', '.join(moved)) if moved else 'nothing'))
    print('folder=%s\nticket=%s\nround=%d\nresult=opened' % (folder, ticket, t.round + 1))


def usage(problem):
    sys.stderr.write('new-round: %s\n%s\n' % (problem, __doc__.split('\n\n')[1]))
    return 2


def main(argv):
    if len(argv) >= 2 and argv[1] in ('-h', '--help'):
        sys.stdout.write(__doc__)
        return 0
    command, rest, text = argv[1:2], argv[3:], None
    if command == ['check'] and '--text' in rest[:-1]:
        at = rest.index('--text')
        text = rest[at + 1]
        rest[at:at + 2] = []
    reopened = rest == ['--reopened'] and (command == ['open'] or text is not None)
    if len(argv) < 3 or command not in (['check'], ['open']) or rest and not reopened or not os.path.isdir(argv[2]):
        return usage('takes check or open, and one ticket folder')
    t = Ticket(argv[2])
    if command == ['open']:
        open_round(t, reopened)
        return 0
    words = bare(text or '', t.key)
    if text is not None and not words:
        return usage('--text needs the user\'s words')
    check(t, words, reopened)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
