#!/usr/bin/env python3
"""wait-review: wait until an automated reviewer has reviewed a pull request.

Usage (through the shell wrapper, which runs this file with python3 -I):
  bash wait-review.sh <pr-number-or-url> [--reviewer <login>] [--since <iso8601|commit-sha>]
                      [--interval <seconds>] [--max-minutes <minutes>] [--json]

  <pr-number-or-url>  a number (42 or #42: the repository of the current directory), a GitHub
                      pull request URL (https://<host>/<owner>/<repo>/pull/<n>) or a GitLab merge
                      request URL (https://<host>/<group>/<project>/-/merge_requests/<n>).
  --reviewer          the reviewer's login, default coderabbitai[bot]. A trailing [bot] and the
                      case are ignored when logins are compared.
  --since             only activity at or after this time counts: an ISO 8601 time (UTC when it
                      has no offset) or a commit hash (its committer date). Default: the committer
                      date of the pull request's head commit.
  --interval          seconds between polls, default 60, at least 1.
  --max-minutes       how long this invocation may run, default 9, more than 0 and at most 9
                      (fractions allowed), so one call stays under the 10-minute limit of Claude
                      Code's Bash tool. A longer wait is several calls.
  --json              print the summary as one JSON object instead of "key: value" lines.

Each poll reads the reviewer's reviews and comments: on GitHub through `gh api` (reviews and issue
comments of the pull request), on GitLab through `glab api` (merge request notes). The review is
done when the reviewer has a review submitted at or after --since, or a comment created or edited
at or after --since whose text does not match an in-progress marker (in progress, is reviewing,
currently reviewing; case ignored). The tool follows the URL's host; for a number, the current
directory's `origin` remote (a host with "gitlab" in its name means GitLab), otherwise whichever
of gh and glab is installed, gh first.

Exit codes:
  0  done: the summary (state, counts of reviews and comments, the review state, the URLs)
  2  usage error, one line on stderr
  3  timeout: the summary with the last observed state
  4  gh or glab (whichever the pull request needs) or python3 is not installed, one line on stderr
  5  the pull request could not be read (not authenticated, not found, network), one line on stderr

Read-only: it only reads through the forge API. It prints no comment text and no credentials.
Python 3 standard library only.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse

USAGE = ("usage: wait-review.sh <pr-number-or-url> [--reviewer <login>] [--since <iso8601|commit-sha>] "
         "[--interval <seconds>] [--max-minutes <minutes>] [--json]")
DEFAULT_REVIEWER = "coderabbitai[bot]"
IN_PROGRESS = re.compile(r"in progress|is reviewing|currently reviewing", re.I)
MAX_MINUTES = 9.0
CALL_TIMEOUT = 60.0
SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:[.,](\d+))?)?)?"
                    r"\s*(Z|[+-]\d{2}(?::?\d{2})?)?$", re.I)
GH_URL_RE = re.compile(r"^https?://([^/\s]+)/([^/\s]+/[^/\s]+)/pull/(\d+)(?:[/?#].*)?$")
GL_URL_RE = re.compile(r"^https?://([^/\s]+)/(\S+?)/-/merge_requests/(\d+)(?:[/?#].*)?$")
SECRET_RE = re.compile(r"\b(?:gh[pousr]_|github_pat_|glpat-)[A-Za-z0-9_-]{8,}")


class ToolError(Exception):
    pass


def die(code, msg):
    sys.stderr.write("wait-review: %s\n" % msg)
    sys.exit(code)


def usage(msg):
    die(2, "%s; %s" % (msg, USAGE))


def parse_time(text):
    """ISO 8601 text -> aware UTC datetime, or None."""
    m = ISO_RE.match(text.strip())
    if not m:
        return None
    y, mo, d, h, mi, s, frac, tz = m.groups()
    try:
        micro = int((frac or "0")[:6].ljust(6, "0"))
        dt = datetime.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(s or 0), micro)
    except ValueError:
        return None
    offset = datetime.timedelta(0)
    if tz and tz.upper() != "Z":
        sign = -1 if tz[0] == "-" else 1
        digits = tz[1:].replace(":", "")
        offset = sign * datetime.timedelta(hours=int(digits[:2]), minutes=int(digits[2:4] or 0))
    return (dt - offset).replace(tzinfo=datetime.timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else ""


def norm_login(login):
    login = (login or "").strip().lower()
    return login[:-5] if login.endswith("[bot]") else login


def parse_args(argv):
    opts = {"reviewer": DEFAULT_REVIEWER, "since": None, "interval": 60.0, "max_minutes": MAX_MINUTES,
            "json": False, "target": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            sys.stdout.write(__doc__)
            sys.exit(0)
        if a == "--json":
            opts["json"] = True
            i += 1
            continue
        if a in ("--reviewer", "--since", "--interval", "--max-minutes"):
            if i + 1 >= len(argv) or not argv[i + 1].strip():
                usage("%s needs a value" % a)
            opts[a[2:].replace("-", "_")] = argv[i + 1]
            i += 2
            continue
        if a.startswith("-") and not re.match(r"^-\d", a):
            usage("unknown option %s" % a)
        if opts["target"] is not None:
            usage("one pull request only")
        opts["target"] = a
        i += 1
    if opts["target"] is None:
        usage("the pull request number or URL is missing")
    for key, name, low, high in (("interval", "--interval", 1.0, None), ("max_minutes", "--max-minutes", 0.0, MAX_MINUTES)):
        try:
            v = float(opts[key])
        except (TypeError, ValueError):
            usage("%s must be a number" % name)
        if v != v or v < low or (key == "max_minutes" and v <= 0) or (high is not None and v > high):
            if key == "interval":
                usage("--interval must be at least 1 second")
            usage("--max-minutes must be more than 0 and at most 9 (the Bash tool stops a command after 10 minutes)")
        opts[key] = v
    if not norm_login(opts["reviewer"]):
        usage("--reviewer needs a login")
    return opts


def parse_target(text):
    """-> (forge or None, host or None, repo path or None, number)."""
    t = text.strip()
    m = re.match(r"^#?(\d+)$", t)
    if m:
        return None, None, None, int(m.group(1))
    m = GL_URL_RE.match(t)
    if m:
        return "gitlab", m.group(1), m.group(2), int(m.group(3))
    m = GH_URL_RE.match(t)
    if m:
        return "github", m.group(1), m.group(2), int(m.group(3))
    usage("'%s' is not a pull request number or a GitHub or GitLab pull request URL" % t)


def origin_forge():
    git = shutil.which("git")
    if not git:
        return None
    try:
        out = subprocess.run([git, "remote", "get-url", "origin"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=10, check=False).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return None
    url = out.strip().lower()
    m = re.match(r"^(?:[a-z+]+://)?(?:[^@/]+@)?([^/:]+)", url)
    host = m.group(1) if m else ""
    if "gitlab" in host:
        return "gitlab"
    if "github" in host:
        return "github"
    return None


def choose_tool(forge):
    gh, glab = shutil.which("gh"), shutil.which("glab")
    if not gh and not glab:
        die(4, "neither gh nor glab is on PATH; install the CLI of the forge (GitHub: gh, GitLab: glab) and log in")
    if forge is None:
        forge = "github" if gh else "gitlab"
    if forge == "github" and not gh:
        die(4, "gh is not on PATH; the pull request is on GitHub: install gh and run gh auth login")
    if forge == "gitlab" and not glab:
        die(4, "glab is not on PATH; the merge request is on GitLab: install glab and run glab auth login")
    return forge, (gh if forge == "github" else glab)


class Forge:
    def __init__(self, kind, tool, host, repo, number, deadline):
        self.kind, self.tool, self.host, self.repo, self.number = kind, tool, host, repo, number
        self.deadline = deadline
        self.mr_url = ""
        if kind == "github":
            self.base = "repos/%s" % (repo or "{owner}/{repo}")
        else:
            self.base = "projects/%s" % (urllib.parse.quote(repo, safe="") if repo else ":id")
        self.env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", NO_COLOR="1",
                        GLAB_NO_PROMPT="1", NO_PROMPT="1", GH_PAGER="cat", PAGER="cat")

    def api(self, path, paginate=False):
        cmd = [self.tool, "api"]
        if self.host:
            cmd += ["--hostname", self.host]
        if paginate:
            cmd.append("--paginate")
        cmd.append(path)
        limit = max(1.0, min(CALL_TIMEOUT, self.deadline - time.monotonic()))
        try:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                  env=self.env, timeout=limit, check=False)
        except subprocess.TimeoutExpired:
            raise ToolError("%s api %s did not answer within %ds" % (os.path.basename(self.tool), path.split("?")[0], limit))
        except OSError as exc:
            raise ToolError("%s could not run: %s" % (os.path.basename(self.tool), exc.strerror or exc))
        if proc.returncode != 0:
            lines = [l.strip() for l in proc.stderr.decode("utf-8", "replace").splitlines() if l.strip()]
            msg = SECRET_RE.sub("<redacted>", lines[0] if lines else "exit %d" % proc.returncode)[:200]
            raise ToolError("%s api %s failed: %s" % (os.path.basename(self.tool), path.split("?")[0], msg))
        return decode_json(proc.stdout.decode("utf-8", "replace"), path)

    def pr(self):
        if self.kind == "github":
            d = self.api("%s/pulls/%d" % (self.base, self.number))
            head = d.get("head") or {}
            state = "merged" if d.get("merged") else d.get("state", "")
            return {"url": d.get("html_url", ""), "state": state, "head": head.get("sha", "")}
        d = self.api("%s/merge_requests/%d" % (self.base, self.number))
        return {"url": d.get("web_url", ""), "state": d.get("state", ""), "head": d.get("sha", "")}

    def commit_time(self, sha):
        if self.kind == "github":
            d = self.api("%s/commits/%s" % (self.base, sha))
            text = ((d.get("commit") or {}).get("committer") or {}).get("date", "")
        else:
            d = self.api("%s/repository/commits/%s" % (self.base, sha))
            text = d.get("committed_date", "")
        t = parse_time(text or "")
        if t is None:
            raise ToolError("commit %s has no readable committer date" % sha[:12])
        return t

    def poll(self, reviewer, since):
        """-> dict with reviews, comments (each a list of dicts) and done."""
        who = norm_login(reviewer)
        reviews, comments = [], []
        if self.kind == "github":
            for r in as_list(self.api("%s/pulls/%d/reviews?per_page=100" % (self.base, self.number), True)):
                t = parse_time(r.get("submitted_at") or "")
                if norm_login((r.get("user") or {}).get("login")) == who and t and t >= since:
                    reviews.append({"time": t, "state": r.get("state", ""), "url": r.get("html_url", "")})
            path = "%s/issues/%d/comments?per_page=100&since=%s" % (self.base, self.number, iso(since))
            for c in as_list(self.api(path, True)):
                t = parse_time(c.get("updated_at") or c.get("created_at") or "")
                if norm_login((c.get("user") or {}).get("login")) == who and t and t >= since:
                    comments.append({"time": t, "url": c.get("html_url", ""),
                                     "in_progress": bool(IN_PROGRESS.search(c.get("body") or ""))})
        else:
            path = "%s/merge_requests/%d/notes?per_page=100&sort=asc" % (self.base, self.number)
            for n in as_list(self.api(path, True)):
                if n.get("system"):
                    continue
                t = parse_time(n.get("updated_at") or n.get("created_at") or "")
                if norm_login((n.get("author") or {}).get("username")) == who and t and t >= since:
                    comments.append({"time": t, "url": "%s#note_%s" % (self.mr_url, n.get("id", "")),
                                     "in_progress": bool(IN_PROGRESS.search(n.get("body") or "")),
                                     "inline": n.get("type") == "DiffNote"})
        reviews.sort(key=lambda r: r["time"])
        comments.sort(key=lambda c: c["time"])
        done = bool(reviews) or any(not c["in_progress"] for c in comments)
        return {"reviews": reviews, "comments": comments, "done": done}

    def inline_count(self, reviewer, since, polled):
        if self.kind == "gitlab":
            return sum(1 for c in polled["comments"] if c.get("inline"))
        who, n = norm_login(reviewer), 0
        for c in as_list(self.api("%s/pulls/%d/comments?per_page=100" % (self.base, self.number), True)):
            t = parse_time(c.get("created_at") or "")
            if norm_login((c.get("user") or {}).get("login")) == who and t and t >= since:
                n += 1
        return n


def decode_json(text, path):
    """One JSON value, or the concatenated pages that --paginate prints."""
    dec, i, values = json.JSONDecoder(), 0, []
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            break
        try:
            v, i = dec.raw_decode(text, i)
        except ValueError:
            raise ToolError("the answer to %s is not JSON" % path.split("?")[0])
        values.append(v)
    if not values:
        raise ToolError("the answer to %s is empty" % path.split("?")[0])
    if len(values) == 1:
        return values[0]
    merged = []
    for v in values:
        merged.extend(v if isinstance(v, list) else [v])
    return merged


def as_list(v):
    return v if isinstance(v, list) else []


def observed(polled, reviewer):
    if polled is None:
        return "nothing read yet"
    if polled["reviews"]:
        r = polled["reviews"][-1]
        return "%s submitted a review (%s) at %s" % (reviewer, r["state"] or "no state", iso(r["time"]))
    final = [c for c in polled["comments"] if not c["in_progress"]]
    if final:
        return "%s commented at %s" % (reviewer, iso(final[-1]["time"]))
    if polled["comments"]:
        return "%s review in progress (comment updated %s)" % (reviewer, iso(polled["comments"][-1]["time"]))
    return "no review or comment from %s since the start time" % reviewer


def main(argv):
    opts = parse_args(argv)
    forge_kind, host, repo, number = parse_target(opts["target"])
    if forge_kind is None:
        forge_kind = origin_forge()
    forge_kind, tool = choose_tool(forge_kind)
    started = time.monotonic()
    deadline = started + opts["max_minutes"] * 60.0
    f = Forge(forge_kind, tool, host, repo, number, deadline)
    reviewer = opts["reviewer"].strip()

    try:
        pr = f.pr()
        f.mr_url = pr["url"]
        if opts["since"]:
            text = opts["since"].strip()
            if SHA_RE.match(text) and not ISO_RE.match(text):
                since, since_from = f.commit_time(text), "commit %s" % text[:12]
            else:
                since = parse_time(text)
                if since is None:
                    usage("--since must be an ISO 8601 time or a commit hash")
                since_from = "given"
        else:
            if not pr["head"]:
                raise ToolError("the pull request has no head commit")
            since, since_from = f.commit_time(pr["head"]), "head commit %s" % pr["head"][:12]
    except ToolError as exc:
        die(5, "cannot read the pull request: %s" % exc)

    polls, polled, last_error = 0, None, None
    while True:
        t0 = time.monotonic()
        try:
            polled = f.poll(reviewer, since)
            last_error = None
        except ToolError as exc:
            if polled is None and polls == 0:
                die(5, "cannot read the pull request: %s" % exc)
            last_error = str(exc)
        polls += 1
        if polled is not None and polled["done"] and last_error is None:
            break
        now = time.monotonic()
        nap = min(opts["interval"], deadline - now - (now - t0))
        if nap <= 0:
            break
        time.sleep(nap)

    done = polled is not None and polled["done"] and last_error is None
    inline = None
    if done:
        try:
            inline = f.inline_count(reviewer, since, polled)
        except ToolError:
            inline = None
    summary = {
        "state": "done" if done else "timeout",
        "pr": pr["url"],
        "pr_state": pr["state"],
        "forge": forge_kind,
        "reviewer": reviewer,
        "since": iso(since),
        "since_from": since_from,
        "reviews": len(polled["reviews"]) if polled else 0,
        "review_state": (polled["reviews"][-1]["state"] or "none") if polled and polled["reviews"] else "none",
        "comments": len(polled["comments"]) if polled else 0,
        "comments_in_progress": sum(1 for c in polled["comments"] if c["in_progress"]) if polled else 0,
        "inline_comments": inline,
        "last_observed": observed(polled, reviewer),
        "waited_seconds": int(round(time.monotonic() - started)),
        "polls": polls,
        "error": last_error,
        "urls": ([r["url"] for r in polled["reviews"]] + [c["url"] for c in polled["comments"]]) if polled else [],
    }
    if opts["json"]:
        sys.stdout.write(json.dumps(summary, indent=2) + "\n")
    else:
        out = [
            "state: %s" % summary["state"],
            "pr: %s (%s)" % (summary["pr"], summary["pr_state"]),
            "reviewer: %s" % reviewer,
            "since: %s (%s)" % (summary["since"], since_from),
            "reviews: %d" % summary["reviews"],
            "review state: %s" % summary["review_state"],
            "comments: %d (%d in progress)" % (summary["comments"], summary["comments_in_progress"]),
        ]
        if done:
            out.append("inline comments: %s" % ("unknown" if inline is None else inline))
        out.append("last observed: %s" % summary["last_observed"])
        out.append("waited: %ds in %d poll%s" % (summary["waited_seconds"], polls, "" if polls == 1 else "s"))
        if last_error:
            out.append("error: %s" % last_error)
        out += ["url: %s" % u for u in summary["urls"]]
        sys.stdout.write("\n".join(out) + "\n")
    return 0 if done else 3


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
