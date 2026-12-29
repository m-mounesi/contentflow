# ContentFlow

Django publishing application with Django Templates, Tailwind CSS, and PostgreSQL.

## Install and run locally

Use a compatible Python interpreter and an activated virtual environment:

```bash
python -m pip install -r requirements/local.txt
python -m pip check
python manage.py runserver
```

Configure private environment values before starting. `.env.example` documents the
available variables; the real repository-root `.env` is ignored by Git. Never
commit secrets. These instructions do not create or migrate a database.

`manage.py`, WSGI, and ASGI default to `config.settings.local`. Local defaults to
`DEBUG=True`; an existing process or `.env` DEBUG value overrides that default.
Only case-insensitive `true`, `1`, and `yes` are true. Whitespace is not stripped;
empty or other values are false. Local does not enable Production's HTTPS settings,
even when Local DEBUG is false. Django's development media routes exist only when
DEBUG is true.

## Production selection is mandatory

**All runtime entry points default to Local unless the process explicitly selects
Production. Installing Production dependencies does not select Production settings.**

In the Production environment:

```bash
python -m pip install -r requirements/production.txt
python -m pip check
export DJANGO_SETTINGS_MODULE=config.settings.production
python manage.py check
python manage.py check --deploy
```

Set that variable in the environment of every server and management process.
WSGI and ASGI application paths remain `config.wsgi.application` and
`config.asgi.application`. Choose and configure the server separately; this
refactor adds no hosting integration or server dependency.

**Do not use `.env` to select the settings module.** Django chooses the module
before shared settings load `.env`. Existing process variables take precedence
over `.env` values. Explicit management-command `--settings` arguments also remain
available, but deployments should configure the process environment consistently.

Production always uses `DEBUG=False`, regardless of the DEBUG environment value,
and enables:

```python
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
```

## Configuration contract

- `SECRET_KEY`: required and nonempty. Missing or empty values raise the existing
  startup error. Use a private, strong value, especially in Production.
- `ALLOWED_HOSTS`: comma-separated hosts, with surrounding whitespace and empty
  entries removed. Configure appropriate hosts for the running environment.
- `DATABASE_URL`: when nonempty, overrides all `DB_*` values and is parsed by
  `dj-database-url`. PostgreSQL URLs always get `sslmode=require`, overriding any
  mode supplied in the URL.
- Otherwise, PostgreSQL uses `DB_NAME`, `DB_USER`, and `DB_PASSWORD`, with absent
  `DB_HOST` and `DB_PORT` defaulting to `127.0.0.1` and `5432`. Empty values retain
  their existing behavior. This branch adds no SSL option.
- `MEDIA_ROOT`: optional path override; an absent or empty value uses `<repo>/media`.
  Relative overrides remain relative. `MEDIA_URL` remains `/media/`.
- `STATIC_URL` remains `static/`. Shared application, middleware, template,
  password validation, language (`en-us`), and timezone (`UTC`) settings are unchanged.

Requirements are split into shared `base.txt`, Local tooling in `local.txt`, and
Production's shared include in `production.txt`. Old requirements paths and the
old `config.settings` selection must be updated in external scripts; there is no
compatibility shim.

## Verification without database changes

Use disposable environments and fixtures outside the repository. Do not copy real
credentials into fixtures or print the real `.env`. Disable bytecode generation
and keep package caches outside the repository:

```bash
VERIFY_ROOT="$(mktemp -d /tmp/contentflow-config-check.XXXXXX)"
python3 -m venv "$VERIFY_ROOT/local"
python3 -m venv "$VERIFY_ROOT/production"
LOCAL_PY="$VERIFY_ROOT/local/bin/python"
PROD_PY="$VERIFY_ROOT/production/bin/python"
export PYTHONDONTWRITEBYTECODE=1
"$LOCAL_PY" -m pip install --cache-dir "$VERIFY_ROOT/pip-cache" -r requirements/local.txt
"$PROD_PY" -m pip install --cache-dir "$VERIFY_ROOT/pip-cache" -r requirements/production.txt
"$LOCAL_PY" -m pip check
"$PROD_PY" -m pip check
"$LOCAL_PY" -m pip list --format=freeze
"$PROD_PY" -m pip list --format=freeze
"$LOCAL_PY" -m unittest config.test_settings
"$PROD_PY" -m unittest config.test_settings
```

Installation writes only to the disposable environments and cache. No database
is needed. Compare installed direct requirements with the exact pins; report
installation problems without changing versions. Regression tests use synthetic
settings, block database connections, and keep dotenv fixtures outside the repo.

For checks using actual environment configuration, run the following separately
with each pair:

```bash
SETTINGS_MODULE=config.settings.local
VERIFY_PY="$LOCAL_PY"
# Repeat with:
# SETTINGS_MODULE=config.settings.production
# VERIFY_PY="$PROD_PY"

DJANGO_SETTINGS_MODULE="$SETTINGS_MODULE" "$VERIFY_PY" manage.py check
DJANGO_SETTINGS_MODULE="$SETTINGS_MODULE" "$VERIFY_PY" -c \
  'from config.wsgi import application; assert callable(application)'
DJANGO_SETTINGS_MODULE="$SETTINGS_MODULE" "$VERIFY_PY" -c \
  'from config.asgi import application; assert callable(application)'
DJANGO_SETTINGS_MODULE="$SETTINGS_MODULE" "$VERIFY_PY" manage.py \
  findstatic content/css/tailwind.css --verbosity 2
DJANGO_SETTINGS_MODULE="$SETTINGS_MODULE" "$VERIFY_PY" manage.py test \
  content.tests.FeaturedImageModelTests \
  content.tests.FeaturedImageAdminTests \
  content.tests.FeaturedImageTemplateTests \
  content.tests.ArticleDirectionTests
```

Also verify the management default and Production diagnostics:

```bash
env -u DJANGO_SETTINGS_MODULE "$LOCAL_PY" manage.py check
DJANGO_SETTINGS_MODULE=config.settings.production "$PROD_PY" manage.py check --deploy
```

These checks and the selected `SimpleTestCase` classes require no database under
the current application hooks and should make no project or database writes.
Re-review hooks and tests if they change; stop if database setup or uncertain side
effects appear. Do not run the full database-backed suite without separate approval.

Successful checks establish configuration consistency, initialization, asset
discovery, and selected application behavior. They do not prove database
connectivity, correct external deployment selection, HTTPS proxy handling, or
production static/media delivery. Record deployment warnings individually.

### Migration-history inspection is separately gated

Do not create or apply migrations as part of this refactor. Before any migration
verification, review the installed command implementation and project hooks for
side effects and explicitly supply database credentials verified to have no write
or schema privileges. Never silently fall back to credentials from `.env`.

Only after that review, candidate commands under each explicit settings module are:

- `makemigrations --check --dry-run`: creates no files, but may connect to the
  database to check migration history; it is not database-independent.
- `showmigrations --plan`: reads migration history and applied state.
- `migrate --plan`: inspects pending operations without applying them.

All use the selected module via `DJANGO_SETTINGS_MODULE`. The latter two require
database connectivity; the first may attempt it. If side effects or permissions
are uncertain, defer the command for review. Report connectivity failures, pending
migrations, or incomplete history checks without attempting repairs or applying
anything. An offline model/migration comparison cannot establish applied history.

Review `git status --short --untracked-files=all` after each implementation and
verification stage. Leave no generated files or temporary artifacts in the repo;
never automatically delete unexpected files that could belong to another person.

## Deployment limitations outside this refactor

`STATIC_ROOT` is currently unset. Configuring a collection destination and serving
static/media files remains separate work. Production does not serve uploaded media
through the development URL patterns. Server selection, proxy HTTPS detection,
trusted origins, hosting, and infrastructure remain deployment decisions. No proxy
trust assumptions or storage backends have been added.
