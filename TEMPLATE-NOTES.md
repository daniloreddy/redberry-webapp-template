# Redberry Webapp Template

Reusable scaffold, not a product. Starting point for new FastAPI + Jinja2/HTMX
projects.

## Starting a new project from this scaffold

This repo is a [Copier](https://copier.readthedocs.io/) template — it isn't
copied by hand. Copier keeps track (in `.copier-answers.yml`, generated in
the derived project) of which version of the scaffold was used, so a later
fix here can be reapplied to already-created projects (`copier update`),
instead of staying stuck at the initial copy.

1. Install Copier once (a CLI tool, not a project dependency):
   ```bash
   pipx install copier   # or: pip install --user copier
   ```
2. Generate the new project:
   ```bash
   copier copy --trust https://github.com/daniloreddy/redberry-webapp-template.git path/to/new-project
   # or, from a local checkout of the scaffold:
   copier copy --trust C:/redberry/src/redberry-webapp-template path/to/new-project
   ```
   Copier asks for `app_name` (e.g. "Mail Manager"), `app_slug` (default
   auto-derived, used for cookies/Docker) and `github_owner`. The values
   replace every hardcoded reference (`APP_NAME`, `APP_SLUG`, Docker
   service/image name) — no manual renaming needed.
3. `cd path/to/new-project && git init` (the template doesn't include `.git`).
4. Delete `app/libs/example.py` (and its test) and add the project's real
   logic there — pure modules, no framework/FastAPI import, testable without
   `TestClient`.
5. Declare the project's pages: one module per page in `app/pages/`, with a
   `register(ctx)` function (starting point: `app/pages/home.py`). Declare the
   runtime-editable keys in `config()` of `app/main.py` as `ConfigKey` values:
   they appear on the Impostazioni page by themselves, no layout to edit.
6. Replace the example route in `app/api.py` with the real endpoints, kept
   under `ctx.api(...)`, which adds metrics, rate limit and token checks
   (only with `has_api=true`: otherwise the file is absent).
7. Update `requirements.txt` with the project's specific dependencies; add the
   `notify` or `mcp` extra to the webkit pin only when the app declares them.
8. Copy `.env.example` to `.env`, set the password: `scripts/run.sh set-password` (Windows: `scripts\run.bat set-password`).

### Updating a derived project when the scaffold changes

From the derived project's directory (requires a committed
`.copier-answers.yml`, generated automatically at step 2):

```bash
copier update --trust
```

Copier computes the diff between the scaffold version used at creation and
the current one, and reapplies it to the project — like a git merge.
Conflicts on customized files (e.g. `app/main.py` if you added endpoints)
need manual resolution, marked with `.rej`/conflict markers in the file,
same flow as a merge.

## Copier template — this repo isn't directly runnable

Since it was converted into a [Copier](https://copier.readthedocs.io/)
template, files that contain placeholders (`app/main.py.jinja`,
`tests/test_main.py.jinja`, `Dockerfile.jinja`, `docker-compose*.yml.jinja`) exist only with a `.jinja` suffix in the source
— Copier strips it at generation time. This means **`python -m app`,
`pytest`, `mypy app` do NOT work when run directly in this repo** (the real
`.py` files don't exist until you generate an instance).

**To modify/validate the scaffold**: generate a test instance with Copier
and work/test there, then port the verified changes back into the source
`.jinja` files:

```bash
copier copy --trust . /tmp/skeleton-smoke-test --data app_name="Smoke Test" --defaults
cd /tmp/skeleton-smoke-test && scripts/checks.bat   # or checks.sh
```

**Warning — uncommitted changes**: `copier copy --trust .` with a git repo as the
source path generates from the last commit (`HEAD`), **not** from the
working tree — uncommitted changes to `.jinja` files don't show up in the
generated instance, with no warning. To validate uncommitted changes, first
copy the tracked files into a temp directory with no `.git`, and point
Copier there:

```bash
mkdir -p /tmp/webapp-template-src && cp -r --parents $(git ls-files) /tmp/webapp-template-src
# then overwrite the uncommitted .jinja changes, e.g.:
cp app/main.py.jinja /tmp/webapp-template-src/app/main.py.jinja
copier copy --trust /tmp/webapp-template-src /tmp/skeleton-smoke-test --data app_name="Smoke Test" --defaults
```

`.github/workflows/docker-publish.yml.jinja` is wrapped whole in
`{% raw %}...{% endraw %}` (it uses `${{ }}` for GitHub Actions expressions,
which collides with Jinja's default syntax — this is why the rendering
mechanism is opt-in per-file via the `.jinja` suffix, not global). The
`.jinja` suffix also keeps GitHub from running the workflow on the template
repo itself (no root `Dockerfile` there, the build would fail); generated
projects get a plain `docker-publish.yml`.

## Shared dependencies

The app framework (`WebkitApp`, `AppInfo`, `ConfigKey`, `build`, `run`, the
`ui` components, `ui_violations` for the tests), the login, the config page,
the metrics, the rate limits, the logs and the timezone all live in
[`redberry-webkit`](https://github.com/daniloreddy/redberry-webkit), a
shared pip package. The app imports only `redberry_webkit.framework`; the
internals (`bootstrap`, `web`, `create_app`, `AppSpec`) are not for apps on the
framework and are refused at startup. Pin in `requirements.txt`:
`redberry-webkit[app] @ git+https://github.com/daniloreddy/redberry-webkit.git@vX.Y.Z`.
`app/main.py` declares the app, `_examples/basic` in redberry-webkit is the reference.

Bugfix/feature in the package → new semver tag in the `redberry-webkit`
repo → manual pin bump here.

**The pin is on a Git tag (`@vX.Y.Z`), not a SHA — an accepted risk, not an
oversight.** A tag is mutable: anyone with push access to `redberry-webkit`
can make it point elsewhere without this pin changing. With `redberry-webkit`
public and under the sole owner's control, the only scenario where this
matters is a compromised GitHub account — at that point the problem is
already bigger than the pin. Switching to a commit SHA would eliminate the
risk but make every manual bump less readable (a SHA doesn't communicate the
version) for a marginal gain in this single-owner context — decided
2026-09-21, not to be revisited without an actual change in the threat model
(e.g. shared push access with third parties).

Before reimplementing one of these modules from scratch, check whether
`redberry-webkit` already covers it.

`AuthManager.verify_password()` (redberry-webkit ≥v0.2.0, scrypt N=131072)
is synchronous and costs ~150-250ms/~128MB per call — in
`redberry_webkit/bootstrap.py` it is always invoked via
`asyncio.to_thread(...)`, never inline in the async `/auth/login` handler
(would block the event loop). The call is also wrapped in
`_login_semaphore` (`LOGIN_MAX_CONCURRENT = 4`) +
`asyncio.wait_for(..., timeout=LOGIN_VERIFY_TIMEOUT_S)` → 503 on timeout:
without the cap, a burst of unauthenticated requests to `/auth/login` could
push N × ~128MB of RAM in parallel (no slowapi rate limit on this route, by
design — see `is_global_limited()`/SEC-02 above). The login flow is webkit's:
the project does not customize it.

## What goes in redberry-webkit vs what stays here

- **redberry-webkit**: identical regardless of the project — auth, config,
  metrics, credential redaction, tz, body limit, origin check, the page chrome
  (topbar, nav, login, Config page, `app.css` tokens) and the component
  catalogue (`ui`, `redberry_webkit/COMPONENTS.md`).
- **This scaffold**: the app declaration — `app/main.py` (`App(WebkitApp)`),
  pages in `app/pages/`, the API in `app/api.py` (if `has_api`), Docker,
  scripts. Every derived project customizes it. Pages are built only from `ui`
  components and `static/app.css` holds only `--*` variables: the header, the
  footer and the colours are not redefined per project.

## Extending the app (`app/main.py`)

Config keys are declared in `config()` with `ConfigKey` (`text`, `number`,
`bool`, `textarea`, `select`, `secret`); the framework keys (`LOG_LEVEL`,
`UI_RATE_LIMIT`, `METRICS_RETENTION_DAYS`, `API_TOKENS`, `RATE_LIMIT`, `MCP_*`,
`NOTIFY_*`) and the boot keys (`HOST`, `PORT`, `DEV`, `TZ`, `DATA_DIR`, ...) are
reserved: declaring one is refused at startup. Notifications (`notifications()`,
`notify` extra) and MCP (`mcp()`, `mcp` extra) are opt-in and not declared by
the template: AGENTS.md says how to add them.

## Execution constraints

- **`workers=1` mandatory**: `ConfigManager`, `AuthManager` (in-process
  rate-limit dict), `MetricsStore`/SQLite are unshared state across
  workers.
- **`HOST` defaults to `127.0.0.1`**: don't expose beyond localhost without
  having evaluated `API_TOKENS`/rate limiting for the real project's API
  endpoints.

## Tests

`tests/test_main.py` covers only what this project wires: every declared page
passes the framework's page check (`ui_violations`), `/ui/` without login
redirects to `/login`, the notice appears after a save, the live fragment
answers and needs login, and (with `has_api`) the API answers 503 without
tokens, 401 without the header, 200 with the token, and is rate limited. It
uses `running.asgi`, `running.session_cookie()` and `running.page_hrefs()`, and
keeps data in `tmp_path`. The generic behaviour (login, gate, config, rate
limit, bearer tokens, chrome) is tested in redberry-webkit
(`tests/test_example_app.py`). `tests/test_libs_example.py` is a placeholder to
replace along with `app/libs/example.py`.

## Scaffold maintenance tools (not for derived projects)

Two scripts live only in this template repo, never copied into a derived
project (`align_to_template.py` is in `EXCLUDE_DIRS`/its own logic, not a
Copier-"owned" file):

- **`tools/check_drift.py`** — `copier update` only reports the drift of
  the pinned commit in `.copier-answers.yml`; it doesn't verify that files
  meant to stay "copied verbatim" (`app/__main__.py`, the one entry in its
  `_VERBATIM_PATHS`, and in general anything documented as a reference
  implementation in web-py.md/uvicorn.md) are still identical to the template's current render. A
  derived scaffold can rewrite one of these files by hand and `copier
  update` will happily 3-way-merge around the change without ever flagging
  the divergence. The script re-renders the template with each sibling
  project's `.copier-answers.yml` (under the same `projects_root`, default
  the template's parent directory) and diffs byte for byte. Usage:
  `python tools/check_drift.py [projects_root] [path...]`.
- **`scripts/align_to_template.py`** — generates a fresh skeleton from
  Copier and recursively compares every file against an existing target
  project, producing a 5-section report (owned files that diverge, to review
  line by line and never replace wholesale; common non-owned files with
  expected divergence; files only in the project; files only in the skeleton;
  identical-file count). The skeleton is rendered with all the answers in the
  project's `.copier-answers.yml` (`has_api`, `default_port`, ...). Usage:
  `venv/Scripts/python.exe scripts/align_to_template.py <project-path>
  [--report out.md]` (`--app-name` only for a project without
  `.copier-answers.yml`).

The Claude Code skill that drives an alignment (`align-to-template`) is versioned
in this repo at `.claude/skills/align-to-template/SKILL.md` (excluded from the
render by `_exclude`), so it can't get lost; read it before every alignment.

## Releases — tag every change

Copier resolves `copier copy` / `copier update` to the **latest git tag**, not `HEAD`. After every pushed change to
the scaffold, create and push a new `vX.Y.Z` tag (minor bump for structure changes), otherwise new projects are
silently generated from the old tag. Check with `git tag --sort=-v:refname | head -3`.

**Enforced by the pre-push hook** (`tools/check_template.py`, full mode): if any file that reaches generated
projects (everything not matched by `_exclude` in `copier.yml`, plus `copier.yml` itself) changed since the latest
`vX.Y.Z` tag and `HEAD` is not tagged, the push is refused with the exact command to run
(`git tag vX.Y.Z+1 && git push origin main vX.Y.Z+1`). Changes to excluded files only (`tools/`, `.claude/`,
`TEMPLATE-NOTES.md`, ...) push without a tag. Hooks are not versioned: `venv/Scripts/python.exe tools/install_hooks.py` after a clone or a venv
rebuild (installs `tools/requirements.txt`, i.e. copier, into the venv and writes hooks that call the venv's python).
