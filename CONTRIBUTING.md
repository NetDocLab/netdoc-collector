# Contributing to netdoc-collector

Thank you for your interest in contributing. This document covers the development workflow, tooling
and conventions used in this project.

## Requirements

- Python `>=3.12, <3.14`
- [Poetry](https://python-poetry.org/)
- Go, used by pre-commit to build `yamlfmt`
- Access to the `NetDocLab/netdoc` backend repository
- For integration tests: PostgreSQL

## Local setup

The development dependencies include the backend and the SDK from sibling directories, as in CI, so
all three repositories are needed. The backend is private: without access to it `poetry install`
fails.

```bash
git clone https://github.com/NetDocLab/netdoc.git
git clone https://github.com/NetDocLab/netdoc-sdk.git
git clone https://github.com/NetDocLab/netdoc-collector.git
cd netdoc-collector

make install

poetry run pre-commit install
poetry run pre-commit install --hook-type commit-msg
```

## Project structure

```text
├── src/netdoc_collector/
│   ├── main.py            # Command line and run orchestration
│   ├── core/              # Inventory, scanner, tasks, utilities
│   ├── plugins/           # One module per platform, plus base and dispatcher
│   └── ntc_templates/     # Vendored from networktocode/ntc-templates (make update)
├── tests/
│   ├── conftest.py        # Fixtures shared by all tests
│   ├── unit/              # Startup, arguments, configuration, plugin loading
│   └── integration/       # The whole chain, with simulated devices
├── docs/                  # MkDocs pages
├── .github/workflows/
│   ├── ci.yml             # Runs on every pull request
│   └── cd.yml             # Runs on merge to main
├── Makefile
└── pyproject.toml
```

## Development workflow

1. Create a branch named after the change, for example `fix/scanner-timeout`.
2. Keep the change small and focused, with one logical change per commit.
3. Add or update tests. Tests never connect to real devices (see [Running tests](#running-tests)).
4. Run `make lint`, `make unit-test` and `make doc`.
5. Open a pull request against `main`. CI needs repository secrets, so it cannot pass on pull
   requests from forks.

## Commit convention

This project follows [Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>[optional scope]: <short description>
```

Allowed types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `ci`, `build`, `perf`. The scope
is usually the module name, for example `fix(scanner): ...`.

## Running tests

```bash
make unit-test
make integration-test
make test              # lint, unit and integration tests
poetry run pytest tests/integration/test_scanner.py -v
```

Unit tests (`tests/unit`) cover only the skeleton: startup, arguments, configuration and plugin
loading. They need no backend, database, network or device, and `make unit-test` fails below 40%
coverage.

Integration tests (`tests/integration`) run the command line from its input (inventory, networks or
backend job) to its result (files, or the backend database). Only the device is simulated: the port
check, Netmiko's autodetection and the connection (`tests/integration/conftest.py`). Nornir, the
plugins and the parsers are the real ones. Sample outputs are in
`tests/integration/device_outputs.py` and must be anonymous: use documentation addresses
(`192.0.2.0/24`) and invented serial numbers.

Integration tests start the backend inside pytest, so they need its settings (the unit tests
need none). Create a `.env` file in the repository root, next to `pyproject.toml`. It is ignored by
git: never commit it.

```bash
# For local scripting (not needed by the tests)
DJANGO_DEFAULT_ADDR=0.0.0.0
DJANGO_DEFAULT_PORT=8000
DJANGO_USERNAME=superuser
DJANGO_PASSWORD=change-me

# Database configuration: a PostgreSQL user that can create databases
DB_NAME=netdoc
DB_USERNAME=netdoc
DB_PASSWORD=change-me
# Use host.docker.internal from a container, when PostgreSQL runs on the host
DB_HOST=localhost

# Django configuration for testing
DJANGO_ALLOWED_HOSTS='*'
DJANGO_SECRET_KEY='django-insecure-CHANGE-ME-IN-PRODUCTION'
DJANGO_ENCRYPTION_KEY='django-insecure-CHANGE-ME-IN-PRODUCTION-ERR='
CELERY_BROKER_URL='not-used-in-tests'
SECURE_SSL_REDIRECT='false'
SDK_STRICT='false'
```

Values in `.env` take precedence over variables already exported in the shell. The CI has no `.env`
file and takes the same settings from `ci.yml`.

The pipeline runs the integration tests in parallel. The database is built by the migrations, as
some database objects exist only there. To do the same locally:

```bash
PYTEST_ADDOPTS="-n auto" make integration-test
```

Without `-n`, add `--reuse-db` to skip the database creation on the next run.

## Code quality

`make lint` runs Ruff, pre-commit and mypy. Locally it fixes what it can and still fails if something
changed; in CI it only checks. Ruff and mypy are configured in `pyproject.toml`, the other hooks in
`.pre-commit-config.yaml`.

| Tool | Purpose |
|---|---|
| `ruff` | Linting and formatting |
| `mypy` | Static type checking |
| `bandit` | Security analysis |
| `markdownlint` | Markdown linting |
| `yamlfmt` | YAML formatting |

On pull requests, CI runs `make lint` and `make doc`, then the unit tests, the integration tests and
Snyk on the dependencies. It checks out the `main` branch of netdoc-sdk, which may be newer than the
release allowed by `pyproject.toml`.

## Comments

Every file, class, method and function, tests included, is briefly commented in English.

- Use docstrings in Python, and an initial comment in other files where the format allows it.
- One line saying what it is for is usually enough. Explain why only when it is not obvious, and do
  not repeat the code.
- Vendored and generated files are not edited by hand.

## Documentation

```bash
make doc                    # mkdocs build --strict
poetry run mkdocs serve
```

Update `docs/usage.md` when an option, a file format or an exit code changes.

## Updating the SDK

The "Update SDK" workflow (Actions tab, "Run workflow") runs `make update` and lint on `main`, then opens a
pull request. The title is `feat: update SDK`, a minor release, when the code or `pyproject.toml`
changed, and `chore: update dependencies` otherwise. Change it to `feat!` for a breaking change.

The tests run in the pipeline of that pull request. GitHub starts it only after a user with write
access approves the workflow run from the pull request page. Do not merge before it passes.

## Releasing

Releases are automated, so do not edit version numbers or `CHANGELOG.md`.

1. Every merge to `main` runs `release-please`, which opens or updates a release pull request with the
   new version and changelog. The version follows the commits: `fix` is a patch, `feat` a minor,
   `feat!` or a `BREAKING CHANGE` footer a major release.
2. Merging the release pull request creates the tag and the GitHub release, builds the package and
   publishes it to PyPI.
