# Stack pack: _generic

The interview for a stack no pack describes. It always applies when no other pack matches. With it
the agent builds the adapter by itself from what the repository says and does, and asks only for
what the repository cannot tell. Write `stack: generic` in the front matter, and name the stack you
found (for example "Astro static site, npm, deployed to S3") in the Local environment row.

Read this pack after the driver (`skills/onboard/SKILL.md`). The driver's safety rules always apply.

## 1. Where the facts are, strongest evidence first

1. **CI configuration**: `.github/workflows/*.yml`, `.gitlab-ci.yml`, `bitbucket-pipelines.yml`,
   `.circleci/config.yml`, `Jenkinsfile`, `azure-pipelines.yml`. A `run:` step that CI executes on
   every push is the best evidence that a command works, and it shows the setup it needs (runtime
   version, services, environment variable names). Deploy jobs show the hosting and the branches
   that deploy where.
2. **Package manifests and task runners**: `package.json` `scripts` (lockfile names the tool:
   `package-lock.json` npm, `yarn.lock` yarn, `pnpm-lock.yaml` pnpm, `bun.lockb`/`bun.lock` bun),
   `composer.json` `scripts`, `pyproject.toml` (`[project.scripts]`, `[tool.poetry.scripts]`,
   `[tool.pytest.ini_options]`, `[tool.hatch.envs.*.scripts]`), `tox.ini`, `noxfile.py`, `Makefile`,
   `justfile`, `Taskfile.yml`, `Rakefile`, `Cargo.toml`, `go.mod`, `deno.json` tasks,
   `build.gradle`, `pom.xml`, `mix.exs`. Read the body of each script, not only its name.
3. **Docs**: CLAUDE.md, AGENTS.md, GEMINI.md, README*, CONTRIBUTING*, `docs/*.md`. Use code blocks
   and headings such as "Development", "Testing", "Deploy". Docs are the weakest evidence: they go
   stale. A documented command that the manifests or CI do not back is checked under section 4.
4. **Local environment**: `docker-compose.yml`/`compose.yaml` (services, published ports),
   `.devcontainer/`, `.ddev/config.yaml` (`name` gives `https://<name>.ddev.site`), `.lando.yml`
   (`name` gives `https://<name>.lndo.site`), `.docksal/` (the `io.docksal.virtual-host` label of
   its containers in `docker ps -a`; `docksal.env` is never opened),
   `Procfile`, `.tool-versions`, `.nvmrc`, `.node-version`, `.python-version`.
5. **Framework config**: the dev server port and base URL. Defaults when nothing overrides them:
   Vite 5173, Astro 4321, Nuxt 3000, Next.js 3000, Remix 3000, SvelteKit 5173, Angular 4200,
   Gatsby 8000, Eleventy 8080, Hugo 1313, Jekyll 4000, Django 8000, Flask 5000, Rails 3000,
   Laravel `artisan serve` 8000, Phoenix 4000. Check the config file (`vite.config.*`,
   `astro.config.*` `server.port` and `site`, `nuxt.config.*` `devServer`, `next.config.*`) and the
   script flags (`--port`).
6. **Hosting and deploy**: `vercel.json`, `netlify.toml`, `fly.toml`, `render.yaml`, `app.yaml`,
   `firebase.json`, `wrangler.toml`, `serverless.yml`, `Dockerfile`, `Procfile`, deploy scripts
   (`*deploy*.sh`, `aws s3 sync`, `rsync`, `scp`), deploy workflows. The production URL often sits in
   framework config (`site:` in `astro.config.*`), `package.json` `homepage`, `CNAME`, the README, or
   the deploy job's environment `url`.
7. **Environment variable names**: `.env.example`, `.env.sample`, `.env.dist` (these are templates:
   Read them). Never open `.env`, `.env.local`, `*.env` or any `.env.*` that is not a template
   (the driver's "Secrets" rule): names that only they hold stay `unknown`.

## 2. Build the "Run and verify" table

One row per purpose. For each purpose, pick the candidate with the strongest evidence of section 1
(CI step, then a manifest script the docs mention, then a manifest script, then docs only) and say
in Notes where it came from (`ci: .github/workflows/test.yml step "Unit"`, `package.json script`,
`README.md:42`). Put the runner-up in Notes when it differs.

Purposes to look for: install dependencies, start the app (dev server), build, unit tests,
integration or e2e tests, visual or parity tests, lint, type check, format check, open a page in a
browser, log in (when the app has accounts), seed or reset data, deploy. A purpose the project does
not have gets no row; a purpose it has but you could not find a command for gets `unknown` as the
Command, Status `not-run`, Source `unknown`, Notes `not found in manifests, CI or docs`.

Expected result: what success looks like for that command, from the tool's conventions (exit 0 and
"N passed" for a test runner, "0 problems" for ESLint, "build complete" plus the output directory
for a build, HTTP 200 for a URL).

## 3. What may run during onboarding

Run a command only when you can show it cannot write to the project, start or stop a process that
outlives it, or change anything remote. When unsure, do not run it: record `not-run` and the reason.

Every command below that proves or fails a row runs as `probe <label> -- <command>`, the driver's
probe script (pass 2), one probe per tool call; record the exit status from its `exit:` line.
For example `probe node-version -- node --version` or
`probe home -- curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 15 <url>`.

Run (read-only by construction):

- Versions: `node --version`, `npm --version`, `python3 --version`, `php --version`, `go version`,
  `ruby --version`, `java -version`, or the runtime the project pins, only to confirm the version
  file matches (Notes: `.nvmrc says 20, node is v20.11.1`).
- Containers: `docker ps --format '{{.Names}} {{.Status}}'` with a `--filter` for the project's
  compose project name when there is one.
- A URL that is already served: `curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 15 <url>`.
  For a local URL, only when something already listens: either `docker ps` shows the service Up, or
  `ss -ltn` lists the port. Never start a server to test it. Then run `ss -ltnp 'sport = :<port>'`:
  when the listening process is not the project's dev server (another program, or a container of
  another compose project), the answer proves nothing about this project. Record the row `failing`
  with what listens in Notes.
- Remote environments: the same `curl` against the dev, stage and prod base URLs found, at most
  12 requests per run.

Do not run, and record `not-run` with this reason:

- install (`npm install`, `npm ci`, `pip install`, `composer install`, `bundle install`): writes
  dependencies and may rewrite the lockfile.
- dev servers, watchers, `docker compose up`, `make up`: start processes.
- builds and generators (`build`, `generate`, `export`, `compile`, `prepare`): write output.
- tests, except those of "Test commands that may run" below: runners write caches, reports,
  screenshots or snapshots (`test-results/`, `coverage/`, `__snapshots__`), and e2e suites often
  build or start the app first. Check that the runner and its config exist and say so in Notes.
- formatters and fixers (`prettier --write`, `eslint --fix`, `black`, `rubocop -a`, `phpcbf`).
- linters and type checkers whose script body has a fix, cache, write or output flag, or that
  generate files first (`astro check` and `nuxt typecheck` regenerate type files; `tsc` without
  `--noEmit`, or with `incremental`/`composite`, writes build info). A linter whose script body is a
  single plain read-only invocation (`eslint .`, `tsc --noEmit` without incremental, `ruff check .`,
  `phpcs` without a cache) may run; write in Notes why it is read-only.
- anything that deploys, syncs, seeds, migrates, publishes or deletes (`aws`, `gsutil`, `rsync`,
  `scp`, `vercel`, `netlify deploy`, `firebase deploy`, `seed`, `migrate`, `db:*`, `--delete`).
  These are the most dangerous rows: record them so the workflow never runs them by mistake, with
  Notes such as `deploys to s3://<bucket> with --delete; never run from the workflow`.
- `make <target>` and `make -n <target>`: `make -n` still runs lines that call `$(MAKE)` or start
  with `+`. Read the Makefile instead.

### Test commands that may run

A unit test command runs once, through `probe`, under the driver's pass 2 conditions: the project's own
configuration names the runner (a manifest script, `[tool.pytest.ini_options]`, a config file,
a CI step; a runner that is merely installed does not count), the suite needs no service that
is down and starts no server, and every path it writes is ignored by git (`git check-ignore -q
<path>` for each). Otherwise `not-run` with the reason. Paths each runner writes by default:

| Runner | Command form | Writes |
|---|---|---|
| Python unittest | the documented command, e.g. `python3 -m unittest` | `__pycache__/` next to the imported modules |
| pytest | the documented command, e.g. `python3 -m pytest -q` | `.pytest_cache/`, `__pycache__/` |
| Jest | the `test` script when its body is a plain `jest` call (no `--coverage`, no `-u`) | its cache under the system temp dir, nothing in the project |
| Vitest | the `test` script when it is `vitest run` (not watch mode, no `--coverage`) | `node_modules/.vite/` or `node_modules/.vitest/` |
| PHPUnit | `vendor/bin/phpunit --do-not-cache-result` with the project's config | nothing (without the flag, `.phpunit.result.cache` or the config's cache dir) |
| Go | `go test ./...` | the Go build cache outside the project |

A suite that needs a database, a browser or a running app (integration, e2e, visual) is
`not-run` with that reason.

## 4. Documented but broken: checks

For each command in the docs, check what it needs and add a Known gap when something is missing:

- `npm run <x>`, `yarn <x>`, `pnpm <x>`: the script exists in the `package.json` of the directory
  the docs say. `npx <tool>`: the tool is a dependency (else it downloads at run time; record that).
- `make <target>`, `just <recipe>`, `task <name>`: the target exists.
- A config file the command names (`-c`, `--config`) exists.
- A path the docs say tests live in exists and is not empty.
- A CI step that the docs contradict (another command, another runtime version): record both and
  trust CI.

## 5. URLs

Fill Sites and URLs with one site (the repository) unless the repository serves several (a monorepo
with several apps, several domains in the deploy config): then one site per app.

- local: the dev server URL from section 1.5, or the container URL from section 1.4. Source
  `detected`; `proven` only when the curl of section 3 answered.
- dev, stage, prod: from deploy config, CI environments, framework `site`, README. Mark each
  `detected` unless the curl answered.

## 6. Questions to ask

Ask only what sections 1 to 5 could not answer. Offer the detected value as the first option.

| Question | Default to offer |
|---|---|
| How do you start the app locally, and which URL does it serve? | the dev script and its port |
| Which command proves a change works? | the CI test step, else the test script |
| Which commands must the workflow never run? | the deploy, sync and seed scripts found |
| Where are dev, stage and prod, and do they need credentials? | the URLs found; "no credentials" |
| Does the app have accounts the workflow must log in with, and where do credentials live? | no accounts |
| Where is the design? | a Figma link from the docs, else none |
| Which widths must every visual check measure? | breakpoints in the CSS config (Tailwind `screens`, SCSS variables), else 375, 768, 1280 |
| Tracker base URL and project keys | keys found in branches, commits and the plans dir |

The Workflow options questions of the driver follow these.
