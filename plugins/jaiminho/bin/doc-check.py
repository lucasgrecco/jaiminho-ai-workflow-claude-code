#!/usr/bin/env python3
"""doc-check: deterministic facts about ticket documents, for the jaiminho:workflow judge.

Usage:
  python3 doc-check.py doc <document.md> [--ticket <ticket file>]
  python3 doc-check.py folder <ticket folder> --size trivial|small|standard
  python3 doc-check.py tree <repository> [--rev <revision>] -- <file> [<file> ...]
  python3 doc-check.py claims <document.md> [<document.md> ...]
  python3 doc-check.py pr <05-pr.md|01-change.md> --size trivial|small|standard --repo <repository>
                          [--rev <commit>]
  python3 doc-check.py chat <ticket folder> [--text <the four chat lines>]   (stdin without --text)
  python3 doc-check.py size <ticket file> [--adapter <PROJECT.md>] [--text <tracker text>]
                            [--diff [--repo <repository>] [--base <revision>] [--expect <file> ...]
                             [--ignore <file> ...]]

doc     Front matter, body hash, approval state and word count of one document. Prints key=value:
          front_matter=yes|no, status, approval, approved_on, approval_sha256 (as recorded),
          body_sha256, approval_check, words, evidence_words, and ticket_check with --ticket.
        The body is the text below the front matter without the sections only the judge writes:
        a level-2 heading starting with Approval, Commit, Judge verification, Judge disposition,
        Claim audit (the verifier's, saved by the judge), Automated review or PR review (its older
        name), or a heading that is exactly "PR" (the PR text of 01-change.md, written after the
        approval) (an optional "N. " prefix is allowed) runs to the next level-2 heading. body_sha256
        is the sha256 of that body; words counts the words in it outside the "## Evidence" section;
        evidence_words counts that section. The caps are on the whole document: see folder.
        approval_check: match (approval approved or rejected, approved_on set, approval_sha256
        equal to body_sha256), mismatch (recorded hash differs: the body changed after the
        answer), missing (approved or rejected without approved_on or approval_sha256),
        pending (anything else).
        ticket_check (with --ticket, when the document records ticket_sha256): match or mismatch
        against the ticket file's body_sha256.
folder  Words per document against the caps of documents.md. Every word below the front matter
        counts (tables, evidence rows, the judge's and the verifier's sections), except the
        "Automated review" section and, in 01-change.md, its "Change" section (one row per file)
        and its "PR" section (pr checks that text).
        At most, small: 01 400, 02 500, 03 300, 04 700, and 5 evidence files. Standard: 01 500,
        02 800, 03 600, 04 800. Trivial: 01-change.md 200. Prints one line per item and
        budget=ok|over. Exit 0 either way.
tree    sha256 over the content of the named files (path, then content; a missing file counts as
        absent), in the working tree or, with --rev, at that revision. Compares what the user
        approved at gate 5 with what the commit holds.
claims  The claim form of documents.md, checked mechanically. A factual statement carries an
        evidence reference [E<n>] (or [J<n>] for the judge's own checks; [E1, E2] cites two)
        resolving to a row of an evidence table in the same document, a table whose header starts
        | ID | Kind | Source | Result |; or it sits in the section "Inferred, not verified" and
        starts with "Inferred:" or "Not verified:"; or it is quoted ("> " block quote or double
        quotes). Prints one line per flag, "<file>:<line>: <flag>: <message>", then a summary
        line per file ending claims=ok|flagged. Flags:
          orphan_ref         a reference with no row
          unused_row         an E<n> row that nothing cites
          bad_row            a row whose ID, Kind (file, cmd, http, browser, tool), Source (file:
                             path:line; http and browser: a URL; cmd and tool: the call) or Result
                             is missing
          duplicate_row      the same ID twice
          no_evidence_table  no "## Evidence" section holding such a table
          inferred_unmarked  an entry of "Inferred, not verified" that does not start with
                             "Inferred:" or "Not verified:" (or "None")
          trigger            a trigger phrase (TRIGGERS below) outside the Inferred section, quotes,
                             code and evidence tables, on a sentence with no reference
        A trigger flag is answered, and no longer open, by a line in the document such as
          - Flag answered: "because" in "<words copied from the flagged sentence>": <reason>.
        A table row is one statement. A verifier's report saved verbatim (from "# Verification:"
        to the next "## Judge disposition", numbered or Evidence heading, or a "## Claim audit"
        section) is the verifier's text: not scanned. The judge's sections are scanned.
        The PR text (Title and Description of 05-pr.md, the "## PR" section of 01-change.md) is not
        scanned: pr checks it. The script flags; the judge decides. Exit 1 when a flag is open, 0
        otherwise.
pr      The PR text, checked against the commit --rev (default HEAD). Its words, URLs left out, are
        at most 40 (trivial), 80 (small) or 150 (standard). Flags: pr_title and pr_description
        (missing), pr_over, pr_bullets (not 1 to 3 before "For QA"), pr_ticket (neither the ticket key
        nor a URL), pr_reference ([E<n>] or [J<n>]), pr_table, pr_section (a section that does not
        belong in 05-pr.md, or a heading inside the text), pr_file (a file named that the commit does
        not change). Prints pr=ok|flagged. Exit 1 when flagged.
chat    The four-line chat output of the workflow, before it is printed. Flags: chat_lines (not
        four lines), chat_ticket (the first line does not start with the key and, in parentheses, the
        round from 2 on and the size once recorded: "ABC-1 (round 2, small):"), rechecked_unknown (the
        second line names a J<n> that is not a row of that document's "Judge verification" table; name
        checks as "<document number> J<n>", e.g. "02 J1-J3"), rechecked_unnamed (the second line names no
        J<n> and is more than three words, e.g. not "nothing"), trigger (as in claims; a sentence
        starting "Inferred:" or "Not verified:", or naming a J<n> or [E<n>], is not flagged). Exit 1 when
        flagged.
size    Facts the judge uses to set a ticket's size (trivial, small, standard). It reports; the judge
        decides from the expected diff and its risk. Read from the ticket file: the title, Source of
        truth, User comments and any section whose heading starts with Requirement, Description or
        Acceptance criteria (HTML comments left out), plus --text (the tracker description and
        acceptance criteria). From round 2 on (`round` in the front matter) only the section "## Round <n>"
        of the current round is read: the rest, --text included, belongs to the earlier rounds. Prints:
          round=<n>          1 when the front matter has none
          requirement_text=yes|no     no: User comments, Requirement, Description, Acceptance
                             criteria and --text (from round 2 on, the round's section) hold no word; the
                             workflow stops on it
          override_size      the Overrides line "Size: trivial|small|standard", or none
          recorded_size, recorded_set_by   the ticket front matter size and size_set_by, or none
          hints=<fact; ...>  what the text mentions, never a reason to refuse a class:
                             requirement_words, files and assets named, how many exact values
                             (colours, lengths, tag ids, `code`, quoted strings), from_to (a "from X
                             to Y" form), design_links, risk_words (SIZE_TRIGGERS below: migration,
                             schema, permission, composer, test ...) and vague_words (VAGUE below)
        With --adapter:
          allowed_sizes=<class,...>   every class the judge may set without the user. The Workflow options
                             row "Smallest size without asking" (trivial when absent; its older name
                             "Largest size without asking" is still read) names the lightest one, and
                             "Trivial path: no" takes trivial out. The heavier wins when rows disagree.
                             A line "<row>: <value>" in the ticket's Overrides replaces the adapter's row.
                             Case and repeated spaces in the names do not matter.
          adapter_problem=<sentence>   a row of the adapter with an invalid value, which forbids the most (every
                             class but standard, or trivial for "Trivial path"), or with a near-miss name
          override_problem=<sentence>  a line "<name>: <value>" of the ticket's Overrides with a near-miss
                             name, or a right one with an invalid value. A near miss holds "trivial"; or
                             "size" and a word of SIZE_BOUNDS (smallest, minimum, max ...); or it is "size"
                             alone, in the plural or of the ticket. The size of something else is none
                             (meant_size_row), nor is "Size (round <n>)". It never relaxes a row: it takes trivial out, and all but
                             standard when it means the size row without a class
          size_check=ok|not-allowed|none   not-allowed: the recorded size is not in allowed_sizes and is not
                             the user's (size_set_by: user, or the Override names it). none: no size recorded
          size_line=<text>   once a size is recorded, the line that a hook shows: "<KEY>[ (round <n>)]: size
                             <class> (<judge|user>): <size_reason>." and each problem above
        With --diff (after the change), the working tree of --repo (default: the current directory)
        against --base (default HEAD), untracked files included:
          diff_files, diff_added, diff_deleted, diff_lines (added + deleted),
          diff_file=<path> added=<n> deleted=<n>: the plain name, never quoted; a rename is two
          lines, the old name and the new one;
          untracked=<list|none>  the untracked files, a folder that is wholly untracked as "name/".
        --ignore, written as --expect is, names untracked files or folders that are not part of the
        change (the user's: the untracked= line from before the change): they are not printed or
        counted. It never hides a tracked file.
        With --expect too (the expected files, relative to the repository top, separated by spaces
        or commas, after the ticket file):
          unexpected_files=<list|none>    changed files that --expect does not name
          trivial_diff=ok|unexpected|empty (empty: nothing changed).
        Exit 0, 3 on size_check=not-allowed, or 2 on usage errors (a --diff outside a git repository included).

Read-only. Python 3 standard library only. Exit 2 on usage errors.
"""
import hashlib
import os
import re
import subprocess
import sys

JUDGE_SECTIONS = re.compile(r'^## +(?:\d+\.\s*)?(Approval|Commit|Judge verification|Judge disposition|Claim audit|Automated review|PR review|PR(?=\s*$))\b', re.I)
EVIDENCE_SECTION = re.compile(r'^## +(?:\d+\.\s*)?Evidence\s*$', re.I)
PR_SECTION = re.compile(r'^## +(?:\d+\.\s*)?PR\s*$', re.I)
WORD = re.compile(r"[A-Za-z0-9_]+(?:['’.\-][A-Za-z0-9_]+)*")
CAPS = {  # size -> document name prefix -> words of the whole document, at most
    'small': {'01-': 400, '02-': 500, '03-': 300, '04-': 700},
    'standard': {'01-': 500, '02-': 800, '03-': 600, '04-': 800},
}
UNCAPPED_SECTION = re.compile(r'^## +(?:\d+\.\s*)?(?:Automated review|PR review)\b', re.I)
UNCAPPED_TRIVIAL = re.compile(r'^## +(?:\d+\.\s*)?(?:Change|PR)\s*$', re.I)  # in 01-change.md
EVIDENCE_MAX = 5      # files in evidence/ of a small ticket, at most
TRIVIAL_DOC = '01-change.md'
TRIVIAL_MAX = 200     # words of 01-change.md, at most
PR_MAX = {'trivial': 40, 'small': 80, 'standard': 150}  # words of the PR text, at most
PR_BULLETS_MAX = 3
PR_DOC_SECTIONS = re.compile(r'^## +(Title|Description|Judge verification|Automated review)\s*$', re.I)


def usage(msg):
    sys.stderr.write('doc-check: %s\n%s\n' % (msg, __doc__.split('\n\n')[1]))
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


def split_evidence(text):
    """(text without the "## Evidence" section, that section). Headings inside code fences do not count."""
    prose, evidence, inside, fence = [], [], False, False
    for line in text.split('\n'):
        if line.lstrip().startswith('```'):
            fence = not fence
        if not fence and line.startswith('## '):
            inside = bool(EVIDENCE_SECTION.match(line))
        (evidence if inside else prose).append(line)
    return '\n'.join(prose), '\n'.join(evidence)


def facts(path, with_evidence=False):
    """Front matter, body hash and prose word count. The hash covers the whole author body, the
    Evidence section included; the word count leaves that section out."""
    fm, body = split_front_matter(read(path))
    text = author_body(body)
    prose, evidence = split_evidence(text)
    out = (fm, hashlib.sha256(text.encode('utf-8')).hexdigest(), len(WORD.findall(prose)))
    return out + (len(WORD.findall(evidence)),) if with_evidence else out


def approval_check(fm, sha):
    """match, mismatch, missing or pending: the recorded approval against the hash of the body."""
    if fm.get('approval') not in ('approved', 'rejected'):
        return 'pending'
    if not fm.get('approved_on') or not fm.get('approval_sha256'):
        return 'missing'
    return 'match' if fm['approval_sha256'] == sha else 'mismatch'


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
    fm, sha, words, ev_words = facts(args[0], with_evidence=True)
    f = fm or {}
    print('file=%s' % args[0])
    print('front_matter=%s' % ('yes' if fm is not None else 'no'))
    for key in ('status', 'approval', 'approved_on'):
        print('%s=%s' % (key, f.get(key, '')))
    print('approval_sha256=%s' % f.get('approval_sha256', ''))
    print('body_sha256=%s' % sha)
    print('approval_check=%s' % approval_check(f, sha))
    print('words=%d' % words)
    print('evidence_words=%d' % ev_words)
    if ticket is not None and f.get('ticket_sha256'):
        _, tsha, _ = facts(ticket)
        print('ticket_sha256=%s' % f['ticket_sha256'])
        print('ticket_check=%s' % ('match' if tsha == f['ticket_sha256'] else 'mismatch'))
    return 0


def section_text(text, heading_re):
    """The lines of the level-2 section whose heading matches, without the heading. Code fences are
    respected."""
    out, inside, fence = [], False, False
    for line in text.split('\n'):
        if line.lstrip().startswith('```'):
            fence = not fence
        if not fence and line.startswith('## '):
            inside = bool(heading_re.match(line))
            continue
        if inside:
            out.append(line)
    return '\n'.join(out)


def file_list(value):
    """The names of a comma separated `files` value."""
    return [f for f in (x.strip().strip('`') for x in value.split(',')) if f]


def capped_words(path):
    """Words of the document below its front matter, without the sections no cap covers."""
    _, body = split_front_matter(read(path))
    trivial = os.path.basename(path) == TRIVIAL_DOC
    out, skip, fence = [], False, False
    for line in body.split('\n'):
        if line.lstrip().startswith('```'):
            fence = not fence
        if not fence and line.startswith('## '):
            skip = bool(UNCAPPED_SECTION.match(line) or (trivial and UNCAPPED_TRIVIAL.match(line)))
        if not skip:
            out.append(line)
    return len(WORD.findall('\n'.join(out)))


def cmd_folder(args):
    size = None
    if '--size' in args:
        i = args.index('--size')
        size = args[i + 1] if i + 1 < len(args) else None
        args = args[:i] + args[i + 2:]
    if len(args) != 1 or size not in SIZE_CLASSES:
        usage('folder takes one ticket folder and --size trivial|small|standard')
    folder = args[0]
    if not os.path.isdir(folder):
        usage('%s is not a directory' % folder)
    n, over = 0, False
    for _, _, names in os.walk(os.path.join(folder, 'evidence')):
        n += len(names)
    items = []
    for name in sorted(os.listdir(folder)):
        if not re.match(r'^0\d-.*\.md$', name):
            continue
        words = capped_words(os.path.join(folder, name))
        if name == TRIVIAL_DOC:
            cap = TRIVIAL_MAX if size == 'trivial' else None
        else:
            cap = CAPS.get(size, {}).get(name[:3])
        items.append(('doc=%s words=%d' % (name, words), words, cap))
    items.append(('evidence_files=%d' % n, n, EVIDENCE_MAX if size == 'small' else None))
    for label, count, cap in items:
        bad = cap is not None and count > cap
        over |= bad
        print('%s budget=%s over=%s' % (label, '-' if cap is None else 'at most %d' % cap, 'yes' if bad else 'no'))
    print('budget=%s' % ('over' if over else 'ok'))
    return 0


def tree_hash(repo, files, rev=None):
    """(sha256 over the named files, [(file, present|absent)]), in the working tree or at rev."""
    h, states = hashlib.sha256(), []
    for rel in sorted(set(files)):
        if rev:
            p = subprocess.run(['git', '-C', repo, 'show', '%s:%s' % (rev, rel)], capture_output=True)
            data = p.stdout if p.returncode == 0 else None
        else:
            path = os.path.join(repo, rel)
            data = open(path, 'rb').read() if os.path.isfile(path) else None
        h.update(rel.encode('utf-8') + b'\0')
        h.update(b'absent\0' if data is None else b'present\0' + hashlib.sha256(data).digest())
        states.append((rel, 'absent' if data is None else 'present'))
    return h.hexdigest(), states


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
    digest, states = tree_hash(head[0], files, rev)
    for rel, state in states:
        print('file=%s state=%s' % (rel, state))
    print('tree_sha256=%s' % digest)
    return 0


# ---------------------------------------------------------------- claims

# Trigger phrases: words that usually carry a claim about causes, history or other work. Data, not
# shipped prose: the Portuguese forms are matched in Portuguese documents and chat.
TRIGGERS = (
    ('known', r'known'),
    ('already', r'already'),
    ('separate ticket', r'separate tickets?'),
    ('not caused by', r'not caused by'),
    ('unrelated', r'unrelated'),
    ('caused by', r'caused by'),
    ('because', r'because'),
    ('since version', r'since version'),
    ('pre-existing', r'pre-?existing'),
    ('as expected', r'as expected'),
    ('should work', r'should work'),
    ('will be fixed', r'will be fixed'),
    ('conhecido', r'conhecid[oa]s?'),
    ('já existe', r'já existem?'),
    ('outro ticket', r'outros? tickets?'),
    ('não é causado', r'não é causad[oa]'),
    ('não relacionado', r'não relacionad[oa]s?'),
    ('causado por', r'causad[oa]s? por'),
    ('pré-existente', r'pré-?existentes?'),
)
TRIGGER_RE = [(name, re.compile(r'(?<!\w)' + pat + r'(?!\w)', re.I)) for name, pat in TRIGGERS]
REF_RE = re.compile(r'\[\s*([EJ]\d+(?:\s*,\s*[EJ]\d+)*)\s*\]')
ID_RE = re.compile(r'^[EJ]\d+$')
KINDS = ('file', 'cmd', 'http', 'browser', 'tool')
EVIDENCE_HEADER = ('id', 'kind', 'source', 'result')
INFERRED_HEADING = re.compile(r'^(#{2,4}) +(?:\d+\.\s*)?Inferred, not verified\b', re.I)
JUDGE_VERIFICATION = re.compile(r'^## +(?:\d+\.\s*)?Judge verification\b', re.I)
VERIFIER_START = re.compile(r'^# +Verification:')
VERIFIER_END = re.compile(r'^## +(?:\d+\.|Judge disposition\b|Judge verification\b|Evidence\s*$)', re.I)
CLAIM_AUDIT = re.compile(r'^## +(?:\d+\.\s*)?Claim audit\b', re.I)
MARK_RE = re.compile(r'^(?:[-*+]\s+|\d+[.)]\s+)?[*_]*(Inferred|Not verified)[*_]*\s*:', re.I)
NONE_RE = re.compile(r'^(?:[-*+]\s+)?(?:none|not applicable\b.*)\.?$', re.I)
ANSWER_RE = re.compile(r'Flag answered:\s*["“]([^"”]+)["”]\s+in\s+["“]([^"”]+)["”]', re.I)
PLACEHOLDER = ('', '-', '—', 'none', 'n/a', 'na', 'unknown', 'tbd', 'todo', '?', '...', '…')
LIST_ITEM = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+')
ABBREV = re.compile(r'\b(e\.g|i\.e|etc|vs|cf|approx)\.', re.I)


def norm(text):
    return re.sub(r'\s+', ' ', re.sub(r'[`*_]', '', text)).strip().lower()


def mask(text):
    """Replace inline code and double-quoted text with placeholders. Returns (masked, pieces)."""
    pieces = []

    def keep(m):
        pieces.append(m.group(0))
        return '\x00%d\x00' % (len(pieces) - 1)
    text = re.sub(r'`[^`\n]*`', keep, text)
    text = re.sub(r'"[^"\n]*"|“[^”\n]*”', keep, text)
    return text, pieces


def unmask(text, pieces):
    return re.sub(r'\x00(\d+)\x00', lambda m: pieces[int(m.group(1))], text)


def sentences(text):
    """Split prose into sentences, on masked text, keeping a reference that trails the period with
    its sentence."""
    protected = ABBREV.sub(lambda m: m.group(1) + '\x01', text)
    parts = [p for p in re.split(r'(?<=[.!?])\s+', protected) if p.strip()]
    out = []
    for p in parts:
        p = p.replace('\x01', '.')
        if out and re.fullmatch(r'(?:\[\s*[EJ]\d+(?:\s*,\s*[EJ]\d+)*\s*\]\s*)+[.]?', p.strip()):
            out[-1] += ' ' + p
        else:
            out.append(p)
    return out


def refs_in(text):
    ids = []
    for m in REF_RE.finditer(text):
        ids.extend(x.strip() for x in m.group(1).split(','))
    return ids


def triggers_in(masked):
    """Trigger phrases in masked text, longest match first, no phrase inside a longer one."""
    hits = []
    for name, rx in TRIGGER_RE:
        for m in rx.finditer(masked):
            hits.append((m.start(), m.end(), name))
    hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    kept = []
    for h in hits:
        if not any(k[0] <= h[0] and h[1] <= k[1] for k in kept):
            kept.append(h)
    return [h[2] for h in kept]


def split_cells(line):
    body = line.strip()
    if body.startswith('|'):
        body = body[1:]
    if body.endswith('|') and not body.endswith('\\|'):
        body = body[:-1]
    return [c.strip() for c in re.split(r'(?<!\\)\|', body)]


def is_separator(line):
    return bool(re.fullmatch(r'\|?(\s*:?-{3,}:?\s*\|)+\s*:?-*:?\s*', line.strip()))


def parse_units(text, pr_doc=False):
    """Walk a document. Returns units (dicts: kind prose|row|evrow, line, text, section, region) and
    the evidence rows. region: body, inferred, verifier, pr (the PR text). Front matter, code fences, HTML
    comments and headings are not units."""
    lines = text.split('\n')
    start = 0
    if lines and lines[0].strip() == '---':
        for i in range(1, len(lines)):
            if lines[i].strip() == '---':
                start = i + 1
                break
    units, rows = [], []
    section, h2, inferred_level, verifier, claim_audit = '', '', None, False, False
    fence, comment = False, False
    cur = None  # the prose unit being built
    table_header = None

    def flush():
        nonlocal cur
        if cur is not None:
            units.append(cur)
            cur = None

    for idx in range(start, len(lines)):
        raw = lines[idx]
        ln = idx + 1
        stripped = raw.strip()
        if stripped.startswith('```') or stripped.startswith('~~~'):
            flush()
            fence = not fence
            continue
        if fence:
            continue
        # HTML comments, possibly over several lines.
        line, out, i = raw, [], 0
        while i < len(line):
            if comment:
                end = line.find('-->', i)
                if end == -1:
                    i = len(line)
                else:
                    comment, i = False, end + 3
            else:
                begin = line.find('<!--', i)
                if begin == -1:
                    out.append(line[i:])
                    i = len(line)
                else:
                    out.append(line[i:begin])
                    comment, i = True, begin + 4
        line = ''.join(out)
        stripped = line.strip()
        if not stripped:
            flush()
            table_header = None
            continue
        heading = re.match(r'^(#{1,6}) +(.*)$', line)
        if heading:
            flush()
            table_header = None
            level = len(heading.group(1))
            if VERIFIER_START.match(line):
                verifier = True
            elif level == 2:
                if verifier and VERIFIER_END.match(line):
                    verifier = False
                claim_audit = bool(CLAIM_AUDIT.match(line))
                h2 = heading.group(2).strip()
            if inferred_level is not None and level <= inferred_level:
                inferred_level = None
            m = INFERRED_HEADING.match(line)
            if m:
                inferred_level = len(m.group(1))
            section = heading.group(2).strip()
            continue
        pr_text = PR_SECTION.match('## ' + h2) or (pr_doc and h2.lower() in ('title', 'description'))
        region = 'verifier' if (verifier or claim_audit) else 'pr' if pr_text else ('inferred' if inferred_level is not None else 'body')
        if stripped.startswith('>'):
            flush()
            continue  # quoted text
        if stripped.startswith('|'):
            flush()
            cells = split_cells(line)
            if is_separator(line):
                continue
            nxt = lines[idx + 1] if idx + 1 < len(lines) else ''
            if table_header is None:
                table_header = [c.lower() for c in cells]
                if is_separator(nxt):
                    continue  # a header row
            if tuple(table_header[:4]) == EVIDENCE_HEADER:
                rows.append({'line': ln, 'cells': cells, 'section': h2, 'region': region,
                             'text': ' | '.join(cells)})
                units.append({'kind': 'evrow', 'line': ln, 'text': ' | '.join(cells[4:]),
                              'section': section, 'region': region})
            else:
                units.append({'kind': 'row', 'line': ln, 'text': ' | '.join(cells),
                              'section': section, 'region': region})
            continue
        table_header = None
        if LIST_ITEM.match(line) or cur is None or cur['region'] != region:
            flush()
            cur = {'kind': 'prose', 'line': ln, 'text': stripped, 'section': section, 'region': region}
        else:
            cur['text'] += ' ' + stripped
    flush()
    return units, rows


def check_row(row):
    """Problems of one evidence row, as messages."""
    cells = row['cells'] + [''] * 4
    rid, kind, source, result = (re.sub(r'[`*]', '', cells[0]).strip(), cells[1].strip().lower(),
                                 cells[2].strip(), cells[3].strip())
    bad = []
    if not ID_RE.match(rid):
        bad.append("ID '%s' is not E<n> or J<n>" % rid)
    if kind not in KINDS:
        bad.append("Kind '%s' is not one of %s" % (cells[1].strip(), ', '.join(KINDS)))
    src = re.sub(r'[`*]', '', source).strip()
    if src.lower() in PLACEHOLDER:
        bad.append('no Source: the path:line, command, URL or tool call that was run or read')
    elif kind == 'file' and not re.search(r'[^\s:]+:\d+', src):
        bad.append("Source '%s' of a file row needs path:line" % src)
    elif kind in ('http', 'browser') and not re.search(r'https?://', src):
        bad.append("Source '%s' of a %s row needs the URL" % (src, kind))
    if re.sub(r'[`*]', '', result).strip().lower() in PLACEHOLDER:
        bad.append('no Result: the output lines that prove the claim, or the evidence/ file')
    return rid, bad


def claims_file(path):
    """Flags for one document: list of (line, flag, message, open)."""
    text = read(path)
    pr_doc = os.path.basename(path).startswith('05-')
    units, rows = parse_units(text, pr_doc)
    flags = []
    ids = {}
    has_evidence_section = False
    for row in rows:
        rid, bad = check_row(row)
        if EVIDENCE_SECTION.match('## ' + row['section']):
            has_evidence_section = True
        if row['region'] == 'verifier':
            continue
        for msg in bad:
            flags.append((row['line'], 'bad_row', msg, True))
        if ID_RE.match(rid):
            if rid in ids:
                flags.append((row['line'], 'duplicate_row', '%s is already a row at line %d' % (rid, ids[rid]), True))
            else:
                ids[rid] = row['line']
    if not has_evidence_section and not pr_doc:
        flags.append((1, 'no_evidence_table', 'no "## Evidence" section with a | ID | Kind | Source | Result | table', True))
    answers = [(norm(a), norm(b)) for a, b in ANSWER_RE.findall(text)]
    cited = set()
    for u in units:
        if u['region'] in ('verifier', 'pr'):
            continue
        masked, pieces = mask(u['text'])
        for rid in refs_in(masked):
            cited.add(rid)
            if rid not in ids:
                flags.append((u['line'], 'orphan_ref', '[%s] has no row in an evidence table of this document' % rid, True))
        if u['kind'] == 'evrow':
            continue
        if u['region'] == 'inferred':
            if not MARK_RE.match(u['text']) and not NONE_RE.match(u['text'].strip('| ')):
                flags.append((u['line'], 'inferred_unmarked', 'entry of "Inferred, not verified" must start with "Inferred:" or "Not verified:": %s' % u['text'][:120], True))
            continue
        parts = [masked] if u['kind'] == 'row' else sentences(masked)
        for s in parts:
            if refs_in(s):
                continue
            restored = unmask(s, pieces)
            for name in triggers_in(s):
                answered = any(name in a or a in name for a, frag in answers
                               if frag and frag in norm(restored))
                flags.append((u['line'], 'trigger',
                              '"%s" outside "Inferred, not verified" with no [E<n>] on the sentence (section "%s"): %s'
                              % (name, u['section'], restored.strip()[:160]), not answered))
    for rid, ln in sorted(ids.items(), key=lambda x: x[1]):
        if rid.startswith('E') and rid not in cited:
            flags.append((ln, 'unused_row', '%s is a row that no statement cites' % rid, True))
    return flags, len(ids), len(cited)


def cmd_claims(args):
    if not args:
        usage('claims takes at least one document')
    status = 0
    for path in args:
        if not os.path.isfile(path):
            usage('%s is not a file' % path)
        flags, nrows, nrefs = claims_file(path)
        counts = {}
        for ln, flag, msg, is_open in sorted(flags):
            key = flag if is_open else flag + '_answered'
            counts[key] = counts.get(key, 0) + 1
            print('%s:%d: %s%s: %s' % (path, ln, flag, '' if is_open else ' answered', msg))
        open_n = sum(1 for f in flags if f[3])
        status = 1 if open_n else status
        print('file=%s rows=%d cited=%d orphan_refs=%d unused_rows=%d bad_rows=%d duplicate_rows=%d '
              'no_evidence_table=%d inferred_unmarked=%d triggers_open=%d triggers_answered=%d claims=%s'
              % (path, nrows, nrefs, counts.get('orphan_ref', 0), counts.get('unused_row', 0),
                 counts.get('bad_row', 0), counts.get('duplicate_row', 0), counts.get('no_evidence_table', 0),
                 counts.get('inferred_unmarked', 0), counts.get('trigger', 0), counts.get('trigger_answered', 0),
                 'flagged' if open_n else 'ok'))
    return status


def judge_rows(folder):
    """{document number: set of J ids} from the "Judge verification" tables of the ticket folder."""
    out = {}
    for name in sorted(os.listdir(folder)):
        m = re.match(r'^0(\d)-.*\.md$', name)
        if not m:
            continue
        _, rows = parse_units(read(os.path.join(folder, name)))
        for row in rows:
            rid = re.sub(r'[`*]', '', row['cells'][0]).strip()
            if rid.startswith('J') and JUDGE_VERIFICATION.match('## ' + row['section']):
                out.setdefault(m.group(1), set()).add(rid)
    return out


def round_number(fm):
    return int(fm['round']) if re.fullmatch(r'[1-9]\d*', fm.get('round', '')) else 1


def ticket_label(key, number, size=''):
    """How a chat line names the ticket: ABC-1, ABC-1 (small), ABC-1 (round 2) or ABC-1 (round 2, small)."""
    known = ['round %d' % number] * (number > 1) + [size] * bool(size)
    return key + (' (%s)' % ', '.join(known) if known else '')


def cmd_chat(args):
    text = None
    if '--text' in args:
        i = args.index('--text')
        if i + 1 >= len(args):
            usage('--text needs the chat text')
        text = args[i + 1]
        args = args[:i] + args[i + 2:]
    if len(args) != 1 or not os.path.isdir(args[0]):
        usage('chat takes one ticket folder')
    if text is None:
        text = sys.stdin.read()
    lines = [l.strip() for l in text.strip('\n').split('\n') if l.strip()]
    flags = []
    if len(lines) != 4:
        flags.append((0, 'chat_lines', 'the chat output is %d lines, expected 4' % len(lines)))
    key = re.sub(r'^\d+-', '', os.path.basename(os.path.realpath(args[0])))
    ticket = os.path.join(args[0], key + '.md')
    fm = (split_front_matter(read(ticket))[0] or {}) if os.path.isfile(ticket) else {}
    start = ticket_label(key, round_number(fm), fm.get('size')) + ':'
    if not lines or not lines[0].startswith(start):
        flags.append((1, 'chat_ticket', 'the first line starts "%s"' % start))
    known = judge_rows(args[0])
    if len(lines) >= 2:
        body = lines[1].split(':', 1)[1] if ':' in lines[1] else lines[1]
        doc, named = None, 0
        for m in re.finditer(r'\b0([1-7])\b|\bJ(\d+)(?:\s*[-–]\s*J?(\d+))?\b', body):
            if m.group(1):
                doc = m.group(1)
                continue
            lo = int(m.group(2))
            hi = int(m.group(3)) if m.group(3) else lo
            for n in range(lo, max(lo, hi) + 1):
                named += 1
                rid = 'J%d' % n
                if doc is None:
                    flags.append((2, 'rechecked_unknown', '%s is named without its document number (write "0N J<n>")' % rid))
                elif rid not in known.get(doc, set()):
                    flags.append((2, 'rechecked_unknown', '0%s %s is not a row of the Judge verification table of 0%s' % (doc, rid, doc)))
        if not named and len(WORD.findall(body)) > 3:
            flags.append((2, 'rechecked_unnamed', 'the re-checked line names no J<n> of a Judge verification table: %s' % body.strip()[:120]))
    for n, line in enumerate(lines[:3], 1):
        masked, pieces = mask(line)
        for s in sentences(masked):
            plain = re.sub(r'^[^:]{1,40}:\s*', '', s) if n > 1 else s
            if MARK_RE.match(s) or MARK_RE.match(plain) or refs_in(s) or re.search(r'\bJ\d+\b', s):
                continue
            for name in triggers_in(s):
                flags.append((n, 'trigger', '"%s" with no J<n> or [E<n>] and not marked Inferred: or Not verified:: %s'
                              % (name, unmask(s, pieces).strip()[:160])))
    for n, flag, msg in flags:
        print('line %d: %s: %s' % (n, flag, msg))
    print('lines=%d rechecked_rows_known=%d chat=%s' % (len(lines), sum(len(v) for v in known.values()),
                                                        'flagged' if flags else 'ok'))
    return 1 if flags else 0


# ---------------------------------------------------------------- size

# Words that may point at a risk (schema, dependency, access, security, data or content model) or at
# logic. Hints for the judge, never a verdict. Data, not shipped prose: English and Portuguese forms,
# matched as whole words.
SIZE_TRIGGERS = (
    ('migration', r'migrat\w*|migra(?:ção|ções|r)'),
    ('schema', r'schemas?|esquemas?'),
    ('database', r'databases?|banco de dados|sql'),
    ('update hook', r'update hooks?|hook_update_n|hook_update_\d+|post_update\w*'),
    ('install hook', r'hook_install|hook_schema'),
    ('content model', r'content (?:types?|models?)|field storage|entity types?|tipos? de conteúdo'),
    ('config import', r'config(?:uration)? import|drush cim|cim'),
    ('permission', r'permissions?|permiss(?:ão|ões)'),
    ('access', r'access control|access rules?|roles?|controle de acesso'),
    ('authentication', r'authenticat\w*|authori[sz]\w*|oauth|sso|login|logout|passwords?|senhas?'),
    ('security', r'security|vulnerab\w*|cve-[\d-]+|xss|csrf|injection|segurança'),
    ('composer', r'composer'),
    ('dependency', r'dependenc(?:y|ies)|dependênci\w*|npm install|yarn add|package\.json|upgrade'),
    ('logic', r'functions?|methods?|raises?|exceptions?|validat\w*|conditions?|algorithms?|endpoints?|queries|query|cron'),
    ('test', r'tests?|testes?'),
)
VAGUE = (
    ('improve', r'improve\w*|melhor\w*'),
    ('nicer', r'nicer|better|prettier|cleaner|bonit\w*'),
    ('modern', r'modern\w*'),
    ('maybe', r'maybe|perhaps|probably|talvez|provavelmente'),
    ('something', r'something|somehow|algo|alguma coisa'),
    ('like the design', r'like the design|as in the design|como no design'),
    ('etc', r'etc'),
)
SIZE_TRIGGER_RE = [(n, re.compile(r'(?<![\w-])(?:' + p + r')(?![\w-])', re.I)) for n, p in SIZE_TRIGGERS]
VAGUE_RE = [(n, re.compile(r'(?<![\w-])(?:' + p + r')(?![\w-])', re.I)) for n, p in VAGUE]
CODE_EXT = ('css', 'scss', 'sass', 'less', 'js', 'mjs', 'cjs', 'ts', 'tsx', 'jsx', 'vue', 'svelte', 'php',
            'module', 'install', 'theme', 'inc', 'twig', 'html', 'htm', 'yml', 'yaml', 'json', 'xml', 'toml',
            'ini', 'conf', 'py', 'rb', 'go', 'java', 'kt', 'swift', 'c', 'h', 'cpp', 'cs', 'sh', 'md', 'txt',
            'sql', 'liquid', 'njk', 'hbs', 'ejs', 'erb', 'env', 'lock')
ASSET_EXT = ('png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'ico', 'avif', 'bmp', 'tif', 'tiff', 'mp4', 'webm',
             'mov', 'mp3', 'wav', 'pdf', 'woff', 'woff2', 'ttf', 'otf', 'eot')
PATH_RE = re.compile(r'(?<![\w/.-])((?:[\w@.-]+/)*[\w@-][\w@.-]*\.(%s))(?::\d+(?:-\d+)?)?(?![\w-])'
                     % '|'.join(sorted(CODE_EXT + ASSET_EXT, key=len, reverse=True)), re.I)
LIBRARY_NAMES = ('node.js', 'vue.js', 'next.js', 'nuxt.js', 'react.js', 'three.js', 'd3.js', 'chart.js',
                 'express.js', 'alpine.js', 'ember.js', 'backbone.js')  # names, not files
URL_ANY = re.compile(r'\b[a-z][a-z0-9+.-]*://[^\s`\'"<>)\]]+', re.I)
DESIGN_RE = re.compile(r'figma\.com|zeplin\.io|invisionapp\.com|xd\.adobe\.com|sketch\.cloud|miro\.com|framer\.com', re.I)
VALUE_RES = (
    re.compile(r'(?<![\w&])#[0-9a-f]{3,8}(?![\w-])', re.I),
    re.compile(r'(?<![\w.])-?\d+(?:\.\d+)?(?:px|rem|em|vh|vw|pt|%)(?![\w])', re.I),
    re.compile(r'(?<![\w-])(?:GTM|UA|G|AW|DC)-[A-Z0-9][A-Z0-9-]{3,}(?![\w-])'),
    re.compile(r'`([^`\n]+)`'),
    re.compile(r'"([^"\n]+)"|“([^”\n]+)”'),
)
FROM_TO_RE = re.compile(r'\bfrom\b.{1,120}?\bto\b|\breplace\b.{1,120}?\bwith\b|->|→|\bde\b.{1,120}?\bpara\b|'
                        r'\bsubstitu\w*\b.{1,120}?\bpor\b|\btroc\w*\b.{1,120}?\bpor\b', re.I | re.S)
REQ_HEADING = re.compile(r'^## +(?:\d+\.\s*)?(User comments|Requirement|Description|Acceptance criteria)', re.I)
SCAN_HEADING = re.compile(r'^## +(?:\d+\.\s*)?(User comments|Requirement|Description|Acceptance criteria|Source of truth)', re.I)
SIZE_OVERRIDE_RE = re.compile(r'^\s*(?:[-*]\s+)?Size\s*:\s*(trivial|small|standard)\b', re.I | re.M)
SIZE_CLASSES = ('trivial', 'small', 'standard')
SIZE_OPTIONS = ('Smallest size without asking', 'Largest size without asking')  # one row; the second name is older
SIZE_BOUNDS = {'smallest', 'largest', 'minimum', 'maximum', 'min', 'max', 'lightest', 'asking'}
SIZE_FILLERS = {'size', 'sizes', 'ticket', 'class', 'the', 'this', 'of', 'for', 's', 'allowed', 'without'}
SIZE_ROWS = {  # option in lower case -> its row, its values from the lightest
    'trivial path': ('path', ('yes', 'no')),
    'smallest size without asking': ('size', SIZE_CLASSES),
    'largest size without asking': ('size', SIZE_CLASSES),
}
OVERRIDES = re.compile(r'^## +Overrides\b', re.I)
OVERRIDE_LINE = re.compile(r'\s*(?:[-+]\s+)?([^:]+?)\s*:\s*(([\w-]*).*)')  # the value is the first word, as for Size


def strip_comments(text):
    return re.sub(r'<!--.*?-->', ' ', text, flags=re.S)


def sections_matching(body, heading_re):
    """Text of every level-2 section whose heading matches, HTML comments removed."""
    out, inside, fence = [], False, False
    for line in strip_comments(body).split('\n'):
        if line.lstrip().startswith('```'):
            fence = not fence
        if not fence and line.startswith('## '):
            inside = bool(heading_re.match(line))
            continue
        if inside:
            out.append(line)
    return '\n'.join(out)


def counted(regexes, text):
    out = []
    for name, rx in regexes:
        n = len(rx.findall(text))
        if n:
            out.append((name, n))
    return out


def adapter_options(path):
    """[(option, value)] from the Workflow options table of an adapter."""
    opts, inside = [], False
    for line in strip_comments(read(path)).split('\n'):
        if line.startswith('## '):
            inside = line[3:].strip() == 'Workflow options'
            continue
        if inside and line.strip().startswith('|'):
            cells = split_cells(line)
            if len(cells) >= 2 and not is_separator(line) and cells[0] != 'Option':
                opts.append((cells[0], cells[1]))
    return opts


def meant_size_row(name, value='', size=SIZE_OPTIONS[0]):
    """The row that this name means but does not spell, or None. It holds "trivial"; or "size" and a word of
    SIZE_BOUNDS; or it is "size" alone, in the plural or of the ticket (then the answer is `size`). None for a URL
    and for the size of something else: in numbers ("Largest size: 1200px"), or with other words in the name and
    no class as its value ("Maximum upload size: unlimited")."""
    words = set(re.findall('[a-z]+', name.lower()))
    if name == 'Trivial path' or name in SIZE_OPTIONS or value.startswith('//'):
        return None
    if 'trivial' in name.lower():
        return 'Trivial path'
    if not words & {'size', 'sizes'} or value[:1].isdigit():
        return None
    if words & SIZE_BOUNDS and re.match(r'\w*', value)[0].lower() in SIZE_CLASSES:
        return SIZE_OPTIONS[0]
    return None if words - SIZE_FILLERS - SIZE_BOUNDS else SIZE_OPTIONS[0] if words & SIZE_BOUNDS else size


def size_overrides(body):
    """([(option, value)] that set a row that bounds the size, [(line, the right form, the lightest class it
    leaves)] that mean Size or such a row and do not set it), from the ticket's Overrides."""
    rows, problems = [], []
    for line in SIZE_OVERRIDE_RE.sub('', sections_matching(body, OVERRIDES)).split('\n'):
        m = OVERRIDE_LINE.match(re.sub(r'[*`"]', '', line))  # bullets, bold and quotes
        if not m:
            continue
        key, value = ' '.join(m[1].lower().split()), m[3].lower()
        if key in SIZE_ROWS and value in SIZE_ROWS[key][1]:
            rows.append((m[1], m[3]))
            continue
        right = meant_size_row(key, '' if key in SIZE_ROWS or key == 'size' else m[2], 'Size')
        if right:
            values = SIZE_CLASSES if right == 'Size' else SIZE_ROWS[right.lower()][1]
            lightest = values.index(value) if value in values else 2 if right == SIZE_OPTIONS[0] else 1
            problems.append((re.sub(r'^\s*[-*+]\s+', '', line).strip(), '%s: %s' % (right, ' | '.join(values)), max(1, lightest)))
    return rows, problems


def size_options(adapter, lines):
    """[(option, value, its row when the name does not spell it, the row's values, place)] of the rows that bound
    the size: each row from `lines`, the ticket's Overrides, else from the adapter's Workflow options."""
    found = {}
    for options, place in ((adapter_options(adapter), 'the adapter'), (lines, "the ticket's Overrides")):
        here = {}
        for option, value in options:
            key = ' '.join(option.lower().split())
            meant = None if key in SIZE_ROWS else meant_size_row(option, value)
            row, values = SIZE_ROWS.get((meant or key).lower(), (None, ()))
            here.setdefault(row, []).append((option, value, meant, values, place))
        found.update(here)
    found.pop(None, None)
    return [option for row in found.values() for option in row]


def allowed_sizes(adapter, body):
    """(the classes the judge may set without the user, the rows that take one out, [(key, problem)])."""
    lightest, rows, problems = 0, [], []
    lines, wrong = size_overrides(body)
    for option, value, meant, values, place in size_options(adapter, lines):
        valid = value.lower() in values
        at = max(values.index(value.lower()) if valid else len(values) - 1, 1 if meant else 0)
        lightest = max(lightest, at)
        if at:
            rows.append('%s: %s, in %s' % (option, value, place))
        if meant:
            problems.append(('adapter_problem', 'the adapter\'s row "%s" has the wrong name: write "%s"' % (option, meant)))
        elif not valid:
            problems.append(('adapter_problem', 'the adapter\'s row "%s" says "%s", not %s: read as %s'
                             % (option, value, ' | '.join(values), values[-1])))
    for line, right, at in wrong:
        lightest = max(lightest, at)
        rows.append('"%s" in the ticket\'s Overrides, to be written "%s"' % (line, right))
        problems.append(('override_problem', 'the Overrides line "%s" sets nothing: write "%s"' % (line, right)))
    return SIZE_CLASSES[lightest:], rows, problems


def size_decision(fm, body):
    """(Override, recorded size, who set it) of a ticket file, each 'none' when missing."""
    m = SIZE_OVERRIDE_RE.search(sections_matching(body, OVERRIDES))
    return (m.group(1).lower() if m else 'none', fm.get('size') or 'none', fm.get('size_set_by') or 'none')


def size_refused(size, decision, allowed):
    """True when the adapter does not allow this class and it is not the user's decision."""
    override, recorded, set_by = decision
    return size not in allowed and override != size and (recorded, set_by) != (size, 'user')


def size_line(ticket, fm, override, number, problems):
    """The line that tells the user the recorded size, and every size option that could not be read."""
    key, reason = os.path.splitext(os.path.basename(ticket))[0], fm.get('size_reason', '').rstrip('. ')
    line = '%s: size %s (%s)%s.' % (ticket_label(key, number), fm['size'], 'user' if 'user' == fm.get('size_set_by')
                                    or override == fm['size'] else 'judge', reason and ': ' + reason)
    return ' '.join([line] + ['%s%s.' % (text[0].upper(), text[1:]) for _, text in problems])


def covered(path, ignore):
    """True when path, or a folder that holds it, is in ignore. A name with a comma reaches ignore in
    pieces."""
    parts = path.rstrip('/').split('/')
    for i in range(1, len(parts) + 1):
        top = '/'.join(parts[:i])
        if top in ignore or (',' in top and {os.path.normpath(p) for p in file_list(top)} <= ignore):
            return True
    return False


def git_diff_facts(repo, base, ignore):
    """([(path, added, deleted)], [untracked names]) for the working tree against base, untracked files
    included, without the untracked files that ignore covers."""
    p = subprocess.run(['git', '-C', repo, 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    if p.returncode != 0:
        usage('--diff: %s is not inside a git repository' % repo)
    top = p.stdout.strip()
    p = subprocess.run(['git', '-C', top, 'diff', '--numstat', '--no-renames', '-z', base, '--'], capture_output=True)
    if p.returncode != 0:
        usage('--diff: git diff --numstat %s failed: %s' % (base, p.stderr.decode('utf-8', 'replace').strip()[:200]))
    out = []
    for line in p.stdout.decode('utf-8', 'replace').split('\0'):
        parts = line.split('\t', 2)
        if len(parts) == 3:
            add = int(parts[0]) if parts[0].isdigit() else 0
            dele = int(parts[1]) if parts[1].isdigit() else 0
            out.append((parts[2], add, dele))
    p = subprocess.run(['git', '-C', top, 'ls-files', '--others', '--exclude-standard', '-z'], capture_output=True)
    for rel in [x for x in p.stdout.decode('utf-8', 'replace').split('\0') if x and not covered(x, ignore)]:
        try:
            with open(os.path.join(top, rel), 'rb') as fh:
                data = fh.read()
            n = 0 if b'\0' in data else data.count(b'\n') + (1 if data and not data.endswith(b'\n') else 0)
        except OSError:
            n = 0
        out.append((rel, n, 0))
    p = subprocess.run(['git', '-C', top, 'ls-files', '--others', '--exclude-standard', '--directory',
                        '--no-empty-directory', '-z'], capture_output=True)
    return out, [x for x in p.stdout.decode('utf-8', 'replace').split('\0') if x and not covered(x, ignore)]


def cmd_size(args):
    opts = {'--adapter': None, '--text': None, '--repo': None, '--base': None}
    diff, lists = False, {}
    rest = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ('--expect', '--ignore'):
            lists.setdefault(a, set())
            i += 1
            while i < len(args) and not args[i].startswith('--'):
                lists[a].update(os.path.normpath(f) for f in file_list(args[i]))
                i += 1
            continue
        if a in opts:
            if i + 1 >= len(args):
                usage('%s needs a value' % a)
            opts[a] = args[i + 1]
            i += 2
            continue
        if a == '--diff':
            diff = True
            i += 1
            continue
        rest.append(a)
        i += 1
    if len(rest) != 1 or not os.path.isfile(rest[0]):
        usage('size takes one ticket file, before --expect and --ignore')
    if (opts['--repo'] or opts['--base'] or lists) and not diff:
        usage('--repo, --base, --expect and --ignore go with --diff')
    expect, ignore = lists.get('--expect'), lists.get('--ignore', set())
    if expect is not None and not expect:
        usage('--expect needs at least one file')
    both = sorted(f for f in expect or () if covered(f, ignore))
    if both:
        usage("--expect names a path of --ignore, the user's untracked file: %s" % ', '.join(both))
    fm, body = split_front_matter(read(rest[0]))
    fm = fm or {}
    number = round_number(fm)
    extra = opts['--text'] or ''
    if number > 1:
        extra = ''
        scan = req = sections_matching(body, re.compile(r'^## +Round +%d\b' % number, re.I))
    else:
        req = sections_matching(body, REQ_HEADING)
        scan = '\n'.join((fm.get('title', ''), sections_matching(body, SCAN_HEADING), extra))
    req_words = len(WORD.findall(req + '\n' + extra))
    design = len(DESIGN_RE.findall(scan))
    no_urls = URL_ANY.sub(' ', scan)
    files, assets = [], []
    for m in PATH_RE.finditer(no_urls):
        path, ext = m.group(1), m.group(2).lower()
        if path.lower() in LIBRARY_NAMES:
            continue
        target = assets if ext in ASSET_EXT else files
        if path not in target:
            target.append(path)
    values = []
    for rx in VALUE_RES:
        for m in rx.finditer(no_urls):
            v = next((g for g in m.groups() if g), None) if m.groups() else m.group(0)
            v = (v or m.group(0)).strip()
            if v and v not in values:
                values.append(v)
    from_to = bool(FROM_TO_RE.search(no_urls))
    triggers = counted(SIZE_TRIGGER_RE, no_urls)
    vague = counted(VAGUE_RE, no_urls)
    decision = size_decision(fm, body)
    override, recorded, set_by = decision
    refused = False
    rows, untracked = git_diff_facts(opts['--repo'] or '.', opts['--base'] or 'HEAD', ignore) if diff else ([], [])
    hints = ['requirement_words=%d' % req_words]
    for name, value in (('files', ','.join(files)), ('assets', ','.join(assets)), ('values', len(values)),
                        ('from_to', 'yes' if from_to else ''), ('design_links', design),
                        ('risk_words', ','.join('%s:%d' % t for t in triggers)),
                        ('vague_words', ','.join('%s:%d' % t for t in vague))):
        if value:
            hints.append('%s=%s' % (name, value))
    print('file=%s' % rest[0])
    print('round=%d' % number)
    print('requirement_text=%s' % ('yes' if req_words else 'no'))
    print('override_size=%s' % override)
    print('recorded_size=%s' % recorded)
    print('recorded_set_by=%s' % set_by)
    print('hints=%s' % '; '.join(hints))
    if opts['--adapter']:
        allowed, _, problems = allowed_sizes(opts['--adapter'], body)
        refused = recorded != 'none' and size_refused(recorded, decision, allowed)
        print('allowed_sizes=%s' % ','.join(allowed))
        for problem in problems:
            print('%s=%s' % problem)
        print('size_check=%s' % ('none' if recorded == 'none' else 'not-allowed' if refused else 'ok'))
        if recorded != 'none':
            print('size_line=%s' % size_line(rest[0], fm, override, number, problems))
    if diff:
        added = sum(r[1] for r in rows)
        deleted = sum(r[2] for r in rows)
        print('diff_files=%d' % len(rows))
        print('diff_added=%d' % added)
        print('diff_deleted=%d' % deleted)
        print('diff_lines=%d' % (added + deleted))
        for path, a_, d_ in rows:
            print('diff_file=%s added=%d deleted=%d' % (path, a_, d_))
        print('untracked=%s' % (', '.join(untracked) or 'none'))
        if expect is not None:
            unexpected = [r[0] for r in rows if r[0] not in expect]
            print('unexpected_files=%s' % (', '.join(unexpected) or 'none'))
            print('trivial_diff=%s' % ('empty' if not rows else 'unexpected' if unexpected else 'ok'))
    return 3 if refused else 0


def pr_text(path):
    """(title, description) of the PR text: 05-pr.md, or the PR section of 01-change.md."""
    body = strip_comments(split_front_matter(read(path))[1])
    if os.path.basename(path) == TRIVIAL_DOC:
        lines = section_text(body, PR_SECTION).strip().split('\n')
        m = re.match(r'^Title:\s*(.*)$', lines[0])
        return (m.group(1).strip(), '\n'.join(lines[1:])) if m else ('', '\n'.join(lines))
    return (section_text(body, re.compile(r'^## +Title\s*$', re.I)).strip(),
            section_text(body, re.compile(r'^## +Description\s*$', re.I)))


def cmd_pr(args):
    opts = {'--size': None, '--repo': None, '--rev': 'HEAD'}
    rest, i = [], 0
    while i < len(args):
        if args[i] in opts:
            if i + 1 >= len(args):
                usage('%s needs a value' % args[i])
            opts[args[i]] = args[i + 1]
            i += 2
            continue
        rest.append(args[i])
        i += 1
    if len(rest) != 1 or opts['--size'] not in PR_MAX or not opts['--repo']:
        usage('pr takes one document, --size trivial|small|standard and --repo')
    p = subprocess.run(['git', '-C', opts['--repo'], 'show', '--name-only', '--no-renames', '--format=', '-z',
                        opts['--rev']], capture_output=True)
    if p.returncode != 0:
        usage('pr: cannot read commit %s in %s' % (opts['--rev'], opts['--repo']))
    changed = [x for x in p.stdout.decode('utf-8', 'replace').split('\0') if x]
    title, desc = pr_text(rest[0])
    flags = []
    if os.path.basename(rest[0]) != TRIVIAL_DOC:
        for line in strip_comments(split_front_matter(read(rest[0]))[1]).split('\n'):
            if line.startswith('## ') and not PR_DOC_SECTIONS.match(line):
                flags.append(('pr_section', line.strip()))
    text = title + '\n' + desc
    plain = URL_ANY.sub(' ', text)
    words, cap = len(WORD.findall(plain)), PR_MAX[opts['--size']]
    if not title:
        flags.append(('pr_title', 'no title'))
    if not desc.strip():
        flags.append(('pr_description', 'no description'))
    if words > cap:
        flags.append(('pr_over', '%d words, at most %d' % (words, cap)))
    changes = re.split(r'(?im)^\W*For QA\b', desc)[0]
    bullets = len(re.findall(r'(?m)^\s*[-*+] ', changes))
    if desc.strip() and not 1 <= bullets <= PR_BULLETS_MAX:
        flags.append(('pr_bullets', '%d bullets of changes, expected 1 to %d' % (bullets, PR_BULLETS_MAX)))
    if not re.search(r'\b[A-Z][A-Z0-9]+-[A-Za-z0-9]', text) and not URL_ANY.search(text):
        flags.append(('pr_ticket', 'neither the ticket key nor a link'))
    for m in REF_RE.finditer(text):
        flags.append(('pr_reference', m.group(0)))
    if re.search(r'(?m)^\s*\|', desc):
        flags.append(('pr_table', 'a table in the description'))
    for m in re.finditer(r'(?m)^#{1,6} .*$', desc):
        flags.append(('pr_section', m.group(0).strip()))
    for m in PATH_RE.finditer(plain):
        name = m.group(1)
        if name.lower() not in LIBRARY_NAMES and not any(c == name or c.endswith('/' + name) for c in changed):
            flags.append(('pr_file', '%s is not changed by the commit' % name))
    for flag, msg in flags:
        print('%s: %s: %s' % (rest[0], flag, msg))
    print('pr_words=%d pr_budget=%d pr=%s' % (words, cap, 'flagged' if flags else 'ok'))
    return 1 if flags else 0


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
    if cmd == 'claims':
        return cmd_claims(args)
    if cmd == 'pr':
        return cmd_pr(args)
    if cmd == 'chat':
        return cmd_chat(args)
    if cmd == 'size':
        return cmd_size(args)
    usage('unknown command %s' % cmd)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
