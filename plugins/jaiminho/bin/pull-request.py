#!/usr/bin/env python3
"""pull-request: find the GitHub pull request of a ticket, or push the approved commit and open it.

Usage:
  python3 pull-request.py find <document.md> --repo <work directory>
  python3 pull-request.py open <document.md> --repo <work directory> --base <branch>

document  04-implementation-report.md, or 01-change.md on the trivial path. Its front matter gives
          `branch`, `commit` and `head`, the last commit of the ticket (`commit` when it is empty).
find  Read-only. Prints pr=<url>|none, state=open|merged|none, merge_commit=<hash>|none (of a merged one),
      contains_head=yes|no, head and result=found|none: the open or merged pull request of `branch` (of any
      branch when the document records none) that contains `head`, also after a squash or rebase merge.
open  Pushes `head` to `branch` on origin, never forced, with the project's hooks, and opens the pull
      request into --base with the PR text (Title and Description of the 05-pr.md next to the document, or
      the PR section of 01-change.md), or reuses the open one, its text left alone. Safe to run again.
      Prints the lines of find with pushed=yes|no and result=opened|reused|exists (nothing to push).
      Refuses, and changes nothing, unless "Push and open the PR" is yes (the ticket's Overrides, else the
      adapter; an unclear line is no) and the approval matches the document's text. Also refuses, unless a
      pull request already contains `head`, when a closed one does, the open one has another base, the
      local branch is not at `head`, it is --base or origin's default branch, origin is not the repository
      gh works on (a fork), or a commit that --base on origin lacks is neither recorded in the document nor
      already in the open one (an earlier round of the ticket, for example).

GitHub only, through gh. Exit 0 done, 2 usage, 3 refused (reason=...), 4 git or gh failed (reason=...),
which never means that there is no pull request. Credentials in a message are removed.
Python 3 standard library only.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location(
    'doc_check', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'doc-check.py'))
dc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dc)

COMMIT_SECTION = re.compile(r'^## +(?:\d+\.\s*)?Commit\b', re.I)
CREDENTIAL = re.compile(r'(?<=://)[^/\s]*@|\b(?:gh[pousr]_|github_pat_)\w{8,}')
ENV = dict(os.environ, GH_PROMPT_DISABLED='1', GH_NO_UPDATE_NOTIFIER='1', NO_COLOR='1', GIT_TERMINAL_PROMPT='0')


def stop(code, reason):
    print('result=%s' % ('refused' if code == 3 else 'failed'))
    print('reason=%s' % CREDENTIAL.sub('', reason))
    sys.exit(code)


def git(top, *args):
    return subprocess.run(['git', '-C', top] + list(args), stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, errors='replace', env=ENV)


def gh(top, *args, body='', after='', read=json.loads):
    """What a gh command prints, read as JSON. A failure ends the run: it is never read as "no pull request".
    The one exception is a commit that GitHub does not have, which no pull request contains."""
    try:
        p = subprocess.run(['gh'] + list(args), cwd=top, input=body, capture_output=True, text=True,
                           errors='replace', env=ENV, timeout=60)
        if p.returncode == 0:
            return read(p.stdout)
        said = p.stderr.strip()[:400] or 'exit %d' % p.returncode
    except subprocess.TimeoutExpired:
        said = 'no answer in 60 seconds'
    except ValueError:
        said = 'the answer is not JSON'
    if args[0] == 'api' and 'No commit found' in said and 'HTTP 422' in said:
        return []
    stop(4, 'gh %s failed%s: %s' % (' '.join(args[:2]), after, said))


def find_pr(top, page, branch, head):
    """((url, state, merge commit) of the open or merged pull request that contains head, or None; when it is
    None, the pull requests of the branch, each with holds)."""
    host, owner, name = page.split('/')[2:5]
    path = 'repos/%s/%s/commits/%s/pulls?per_page=100' % (owner, name, head)
    for pr in gh(top, 'api', path, '--hostname', host):
        if (pr['state'] == 'open' or pr['merged_at']) and branch in ('', pr['head']['ref']):
            return (pr['html_url'], *(('open', '') if pr['state'] == 'open' else ('merged', pr['merge_commit_sha']))), []
    # GitHub leaves out of that answer the closed pull requests and the open ones from a fork.
    prs = gh(top, 'pr', 'list', '--repo', page, '--head', branch, '--state', 'all', '--json',
                  'url,state,headRefOid,baseRefName,isCrossRepository,commits,mergeCommit') if branch else []
    for pr in prs:
        pr['holds'] = head in [pr['headRefOid']] + [c['oid'] for c in pr['commits']]
        if pr['holds'] and pr['state'] != 'CLOSED':
            return (pr['url'], pr['state'].lower(), (pr['mergeCommit'] or {}).get('oid')), []
    return None, prs


def report(pr, head, result, pushed=''):
    url, state, merge = pr or ('none', 'none', '')
    print('pr=%s\nstate=%s\nmerge_commit=%s' % (url, state, merge or 'none'))
    print('contains_head=%s\nhead=%s%s\nresult=%s' % ('yes' if pr else 'no', head, pushed and '\npushed=' + pushed, result))
    return 0


def says(path, section, exact):
    """yes or no when the section names the option, else None. Only exact lines are yes; a code fence or an
    unclosed comment is no."""
    before, *found = re.split(r'(?im)^#+ *(?:\d+\. *)?%s\b.*$' % section, dc.read(path))
    text = dc.strip_comments('\n'.join(re.split(r'(?m)^## ', part)[0] for part in found))
    lines = [' '.join(line.split()) for line in text.split('\n')]
    said = [line for line in lines if 'push and open' in line.lower()]
    if found and ('<!--' in dc.strip_comments(before) + text or any(re.match('```|~~~', line) for line in lines)):
        return 'no'
    return ('yes' if all(re.fullmatch(exact, line, re.I) for line in said) else 'no') if said else None


def option(doc):
    folder = os.path.dirname(os.path.realpath(doc))
    ticket = os.path.join(folder, re.sub(r'^\d+-', '', os.path.basename(folder)) + '.md')
    said = says(ticket, 'Overrides', r'(?:[-*] )?Push and open the PR ?: ?yes') if os.path.isfile(ticket) else None
    for adapter in (os.path.join(folder, up, 'PROJECT.md') for up in ('..', '../..')):  # layout flat, board
        if said is None and os.path.isfile(adapter):
            return says(adapter, 'Workflow options', r'\| ?Push and open the PR ?\| ?yes ?\|[^|]*\|')
    return said


def same_repo(url, page):
    """Whether a URL of origin is the GitHub repository at page. An ssh host alias has no dot."""
    host = re.match(r'(?:\w+://)?(?:[^/]*@)?([^/:]+\.[^/:]+)[:/]', url)
    if host and page.split('/')[2].lower() not in host.group(1).lower():
        return False
    return re.split('[/:]', re.sub(r'(\.git)?/*$', '', url.lower()))[-2:] == page.lower().split('/')[3:5]


def open_pr(doc, fm, sha, top, page, branch, commit, head, base):
    if option(doc) != 'yes':
        stop(3, '"Push and open the PR" is not plainly yes in the ticket\'s Overrides or the adapter: the user pushes '
                'and opens the PR')
    if fm.get('approval') != 'approved' or not fm.get('approved_on') or fm.get('approval_sha256') != sha:
        stop(3, 'no recorded approval that matches the text of %s: run the gate' % doc)
    pr, listed = find_pr(top, page, branch, head)
    if pr:
        return report(pr, head, 'exists', 'no')
    closed = [p['url'] for p in listed if p['holds']]
    if closed:
        stop(3, '%s has this commit and was closed without a merge: the user reopens it or opens another' % closed[0])
    mine = next((p for p in listed if p['state'] == 'OPEN' and not p['isCrossRepository']), None)
    if mine and mine['baseRefName'] != base:
        stop(3, '%s is open into %s, not %s: the user changes its base or pushes' % (mine['url'], mine['baseRefName'], base))
    local = git(top, 'rev-parse', '--verify', '--quiet', 'refs/heads/%s' % branch).stdout.strip()
    if local != head:
        stop(3, 'the local branch %s is at %s, the approved commit is %s' % (branch, local or 'no commit', head))
    text = doc if os.path.basename(doc) == dc.TRIVIAL_DOC else os.path.join(os.path.dirname(doc), '05-pr.md')
    title, body = dc.pr_text(text) if os.path.isfile(text) else ('', '')
    if not title or '\n' in title or not body.strip():
        stop(3, 'no one-line PR title with a description in %s: write the PR text first' % text)
    urls = [u for push in ([], ['--push']) for u in git(top, 'remote', 'get-url', '--all', *push, 'origin').stdout.splitlines()]
    if not urls or not all(same_repo(u, page) for u in urls):
        stop(3, 'origin is not only %s, the repository gh works on: the user pushes and opens the PR' % page)
    p = git(top, 'ls-remote', '--symref', 'origin', 'HEAD', 'refs/heads/' + base, 'refs/heads/' + branch)
    if p.returncode != 0:
        stop(4, 'cannot read origin: %s' % p.stderr.strip())
    default = re.search(r'^ref: refs/heads/(\S+)\tHEAD$', p.stdout, re.M)
    remote = {ref: oid for oid, ref in (line.split('\t') for line in p.stdout.splitlines())}
    if not default or branch in (base, default.group(1)):
        stop(3, '%s is the base branch or the default branch of origin (or origin names no default)' % branch)
    p = git(top, 'fetch', '--quiet', '--no-tags', '--no-recurse-submodules', '--refmap=', 'origin', 'refs/heads/' + base)
    known = git(top, 'rev-list', head, '--not', remote.get('refs/heads/' + base, base))
    if p.returncode or known.returncode:
        stop(4, 'cannot compare with %s on origin: %s' % (base, (p.stderr + known.stderr).strip()))
    recorded = re.findall(r'(?m)^[0-9a-f]{40,}$', dc.section_text(dc.read(doc), COMMIT_SECTION)) + [commit, head]
    recorded += [c['oid'] for c in mine['commits']] if mine else []
    others = [c for c in known.stdout.split() if c not in recorded]
    if others:
        stop(3, 'a push would publish commits the approval does not cover: %s. The user pushes and opens the PR' % ', '.join(others))
    if not known.stdout.strip():
        stop(3, '%s on origin already has %s: there is nothing to open' % (base, head))
    pushed = 'no' if remote.get('refs/heads/' + branch) == head else 'yes'
    if pushed == 'yes':
        p = git(top, 'push', '--no-follow-tags', '--recurse-submodules=check', 'origin', '%s:refs/heads/%s' % (head, branch))
        if p.returncode != 0:
            stop(4, 'git push failed, no PR opened (never forced, no hook bypassed):\n%s' % (p.stdout + p.stderr).strip())
    if mine:
        return report((mine['url'], 'open', ''), head, 'reused', pushed)
    again = ' (the branch is pushed; run this command again)'
    out = gh(top, 'pr', 'create', '--repo', page, '--head=' + branch, '--base=' + base, '--title=' + title,
             '--body-file', '-', body=body.strip() + '\n', after=again, read=str)
    url = re.findall(r'https?://\S+/pull/\d+', out)
    if not url:
        stop(4, 'gh pr create printed no URL' + again)
    return report((url[-1], 'open', ''), head, 'opened', pushed)


def main():
    _, forms, about = __doc__.split('\n\n', 2)
    ap = argparse.ArgumentParser(usage=forms[7:], epilog=about, allow_abbrev=False,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('find', 'open'))
    ap.add_argument('document')
    ap.add_argument('--repo', required=True)
    ap.add_argument('--base')
    a = ap.parse_args()
    if not os.path.isfile(a.document) or bool(a.base) != (a.command == 'open'):
        ap.error('takes one document; --base goes with open, and only there')
    fm, sha, _ = dc.facts(a.document)
    fm = fm or {}
    commit, branch = fm.get('commit', ''), fm.get('branch', '')
    if commit == 'none':
        stop(3, 'no file changed (commit: none): this ticket has no PR')
    if not commit or a.base and not branch:
        stop(3, 'the front matter of %s records no %s' % (a.document, 'branch' if commit else 'commit'))
    top, oids = git(a.repo, 'rev-parse', '--show-toplevel').stdout.rstrip('\n'), []
    for name in (commit, fm.get('head') or commit):
        p = git(top or a.repo, 'rev-parse', '--verify', '--quiet', name + '^{commit}')
        if not re.fullmatch('[0-9a-f]{7,64}', name) or p.returncode != 0:
            stop(3, 'not a commit of the git repository %s: %s' % (top or a.repo, name))
        oids.append(p.stdout.strip())
    if not shutil.which('gh'):
        stop(4, 'gh is not installed')
    page = gh(top, 'repo', 'view', '--json', 'url')['url']
    if a.command == 'open':
        return open_pr(a.document, fm, sha, top, page, branch, *oids, a.base)
    pr, _ = find_pr(top, page, branch, oids[1])
    return report(pr, oids[1], 'found' if pr else 'none')


if __name__ == '__main__':
    sys.exit(main())
