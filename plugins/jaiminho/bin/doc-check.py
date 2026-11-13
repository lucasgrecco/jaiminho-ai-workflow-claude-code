#!/usr/bin/env python3
"""doc-check: deterministic facts about ticket documents, for the jaiminho:workflow judge.

Usage:
  python3 doc-check.py doc <document.md> [--ticket <ticket file>]
  python3 doc-check.py folder <ticket folder> --size small|standard
  python3 doc-check.py tree <repository> [--rev <revision>] -- <file> [<file> ...]
  python3 doc-check.py claims <document.md> [<document.md> ...]
  python3 doc-check.py chat <ticket folder> [--text <the four chat lines>]   (stdin without --text)

doc     Front matter, body hash, approval state and word count of one document. Prints key=value:
          front_matter=yes|no, status, approval, approved_on, approval_sha256 (as recorded),
          body_sha256, approval_check, words, evidence_words, and ticket_check with --ticket.
        The body is the text below the front matter without the sections only the judge writes:
        a level-2 heading starting with Approval, Commit, Judge verification, Judge disposition,
        Claim audit (the verifier's, saved by the judge), Automated review or PR review (its older
        name) (an optional "N. " prefix is allowed) runs to the next level-2 heading. body_sha256
        is the sha256 of that body; words counts the words in it outside the "## Evidence" section
        (budgets cap prose, not evidence); evidence_words counts that section.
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
        The script flags; the judge decides. Exit 1 when a flag is open, 0 otherwise.
chat    The four-line chat output of the workflow, before it is printed. Flags: chat_lines (not
        four lines), rechecked_unknown (the second line names a J<n> that is not a row of that
        document's "Judge verification" table; name checks as "<document number> J<n>", e.g.
        "02 J1-J3"), rechecked_unnamed (the second line names no J<n> and is more than three
        words, e.g. not "nothing"), trigger (as in claims; a sentence starting "Inferred:" or
        "Not verified:", or naming a J<n> or [E<n>], is not flagged). Exit 1 when flagged.

Read-only. Python 3 standard library only. Exit 2 on usage errors.
"""
import hashlib
import os
import re
import subprocess
import sys

JUDGE_SECTIONS = re.compile(r'^## +(?:\d+\.\s*)?(Approval|Commit|Judge verification|Judge disposition|Claim audit|Automated review|PR review)\b', re.I)
EVIDENCE_SECTION = re.compile(r'^## +(?:\d+\.\s*)?Evidence\s*$', re.I)
WORD = re.compile(r"[A-Za-z0-9_]+(?:['’.\-][A-Za-z0-9_]+)*")
SMALL_BUDGET = {  # document name prefix -> words it must stay under
    '01-': 300,
    '02-': 400,
    '04-': 500,
    '05-': 250,
}
EVIDENCE_MAX = 5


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
    print('evidence_words=%d' % ev_words)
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
        _, _, words, ev_words = facts(os.path.join(folder, name), with_evidence=True)
        cap = SMALL_BUDGET.get(name[:3]) if size == 'small' else None
        bad = cap is not None and words >= cap
        over |= bad
        print('doc=%s words=%d budget=%s over=%s evidence_words=%d' % (name, words, ('under %d' % cap) if cap else '-', 'yes' if bad else 'no', ev_words))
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


def parse_units(text):
    """Walk a document. Returns units (dicts: kind prose|row|evrow, line, text, section, region) and
    the evidence rows. region: body, inferred, verifier, quote. Front matter, code fences, HTML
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
        region = 'verifier' if (verifier or claim_audit) else ('inferred' if inferred_level is not None else 'body')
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
    units, rows = parse_units(text)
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
    if not has_evidence_section:
        flags.append((1, 'no_evidence_table', 'no "## Evidence" section with a | ID | Kind | Source | Result | table', True))
    answers = [(norm(a), norm(b)) for a, b in ANSWER_RE.findall(text)]
    cited = set()
    for u in units:
        if u['region'] == 'verifier':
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
    if cmd == 'chat':
        return cmd_chat(args)
    usage('unknown command %s' % cmd)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
