#!/usr/bin/env python3
"""Lint a jaiminho project adapter (<plans dir>/PROJECT.md).

Usage: python3 ${CLAUDE_PLUGIN_ROOT}/bin/adapter-lint.py <path to PROJECT.md>
       python3 bin/adapter-lint.py <path>   (shim at the repository root, same behavior)

Exit codes:
  0  the adapter is clean
  1  lint errors, one per line on stdout: "<path>:<line>: <message>"
  2  usage error (wrong arguments, file missing or unreadable), message on stderr

Checks: front matter keys and values (plans_dir must also equal the name of the directory the
adapter sits in, when that directory is named .ai_plans or .ai_plan), the title, required sections and their order,
table columns, required rows, allowed Source and Status values, consistency between
Source, Status and Checked, date formats, dated bullets, and a heuristic scan that
fails on anything that looks like a secret. Workflow options: the yes/no rows must say yes or
no; the optional row 'Max wait for automated PR review' holds whole minutes (1 to 1440) and,
when absent, means the default of 10 minutes; the optional rows 'Trivial path' (absent: yes) and
'Push and open the PR' (absent: no) say yes or no; the optional row 'Smallest size without asking'
says trivial, small or standard (absent: trivial). Its older name 'Largest size without asking' is
still read, and the two may not disagree. A near miss of these names ('Trivial', 'Minimum size', 'Size',
another case or spacing; meant_size_row in doc-check.py has the rule) is an error. A secret finding
names the line and the kind of secret, never the value.

Tools rows: a proven row names exactly one provider (one MCP server prefix or one CLI)
and its Checked date; a detected row may list several, separated by ';'. Provider
'not used' marks a profile the user does not use in the project: Source user, on every
row of that profile, and never on every profile.

Python 3 standard library only. The template is templates/PROJECT.md in this plugin.
"""

import datetime
import importlib.util
import math
import os
import re
import sys

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location(
    "doc_check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "doc-check.py"))
dc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dc)

PROVENANCE = ("detected", "proven", "user", "assumed", "unknown")
PLANS_DIRS = (".ai_plans", ".ai_plan")
RUN_STATUS = ("proven", "failing", "not-run")
PROFILES = ("work", "personal")
CAPABILITIES = ("Browser automation", "Tracker", "Design")

FRONT_MATTER_REQUIRED = ("schema", "project", "stack", "plans_dir", "layout", "onboarded", "last_checked")

# Section name -> expected table header, or None for a bullet section.
SECTIONS = (
    ("Project", ("Field", "Value", "Source")),
    ("Sites and URLs", ("Site", "Environment", "URL", "In scope", "Source", "Checked", "Notes")),
    ("Run and verify", ("Purpose", "Command", "Expected result", "Status", "Checked", "Source", "Notes")),
    ("Access", ("What", "How to get in (never the secret itself)", "Source")),
    ("Tracker", ("Field", "Value", "Source")),
    ("Design", ("Field", "Value", "Source")),
    ("Workflow options", ("Option", "Value", "Source")),
    ("Tools", ("Capability", "Profile", "Provider", "Source", "Checked")),
    ("Known gaps", None),
    ("Pending questions", ("Question", "Default in use", "Asked on")),
    ("Changelog", None),
)

REQUIRED_ROWS = {
    "Project": ("Repository root", "Default branch", "Branch naming", "PR target and tool",
                "Commit message convention", "Hosting", "Local environment", "AI configuration"),
    "Tracker": ("Tracker", "Base URL", "Project keys", "Read through (work profile)",
                "Read through (personal profile)", "Can post comments"),
    "Design": ("Design source", "Asset directory", "Widths to measure"),
    "Workflow options": ("Language of the plan documents", "Worktree per ticket",
                         "Plan review by an independent agent (step 2)", "Tracker comment draft (after step 7)",
                         "Wait for automated PR review"),
}

YES_NO_OPTIONS = ("Worktree per ticket", "Plan review by an independent agent (step 2)",
                  "Tracker comment draft (after step 7)", "Wait for automated PR review")

# Optional Workflow options row: whole minutes the workflow waits for the automated reviewer.
# Absent means MAX_WAIT_DEFAULT; it is never a required row, so older adapters stay clean.
MAX_WAIT_OPTION = "Max wait for automated PR review"
MAX_WAIT_DEFAULT = 10
MAX_WAIT_RE = re.compile(r"^(\d{1,4})(?: ?(?:min|minutes))?$")

# Other optional Workflow options rows. Absent means the default; never required rows, so older
# adapters stay clean.
OPTIONAL_YES_NO = {"Trivial path": "yes", "Push and open the PR": "no"}  # row -> its default
SIZE_OPTIONS, SIZE_CLASSES = dc.SIZE_OPTIONS, dc.SIZE_CLASSES

NOT_USED = "not used"
NO_PROVIDER = ("none", "unknown", "not used", "-", "")
MCP_PREFIX_RE = re.compile(r"mcp__([A-Za-z0-9_.-]+?)__")

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BULLET_RE = re.compile(r"^- (\d{4}-\d{2}-\d{2}): \S")
KEY_RE = re.compile(r"^([a-z][a-z0-9_]*):(?: (.*))?$")


def usage(msg):
    sys.stderr.write("adapter-lint: %s\nUsage: python3 adapter-lint.py <path to PROJECT.md>\n" % msg)
    sys.exit(2)


def parse_date(text):
    if not DATE_RE.match(text):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def split_row(line):
    """Split a markdown table row on unescaped pipes. Returns stripped cells."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    cells, cur, i = [], [], 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body) and body[i + 1] == "|":
            cur.append("\\|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append("".join(cur).strip())
    return cells


def mask_comments(lines):
    """Blank out HTML comments, keeping line numbers. Returns (masked lines, unterminated start or None)."""
    out, in_comment, start = [], False, None
    for idx, line in enumerate(lines):
        res, i = [], 0
        while i < len(line):
            if in_comment:
                end = line.find("-->", i)
                if end == -1:
                    i = len(line)
                else:
                    in_comment = False
                    i = end + 3
            else:
                begin = line.find("<!--", i)
                if begin == -1:
                    res.append(line[i:])
                    i = len(line)
                else:
                    res.append(line[i:begin])
                    in_comment = True
                    start = idx
                    i = begin + 4
        out.append("".join(res))
    return out, (start if in_comment else None)


# ---------------------------------------------------------------- secrets

PLACEHOLDER_WORDS = {
    "", "none", "unset", "empty", "null", "nil", "redacted", "unknown", "n/a", "na", "-", "true", "false",
    "yes", "no", "required", "optional", "set", "changeme", "example", "placeholder", "xxx", "xxxx",
    "user", "username", "pass", "password", "passwd", "secret", "token", "login",
}

TOKEN_PATTERNS = (
    ("private key block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}")),
    ("GitHub token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("Anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("API secret key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("Stripe key", re.compile(r"\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{16,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("Atlassian API token", re.compile(r"\bATATT[A-Za-z0-9_=-]{20,}")),
    ("Figma token", re.compile(r"\bfig[dpu]_[A-Za-z0-9_-]{20,}")),
    ("npm token", re.compile(r"\bnpm_[A-Za-z0-9]{30,}")),
    ("SendGrid key", re.compile(r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}")),
    ("JSON web token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("one-time login link", re.compile(r"/user/reset/\d+/\d+/[A-Za-z0-9_-]{16,}")),
    ("authorization header", re.compile(r"(?i)\bauthorization\s*:\s*(?:basic|bearer|token)\s+[A-Za-z0-9+/=._~-]{12,}")),
    ("bearer token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{20,}=*")),
)

URL_USERINFO_RE = re.compile(r"\b[a-z][a-z0-9+.-]*://([^\s/@:<>{}$`'\"|]+):([^\s/@<>{}`'\"|]+)@")
CURL_USER_RE = re.compile(r"(?:^|\s)(?:-u|--user)\s*['\"]?([^\s'\"]+?):([^\s'\"]+)")
MYSQL_PASS_RE = re.compile(r"\bmysql(?:dump|admin)?\b[^\n|]*?\s-p([^\s'\"]+)")
ASSIGN_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9])([A-Za-z0-9_.-]*?(?:password|passwd|passphrase|pwd|secret|token|api[_-]?key|apikey|"
    r"access[_-]?key|private[_-]?key|client[_-]?secret|auth[_-]?key))\s*(=|:)\s*(\"[^\"]*\"|'[^']*'|[^\s`|,;)]+)")
LONG_TOKEN_RE = re.compile(r"[A-Za-z0-9+_=-]{32,}")
URL_RE = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s`'\"<>|)]+")


def is_placeholder(value):
    v = value.strip().strip("\"'").strip()
    if v.lower() in PLACEHOLDER_WORDS:
        return True
    if v[:1] in ("$", "<", "{", "%", "*", "[", "("):
        return True
    if re.fullmatch(r"[*x.]+", v, re.I):
        return True
    return False


def looks_random(value):
    v = value.strip("\"'")
    if len(v) < 8:
        return False
    classes = sum(bool(re.search(p, v)) for p in (r"[a-z]", r"[A-Z]", r"[0-9]", r"[^A-Za-z0-9]"))
    return classes >= 2 and re.search(r"[0-9]", v) is not None


def entropy(text):
    counts = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    n = float(len(text))
    return -sum(c / n * math.log2(c / n) for c in counts.values())


def providers_named(cell):
    """Providers a Tools cell names: its ';'-separated parts, or its distinct MCP tool prefixes
    when there are more of those. A part without a prefix is one CLI or one named connector."""
    parts = [p.strip() for p in cell.replace("`", "").split(";") if p.strip()]
    prefixes = sorted(set("mcp__%s__" % m for m in MCP_PREFIX_RE.findall(cell)))
    return prefixes if len(prefixes) > len(parts) else parts


def secret_findings(line):
    """Return a list of secret kinds found on one line. Values are never returned."""
    kinds = []
    for kind, pat in TOKEN_PATTERNS:
        if pat.search(line):
            kinds.append(kind)
    for m in URL_USERINFO_RE.finditer(line):
        if not is_placeholder(m.group(1)) and not is_placeholder(m.group(2)):
            kinds.append("credentials in a URL")
    for m in CURL_USER_RE.finditer(line):
        if not is_placeholder(m.group(1)) and not is_placeholder(m.group(2)):
            kinds.append("credentials in a -u/--user argument")
    for m in MYSQL_PASS_RE.finditer(line):
        if not is_placeholder(m.group(1)):
            kinds.append("password in a mysql -p argument")
    for m in ASSIGN_RE.finditer(line):
        sep, value = m.group(2), m.group(3)
        if is_placeholder(value):
            continue
        quoted = value[:1] in ("'", '"')
        if sep == "=" or quoted or looks_random(value):
            kinds.append("value assigned to a secret-named key")
    scan = URL_RE.sub(" ", line)  # URLs are covered by the userinfo, prefix and key=value checks
    for m in LONG_TOKEN_RE.finditer(scan):
        tok = m.group(0)
        before = scan[m.start() - 1] if m.start() > 0 else " "
        after = scan[m.end()] if m.end() < len(scan) else " "
        if before in "/." or after in "/.":
            continue  # a path segment or a file name, e.g. a hashed asset name
        if re.fullmatch(r"[0-9a-f]+", tok) or re.fullmatch(r"[0-9A-F]+", tok):
            continue  # commit hashes and checksums
        if not (re.search(r"[a-z]", tok) and re.search(r"[A-Z]", tok) and re.search(r"[0-9]", tok)):
            continue
        if entropy(tok) >= 4.2:
            kinds.append("high-entropy string")
    seen, unique = set(), []
    for k in kinds:
        if k not in seen:
            seen.add(k)
            unique.append(k)
    return unique


# ---------------------------------------------------------------- lint


class Linter:
    def __init__(self, path, text):
        self.path = path
        self.text = text
        self.errors = []

    def err(self, lineno, msg):
        self.errors.append((lineno, msg))

    def run(self):
        lines = self.text.split("\n")
        if lines and lines[-1] == "":
            lines = lines[:-1]
        self.raw = lines
        for i, line in enumerate(lines, 1):
            if "\r" in line:
                self.err(i, "CR line ending; use LF")
                break
        for i, line in enumerate(lines, 1):
            for kind in secret_findings(line):
                self.err(i, "possible secret (%s); the adapter must name where a secret lives, never hold it" % kind)
        body_start = self.front_matter(lines)
        masked, open_comment = mask_comments(lines)
        if open_comment is not None:
            self.err(open_comment + 1, "unterminated HTML comment")
        self.body(masked, body_start)
        return sorted(self.errors)

    # front matter -------------------------------------------------
    def front_matter(self, lines):
        self.fm = {}
        if not lines or lines[0] != "---":
            self.err(1, "missing front matter: the file must start with a '---' line")
            return 0
        end = None
        for i in range(1, len(lines)):
            if lines[i] == "---":
                end = i
                break
        if end is None:
            self.err(1, "front matter is not closed with a '---' line")
            return len(lines)
        for i in range(1, end):
            line = lines[i]
            ln = i + 1
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            m = KEY_RE.match(line)
            if not m:
                self.err(ln, "front matter line is not a flat 'key: value' pair")
                continue
            key, value = m.group(1), (m.group(2) or "").strip()
            if value == "":
                self.err(ln, "front matter key '%s' has no value" % key)
                continue
            if value[:1] in ("[", "{", "|", ">", "&", "*", "!"):
                self.err(ln, "front matter key '%s' holds a nested or YAML-only value; use a flat value" % key)
                continue
            if key in self.fm:
                self.err(ln, "front matter key '%s' is repeated" % key)
                continue
            self.fm[key] = (value, ln)
        for key in FRONT_MATTER_REQUIRED:
            if key not in self.fm:
                self.err(1, "front matter key '%s' is missing" % key)
        self.check_fm_values()
        return end + 1

    def check_fm_values(self):
        fm = self.fm
        if "schema" in fm and fm["schema"][0] != "1":
            self.err(fm["schema"][1], "schema must be 1")
        if "project" in fm and re.search(r"[<>]", fm["project"][0]):
            self.err(fm["project"][1], "project still holds a template placeholder")
        if "stack" in fm and not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", fm["stack"][0]):
            self.err(fm["stack"][1], "stack must be a stack pack id (lowercase, digits, '-', '_'), e.g. drupal-docksal or generic")
        if "plans_dir" in fm and fm["plans_dir"][0] not in PLANS_DIRS:
            self.err(fm["plans_dir"][1], "plans_dir must be .ai_plans or .ai_plan")
        elif "plans_dir" in fm:
            # The adapter sits in the plans dir. Only a directory with a plans dir name is judged:
            # a fixture or a dry-run copy elsewhere says nothing about the project's plans dir.
            here = os.path.basename(os.path.dirname(os.path.abspath(self.path)))
            if here in PLANS_DIRS and here != fm["plans_dir"][0]:
                self.err(fm["plans_dir"][1], "plans_dir is %s but this adapter sits in a directory named %s; "
                                             "set 'plans_dir: %s' (the directory on disk is the plans dir; never "
                                             "rename it)" % (fm["plans_dir"][0], here, here))
        if "layout" in fm and fm["layout"][0] not in ("flat", "board"):
            self.err(fm["layout"][1], "layout must be flat or board")
        dates = {}
        for key in ("onboarded", "last_checked"):
            if key in fm:
                d = parse_date(fm[key][0])
                if d is None:
                    self.err(fm[key][1], "%s must be a valid date YYYY-MM-DD" % key)
                else:
                    dates[key] = d
        tomorrow = datetime.date.today() + datetime.timedelta(days=1)
        for key, d in dates.items():
            if d > tomorrow:
                self.err(fm[key][1], "%s is in the future" % key)
        if "onboarded" in dates and "last_checked" in dates and dates["last_checked"] < dates["onboarded"]:
            self.err(fm["last_checked"][1], "last_checked is earlier than onboarded")

    # body -----------------------------------------------------------
    def body(self, masked, start):
        title_seen = False
        sections = []  # (name, line index)
        for i in range(start, len(masked)):
            line = masked[i]
            if not line.strip():
                continue
            if line.startswith("# ") and not title_seen and not sections:
                title_seen = True
                m = re.match(r"^# Project adapter: (.+)$", line)
                if not m:
                    self.err(i + 1, "title must be '# Project adapter: <project>'")
                elif "project" in self.fm and m.group(1).strip() != self.fm["project"][0]:
                    self.err(i + 1, "title project name differs from front matter project")
                continue
            if line.startswith("## "):
                sections.append((line[3:].strip(), i))
                continue
            if not title_seen and not sections:
                self.err(i + 1, "content before the title")
        if not title_seen:
            self.err(start + 1 if start < len(masked) else 1, "missing title '# Project adapter: <project>'")

        names = [n for n, _ in sections]
        expected = [n for n, _ in SECTIONS]
        for n in expected:
            count = names.count(n)
            if count == 0:
                self.err(1, "required section '## %s' is missing" % n)
            elif count > 1:
                self.err(sections[[x for x, _ in sections].index(n)][1] + 1, "section '## %s' appears more than once" % n)
        present = [n for n in names if n in expected]
        order = [n for n in expected if n in present]
        dedup = []
        for n in present:
            if n not in dedup:
                dedup.append(n)
        if dedup != order:
            idx = next(i for i, (a, b) in enumerate(zip(dedup, order)) if a != b)
            line = next(l for n, l in sections if n == dedup[idx])
            self.err(line + 1, "section '## %s' is out of order; expected order: %s" % (dedup[idx], ", ".join(expected)))

        bounds = {}
        for k, (name, line) in enumerate(sections):
            end = sections[k + 1][1] if k + 1 < len(sections) else len(masked)
            if name not in bounds:
                bounds[name] = (line + 1, end)
        self.tables = {}
        for name, header in SECTIONS:
            if name not in bounds:
                continue
            a, b = bounds[name]
            if header is None:
                self.bullets(name, masked, a, b)
            else:
                self.table(name, header, masked, a, b)
        self.check_rows()

    def bullets(self, name, masked, a, b):
        dates = []
        for i in range(a, b):
            line = masked[i]
            if not line.strip():
                continue
            if line.startswith("  ") and dates:
                continue  # continuation of the previous bullet
            m = BULLET_RE.match(line)
            if not m:
                self.err(i + 1, "%s: each entry must be a bullet '- YYYY-MM-DD: text'" % name)
                continue
            d = parse_date(m.group(1))
            if d is None:
                self.err(i + 1, "%s: invalid date '%s'" % (name, m.group(1)))
                continue
            dates.append((d, i + 1))
        if name == "Changelog" and not dates:
            self.err(a, "Changelog has no entry; onboarding writes one dated line per run")
        for (d1, _), (d2, l2) in zip(dates, dates[1:]):
            if d2 > d1:
                self.err(l2, "%s: entries must be newest first" % name)
                break

    def table(self, name, header, masked, a, b):
        rows, found, i = [], False, a
        while i < b:
            line = masked[i]
            if line.lstrip().startswith("|"):
                if found:
                    self.err(i + 1, "%s: a second table in the section" % name)
                    while i < b and masked[i].lstrip().startswith("|"):
                        i += 1
                    continue
                found = True
                head = split_row(line)
                if tuple(head) != header:
                    self.err(i + 1, "%s: table columns must be: | %s |" % (name, " | ".join(header)))
                    while i < b and masked[i].lstrip().startswith("|"):
                        i += 1
                    rows = None
                    continue
                if i + 1 >= b or not re.fullmatch(r"\|(\s*:?-{3,}:?\s*\|)+", masked[i + 1].strip()):
                    self.err(i + 2, "%s: missing table separator line" % name)
                    i += 1
                    continue
                sep = split_row(masked[i + 1])
                if len(sep) != len(header):
                    self.err(i + 2, "%s: separator has %d cells, expected %d" % (name, len(sep), len(header)))
                i += 2
                while i < b and masked[i].lstrip().startswith("|"):
                    cells = split_row(masked[i])
                    if len(cells) != len(header):
                        self.err(i + 1, "%s: row has %d cells, expected %d (escape a '|' inside a cell as '\\|')"
                                 % (name, len(cells), len(header)))
                    else:
                        rows.append((i + 1, dict(zip(header, cells))))
                    i += 1
                continue
            elif line.strip():
                pass  # prose between tables is allowed
            i += 1
        if not found:
            self.err(a, "%s: table is missing" % name)
            return
        if rows is not None:
            self.tables[name] = rows

    # row checks -------------------------------------------------------
    def source(self, name, ln, row, col="Source"):
        v = row.get(col, "")
        if v not in PROVENANCE:
            self.err(ln, "%s: %s '%s' is not one of %s" % (name, col, v, " | ".join(PROVENANCE)))
            return None
        return v

    def checked(self, name, ln, row, col="Checked"):
        v = row.get(col, "")
        if v == "-":
            return "-"
        d = parse_date(v)
        if d is None:
            self.err(ln, "%s: %s must be YYYY-MM-DD or -" % (name, col))
            return None
        if d > datetime.date.today() + datetime.timedelta(days=1):
            self.err(ln, "%s: %s is in the future" % (name, col))
        return d

    def nonempty(self, name, ln, row, cols):
        for c in cols:
            if not row.get(c, "").strip():
                self.err(ln, "%s: column '%s' is empty; write unknown, none or -" % (name, c))

    def keyed(self, name, key_col, required):
        rows = self.tables.get(name)
        if rows is None:
            return {}
        seen = {}
        for ln, row in rows:
            k = row[key_col]
            if k in seen:
                self.err(ln, "%s: row '%s' appears more than once" % (name, k))
            seen[k] = (ln, row)
        for k in required:
            if k not in seen:
                line = rows[0][0] if rows else 1
                self.err(line, "%s: required row '%s' is missing" % (name, k))
        return seen

    def check_rows(self):
        t = self.tables
        assumed = 0
        for name in ("Project", "Tracker", "Design", "Workflow options"):
            key_col = "Option" if name == "Workflow options" else "Field"
            seen = self.keyed(name, key_col, REQUIRED_ROWS[name])
            for k, (ln, row) in seen.items():
                self.nonempty(name, ln, row, (key_col, "Value"))
                src = self.source(name, ln, row)
                assumed += src == "assumed"
                meant = dc.meant_size_row(k, row["Value"]) if name == "Workflow options" else None
                if meant:
                    self.err(ln, "Workflow options: '%s' is not the name of a row; write '%s'" % (k, meant))
                if name == "Workflow options" and row["Value"]:
                    v = row["Value"]
                    if k in YES_NO_OPTIONS and v not in ("yes", "no"):
                        self.err(ln, "Workflow options: '%s' must be yes or no" % k)
                    if k in OPTIONAL_YES_NO and v not in ("yes", "no"):
                        self.err(ln, "Workflow options: '%s' must be yes or no (absent means %s)" % (k, OPTIONAL_YES_NO[k]))
                    if k in SIZE_OPTIONS and v not in SIZE_CLASSES:
                        self.err(ln, "Workflow options: '%s' must be one of %s (absent means trivial)"
                                 % (k, " | ".join(SIZE_CLASSES)))
                    if k == MAX_WAIT_OPTION:
                        m = MAX_WAIT_RE.match(v)
                        if not m or not 1 <= int(m.group(1)) <= 1440:
                            self.err(ln, "Workflow options: '%s' must be a whole number of minutes from 1 to 1440, "
                                         "e.g. %d (the default when the row is absent)" % (k, MAX_WAIT_DEFAULT))
            new, old = (seen.get(k) if name == "Workflow options" else None for k in SIZE_OPTIONS)
            if new and old and new[1]["Value"] != old[1]["Value"]:
                self.err(old[0], "Workflow options: '%s' is the older name of '%s' and says something else; "
                                 "keep one row" % SIZE_OPTIONS[::-1])

        for ln, row in t.get("Sites and URLs", []):
            name = "Sites and URLs"
            self.nonempty(name, ln, row, ("Site", "Environment", "URL", "In scope"))
            if row["Environment"] and not re.fullmatch(r"[a-z][a-z0-9-]*", row["Environment"]):
                self.err(ln, "%s: Environment must be a lowercase name such as local, dev, stage, prod" % name)
            if row["In scope"] and row["In scope"] not in ("yes", "no"):
                self.err(ln, "%s: In scope must be yes or no" % name)
            url = row["URL"]
            if url and url not in ("unknown", "none") and not re.match(r"^(https?://\S+|`https?://\S+`)$", url):
                self.err(ln, "%s: URL must be an http(s) URL, unknown or none" % name)
            src = self.source(name, ln, row)
            chk = self.checked(name, ln, row)
            assumed += src == "assumed"
            if src == "proven":
                if chk == "-":
                    self.err(ln, "%s: Source proven needs the date in Checked" % name)
                if url in ("unknown", "none"):
                    self.err(ln, "%s: Source proven needs a URL" % name)

        rv = t.get("Run and verify")
        if rv is not None and not rv:
            self.err(1, "Run and verify has no rows; record at least the environment commands, even as not-run")
        for ln, row in rv or []:
            name = "Run and verify"
            self.nonempty(name, ln, row, ("Purpose", "Command", "Expected result"))
            st = row["Status"]
            if st not in RUN_STATUS:
                self.err(ln, "%s: Status '%s' is not one of %s" % (name, st, " | ".join(RUN_STATUS)))
                st = None
            src = self.source(name, ln, row)
            chk = self.checked(name, ln, row)
            assumed += src == "assumed"
            notes = row["Notes"].strip()
            if st == "proven":
                if src not in (None, "proven"):
                    self.err(ln, "%s: Status proven needs Source proven" % name)
                if chk == "-":
                    self.err(ln, "%s: Status proven needs the date in Checked" % name)
            if src == "proven" and st not in (None, "proven"):
                self.err(ln, "%s: Source proven is only valid with Status proven" % name)
            if st == "failing":
                if chk == "-":
                    self.err(ln, "%s: Status failing needs the date in Checked" % name)
                if not notes or notes == "-":
                    self.err(ln, "%s: Status failing needs Notes saying what happened" % name)
            if st == "not-run" and (not notes or notes == "-"):
                self.err(ln, "%s: Status not-run needs Notes saying why" % name)

        for ln, row in t.get("Access", []):
            self.nonempty("Access", ln, row, ("What", "How to get in (never the secret itself)"))
            assumed += self.source("Access", ln, row) == "assumed"

        tools = t.get("Tools")
        if tools is not None:
            seen = {}
            not_used = {}  # profile -> [(line, row says not used)]
            for ln, row in tools:
                name = "Tools"
                cap, prof = row["Capability"], row["Profile"]
                if cap not in CAPABILITIES:
                    self.err(ln, "Tools: Capability '%s' is not one of %s" % (cap, ", ".join(CAPABILITIES)))
                if prof not in PROFILES:
                    self.err(ln, "Tools: Profile '%s' is not one of %s" % (prof, " | ".join(PROFILES)))
                if (cap, prof) in seen:
                    self.err(ln, "Tools: row '%s / %s' appears more than once" % (cap, prof))
                seen[(cap, prof)] = ln
                self.nonempty(name, ln, row, ("Provider",))
                src = self.source(name, ln, row)
                chk = self.checked(name, ln, row)
                provider = row["Provider"].replace("`", "").strip()
                unused = provider.lower() == NOT_USED
                not_used.setdefault(prof, []).append((ln, unused))
                if src in ("detected", "proven") and chk == "-":
                    self.err(ln, "Tools: Source %s needs the date in Checked" % src)
                if src == "unknown" and row["Provider"] not in ("unknown", ""):
                    self.err(ln, "Tools: Source unknown needs Provider unknown")
                if unused and src not in (None, "user"):
                    self.err(ln, "Tools: Provider not used is the user's answer to the profile question; Source must be user")
                if src == "proven":
                    named = providers_named(row["Provider"])
                    if provider.lower() in NO_PROVIDER:
                        self.err(ln, "Tools: Source proven needs the provider whose call answered, not '%s'" % provider)
                    elif len(named) != 1:
                        self.err(ln, "Tools: Source proven names exactly one provider (one MCP server prefix or one CLI), "
                                     "the one whose call answered; found %d: %s. Several providers: Source detected"
                                 % (len(named), ", ".join(named)))
            for cap in CAPABILITIES:
                for prof in PROFILES:
                    if (cap, prof) not in seen:
                        self.err(tools[0][0] if tools else 1, "Tools: required row '%s / %s' is missing" % (cap, prof))
            fully = [p for p, rows in not_used.items() if rows and all(u for _, u in rows)]
            for prof, rows in sorted(not_used.items()):
                if any(u for _, u in rows) and prof not in fully:
                    self.err(next(l for l, u in rows if u), "Tools: profile '%s' says not used on some rows only; "
                             "write not used on every row of that profile or on none" % prof)
            if len([p for p in fully if p in PROFILES]) == len(PROFILES):
                self.err(tools[0][0], "Tools: every profile says not used; at least one profile runs the workflow")

        pq = t.get("Pending questions")
        for ln, row in pq or []:
            self.nonempty("Pending questions", ln, row, ("Question", "Default in use"))
            d = parse_date(row["Asked on"])
            if d is None:
                self.err(ln, "Pending questions: Asked on must be YYYY-MM-DD")
        if pq is not None and assumed and not pq:
            self.err(1, "%d row(s) have Source assumed but Pending questions is empty" % assumed)


def main(argv):
    if len(argv) == 2 and argv[1] in ("-h", "--help"):
        sys.stdout.write(__doc__)
        return 0
    if len(argv) != 2:
        usage("expected exactly one argument, the path to the adapter")
    path = argv[1]
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except IsADirectoryError:
        usage("%s is a directory; pass the adapter file (<plans dir>/PROJECT.md)" % path)
    except OSError as exc:
        usage("cannot read %s: %s" % (path, exc.strerror or exc))
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        sys.stdout.write("%s:1: file is not valid UTF-8\n" % path)
        return 1
    errors = Linter(path, text).run()
    for ln, msg in errors:
        sys.stdout.write("%s:%d: %s\n" % (path, ln, msg))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
