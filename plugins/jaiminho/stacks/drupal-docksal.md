# Stack pack: drupal-docksal

Drupal 9, 10 or 11 run locally with Docksal (`fin`). Some projects are built on a starter kit
that adds a CI directory, `.bin/` and `project/`; none of that is required.

Read this pack after the driver (`skills/onboard/SKILL.md`). The driver's safety rules always apply.
This pack adds the Drupal and Docksal facts, the commands to try, and the questions to ask.

## 1. Detection

The pack applies when both are true:

- **Drupal**: `composer.json` requires `drupal/core`, `drupal/core-recommended` or
  `drupal/core-composer-scaffold`, or `<docroot>/core/lib/Drupal.php` exists (`docroot/` or `web/`).
- **Docksal**: `.docksal/` exists with `docksal.env` or `docksal.yml`.

Supporting signals (record them, they do not decide): `.docksal/commands` (in some starter kits a symlink to
`.bin/`), `drush/sites/*.site.yml`, `sites.php`, a CI starter directory, a `.env` file (its presence only:
it is never opened).

Not this pack, use `_generic.md` and record the Drupal facts by hand: Drupal with `.lando.yml` or
`.ddev/` and no `.docksal/`; `.docksal/` without Drupal (a Node site run in Docksal).
When `.lando.yml` and `.docksal/` both exist, Docksal wins if the docs (CLAUDE.md, README) use `fin`.

## 2. Facts to read (Detect)

Read files with the Read tool. Never open the files the driver's "Secrets" section lists: here
that means `.env`, `.docksal/docksal.env`, `.docksal/docksal-local.env`, `settings*.php` and
`shield.settings.yml`. Fill the adapter rows named in brackets.

| Fact | Where |
|---|---|
| Docksal project name [Local environment] | the compose project label of the project's containers (command A); with no containers, the repo directory name, Docksal's default (say so in Notes) |
| Local hostnames [Sites and URLs, local] | the `io.docksal.virtual-host` label of the project's containers (command A); `io.docksal.virtual-host` labels in `.docksal/docksal.yml`; `*.docksal.site` keys of `sites.php`; `local.uri` of each alias file |
| Docroot | `docroot/` or `web/` on disk, the one that holds `core/lib/Drupal.php` |
| Sites [Sites and URLs] | directories of `<docroot>/sites/` (often a symlink to `project/sites/`) that hold a `settings.php` (Glob for its presence; never open it); `all` and `simpletest` are not sites |
| Host to site map | `sites.php`: `$sites['<host>'] = '<dir>'`. Entries built from `getenv()` are CI preview hosts, not fixed URLs |
| Drush aliases | `drush/sites/<group>.site.yml`: each top-level key is an environment (`local`, `dev`, `stage`, `prod`, ...) with `uri`. A commented-out key is not available: say so in Notes |
| Remote URLs [dev, stage, prod] | `uri` of the alias environments (add `https://` when there is no scheme); `sites.php` hosts starting with `dev.` or `stage.` as a fallback. A `uri` that is not a host name (`default`, `trials`) is a site selector, not a URL |
| Hosting [Hosting] | Acquia: `ac-site`/`ac-env` in aliases (command B lists the alias files that have them), `*.acquia-sites.com` alias hosts, `.acquia-cli.yml`. Pantheon: `pantheon.yml`, `pantheon.upstream.yml`, `*.pantheonsite.io` aliases. Platform.sh: `.platform.app.yaml`. Per-branch preview environments: a CI directory that deploys them, a preview alias in the drush alias files |
| Basic auth on remote sites [Access] | Shield module config `shield.settings.yml` (command C finds it), often one per environment split (`project/config/envs/<env>/`); `AuthType Basic` in `.htaccess` files. Record the file path and the module's key names `credentials.shield.user` and `credentials.shield.pass`; never open the file, it holds the credentials |
| Custom fin commands | `.docksal/commands/**` (or `.bin/`). The `##` header lines are the help text. A file with the name of a `fin` built-in overrides it |
| Test tooling on disk [Run and verify] | `project/tests/phpunit.xml`, `phpunit.xml(.dist)`, `vendor/bin/phpunit`; `behat.yml`; `project/tests/cypress/`; `playwright.config.*`; `project/tests/vrt/`; composer scripts `test*`; `.docksal/commands/test/*` and the paths each one checks |
| Lint tooling | composer scripts `phpcs`, `phpcbf`, `twig-lint`; the phpcs ruleset (`--standard=` in the script) and whether it sets `<arg name="cache"`; `fin validate` and what its script runs |
| Theme and breakpoints [Design, Widths to measure] | `project/themes/*/` or `<docroot>/themes/custom/*/` on disk; `<theme>.breakpoints.yml` media queries |
| Design asset directory [Design] | a documented asset path (CLAUDE.md "Figma", `dirForAssetWrites`); else `<theme>/images` if it exists |
| Config sync | directories that hold `core.extension.yml` (often `project/config/<site>/`), found with Glob; config splits. `settings*.php` are never opened |

Commands for the facts above (read-only, one per call). A asks docker for the labels of the
project's containers, running or stopped (`<main>` is the main checkout path of pass 0); empty
when they were never created. B searches only YAML alias files. C prints paths only.

```
A: docker ps -a --filter 'label=com.docker.compose.project.working_dir=<main>/.docksal' --format '{{.Label "com.docker.compose.project"}} {{.Names}} {{.Label "io.docksal.virtual-host"}}'
B: grep -rlEs '^[[:space:]]*ac-(site|env):' --include='*.yml' --include='*.yaml' --exclude-dir=worktrees --exclude-dir=node_modules --exclude-dir=vendor --exclude-dir=.git --exclude='.env' --exclude='.env.*' --exclude='*.env' --exclude='settings*.php' --exclude='.mcp.json' --exclude='.claude.json' --exclude='.credentials.json' drush/sites
C: find . -name shield.settings.yml -not -path './vendor/*' -not -path '*/node_modules/*' -not -path '*/worktrees/*' -not -path './.git/*'
```

The default branch comes from git (the driver).

Multisite: one row per site and environment in Sites and URLs. Site = the directory name under
`sites/`. The drush alias group can differ from the directory (`default` can be `@examplecorp`):
match an alias file's `local.uri` host to the `sites.php` entry for that host. Record the alias in
the local row's Notes (`drush @<group>.local`). When the alias group equals the directory, say so once.
Hostnames of a git worktree may carry a prefix (look for `WORKTREE_HOST_PREFIX` in `sites.php`).
The adapter serves every worktree of the repository, so the local URL rows are the main
checkout's hosts; when such a prefix exists, write the pattern once in the local rows' Notes
(`in a linked worktree: <prefix>-<host>`), never one worktree's prefixed URL as the row's URL.

## 3. Never run during onboarding

On top of the driver's list:

- `fin start`, `fin up`, `fin stop`, `fin restart`, `fin reset`, `fin rm`, `fin project ...`,
  `fin system ...`, `fin init`, `fin rebuild`, `fin maker`, `fin make/*`, `fin import`, `fin export`,
  `fin db/*`, `fin s3/*`, `fin deploy`, `fin sync`, `fin git/*`, `fin worktree/*`, `fin fix-perms`,
  `fin clear-cache`, `fin theme`, `fin npm`, `fin yarn`, `fin composer install|update|require`.
- `fin ps`, `fin status`, `fin pl`: they look read-only but run Docksal's environment check, which on
  Linux may call `sudo ip addr add` and rewrite the resolver configuration. Use `docker ps` instead.
- `fin validate`, when it is a project script: some starter kits run `xdebug off` in the cli container
  before linting. Read the script; when it changes container state, record it `not-run` with that reason.
- Drush: `cr`, `cim`, `cex`, `updb`, `deploy`, `en`, `pmu`, `cset`, `cdel`, `state:set`, `cron`,
  `queue:run`, `sql:*`, `user:password`, `php:eval`, `php:script`, `sapi-*`, `search-api:*`, any
  command on a remote alias (`@<site>.dev`, `.stage`, `.prod`: they open SSH sessions to the hosting).
- Tests, except the one listed under "Test commands that may run" in section 4: `fin test/*`,
  `composer test*`, kernel, functional and existing-site PHPUnit suites (they write to the
  database and to `sites/simpletest`), Behat, Cypress, Playwright, VRT (screenshots and reports).
  Record them `not-run` with that reason, after checking that what they need exists.
- `phpcbf`, `fin validate --fix`, any theme or asset build.

## 4. Commands to try (Prove)

Run them in this order, one probe per tool call: `probe <label> -- <command>` is the driver's
probe script (pass 2), and the command after `--` is written exactly as below. Record the exit
status from the probe's `exit:` line. Use the Docksal project name as `<project>`. Stop at the
first precondition that fails and record the rest `not-run` with the reason.

1. **Environment status.** Precondition: `docker` exists.
   ```
   probe env-status -- docker ps --filter label=com.docker.compose.project=<project> --format '{{.Names}} {{.Status}}'
   ```
   Proven when docker answers. Up containers are listed (`<project>_cli_1`, `_web_1`, `_db_1`); an
   empty answer means the environment is down. Both are a proven status: write which in Notes.
   Expected result cell: `docker answers; the project's containers listed Up when it is up`.
2. **Proxy auto-start.** Precondition: a `docksal-vhost-proxy` container is listed by `docker ps`.
   ```
   probe proxy-autostart -- docker inspect docksal-vhost-proxy --format '{{range .Config.Env}}{{$k := index (split . "=") 0}}{{if or (eq $k "PROJECT_AUTOSTART") (eq $k "PROJECT_INACTIVITY_TIMEOUT")}}{{println .}}{{end}}{{end}}'
   ```
   The template prints only those two variables; no other value of the proxy's environment
   reaches the output or the capture file. `PROJECT_AUTOSTART` is not an adapter row; it decides step 3.
3. **Open the home page**, once per in-scope local host. Precondition: the `web` container is Up.
   Never request a local URL while the project is down: with `PROJECT_AUTOSTART=1` the proxy starts
   the project on the first request.
   ```
   probe home-<host> -- curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 15 http://<host>/
   ```
   200, or a 30x to the same site, is proven. 5xx, `000` or a redirect elsewhere is failing.
4. **Site status.** Precondition: the `cli` container is Up. Never request other fields: the full
   status can include database credentials.
   ```
   probe drush-status -- fin drush @<group>.local status --fields=bootstrap,db-status,drupal-version,uri
   ```
   (single site without aliases: `fin drush status --fields=bootstrap,db-status,drupal-version,uri`).
   Proven when it prints `Drupal bootstrap : Successful` and `Database : Connected`.
5. **Log in as admin.** Precondition: step 4 proven. Record the command
   `fin drush @<group>.local uli --no-browser` and prove it with (one quoted argument, because of
   the pipe; this grep reads the pipe and opens no file):
   ```
   probe uli -- 'fin drush @<group>.local uli --no-browser | grep -c /user/reset/'
   ```
   Proven when it exits 0 and prints `1`. The link itself is a credential: the grep counts it, so
   it never reaches the screen or the capture file. Never run uli without that pipe.
6. **Lint (PHP).** Precondition: `cli` Up, the composer script `phpcs` exists, and its ruleset sets
   no `cache` argument (a cache file would be written).
   ```
   probe phpcs -- fin composer phpcs
   ```
   Proven when phpcs runs and reports. Write the outcome in Notes: `exit 0, no violations` or
   `exit 1, N errors in M files`. A crash or a missing ruleset is failing.
7. **Remote site reachable**, at most 12 requests per run: dev and stage of in-scope sites first,
   then prod.
   ```
   probe remote-<host> -- curl -s -o /dev/null -w '%{http_code}' --max-time 15 https://<remote host>/
   ```
   Any HTTP status proves reachability: write it in Notes. `401` means basic auth: add an Access row.
   `000` is failing (no answer).

Run one site for the drush rows (the in-scope site of the current branch, else `default`, else the
first in scope) and write the command with `<site>`/`<group>` placeholders; say in Notes which site
proved it.

### Test commands that may run

Run only under the driver's pass 2 conditions (environment up, every written path ignored by
git, checked with `git check-ignore -q <path>`); otherwise record `not-run` with the reason.

| Purpose | Command | Precondition | Writes |
|---|---|---|---|
| Unit tests (unit suite only) | `probe unit -- fin exec vendor/bin/phpunit -c <phpunit config> --testsuite unit --do-not-cache-result` (record the command without `probe unit --`) | `cli` Up; the config (e.g. `project/tests/phpunit.xml`) defines a `unit` testsuite; `vendor/bin/phpunit` exists | nothing with `--do-not-cache-result`; without it the result cache (`.phpunit.result.cache`, or the config's `cacheDirectory` / `cacheResultFile`), which must be ignored |

The documented command (`fin composer test:unit` and similar) usually runs the kernel suite as
well, which writes to the database: record it `not-run` with that reason, and name the unit-only
row above as the proven way to run the unit suite.

Record these rows without running them (Status `not-run`):

| Purpose | Usual command | Notes to write |
|---|---|---|
| Start environment | `fin start` (or the project's rebuild command, such as `fin rebuild`, after pulling) | onboarding never starts containers |
| Clear cache | `fin drush @<group>.local cr` | changes site state; run only inside a ticket |
| Import configuration | `fin drush @<group>.local cim -y` or `fin import` | changes the database |
| Export configuration | `fin drush @<group>.local cex -y` or `fin export` | writes config files in the project |
| Unit and kernel tests | the documented one: `fin composer test:unit`, `fin test/phpunit unit,kernel` | the kernel suite writes to the database; runner and config present on disk (name them) |
| Lint (all) | `fin validate` | the reason found in its script (e.g. `xdebug off`) |
| Theme build | `fin make/theme`, or the theme's `npm run build` | writes build output |
| Visual diff / e2e | what exists: `project/tests/vrt`, `project/tests/playwright`, `fin test/cypress` | writes screenshots and reports; name the base URL it needs |
| Database import | `fin db/import <file> [site]` | replaces a database |

A documented command whose target is missing is not a row with a guess: it is a Known gap
(section 6). If it is the only documented way to do a purpose, also add the row, Status `not-run`,
Notes `cannot run: <what is missing>`.

## 5. Access

| What | How to get in | Source |
|---|---|---|
| Local admin | `fin drush @<group>.local uli --no-browser`, open the printed link | proven when the uli row is proven |
| Remote basic auth (401) | the Shield config file path that command C found and the module's key names (`credentials.shield.user`, `credentials.shield.pass` in `project/config/envs/dev/shield.settings.yml`), read at run time by whoever needs them, never during onboarding; when command C finds none, `unknown` and a pending question | detected or unknown |
| Remote admin | `drush @<group>.<env> uli` over SSH, or an account from the team; never tried during onboarding | ask |
| Hosting console | Acquia Cloud UI, Pantheon dashboard: name it, never a login | detected |

## 6. Documented but broken: checks

For every command in CLAUDE.md, AGENTS.md, README.md, `docs/*.md`, composer scripts and
`.docksal/commands` headers, check what it needs and record a Known gap when it is missing:

- `fin <name>`: `.docksal/commands/<name>` (or `.bin/<name>`) exists, or `<name>` is a fin built-in.
  Read the script for the files it checks (`fin test/behat` needs `project/tests/behat.yml`;
  `fin test/cypress` runs from `project/tests/cypress`).
- `composer <script>` / `fin composer <script>`: the script exists in `composer.json`, and the
  config file it names exists (`behat -c project/tests/behat.yml`, `phpunit -c project/tests/phpunit.xml`).
- `npm run <x>` / `yarn <x>`: the script exists in the `package.json` of the directory the docs say.
- A test suite the docs say fails or is broken (e.g. "the functional suite fails at bootstrap") is a
  Known gap with Source detected: quote the file and line.

In starter-kit projects, check `test:behat` and `fin test/cypress` first: a starter may document both while
the project never added `project/tests/behat.yml` or `project/tests/cypress/`.

## 7. Questions that cannot be detected

Ask only those whose answer is not in the repo. Offer the detected value as the first option.

| Question | Default to offer |
|---|---|
| Which sites are in scope for tickets? | all sites found; or the site named in the current branch |
| How do you get past basic auth on dev and stage? | the Shield config path found; else "credentials not in the repo, ask per ticket" |
| May the workflow log in as admin on remote environments, and how? | no |
| Where is the design (Figma file or page per site)? | a Figma link found in the docs; else none |
| Which widths must every visual check measure? | the theme's breakpoints (from `<theme>.breakpoints.yml`), else 375, 768, 1280 |
| Tracker base URL and project keys | the `*.atlassian.net` host and keys found in docs, branches and commits |

The Workflow options questions of the driver follow these.
