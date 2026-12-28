# AGENTS.md

Instructions for coding agents working on netdoc-collector, the open source collector which reads
network devices with Nornir and Netmiko and sends the data to NetDoc through netdoc-sdk. Setup,
project structure and `.env` are described in CONTRIBUTING.md: read it first.

## Language

English everywhere: code, comments, documentation, branch names, commits, PRs, reviews.

## Principles

- KISS: short, explicit, readable code. No abstractions, options or dependencies that
  are not needed today.
- The project is still in testing: no code kept only for backward compatibility.
- Every file, class, method and function, tests included, has a brief comment. Say why
  only when it is not obvious.

## Ask before

- Deleting unused code, options or dependencies. List file and line, reason and risk.
  Check dynamic uses first, as plugins are loaded by name.
- Deleting a test that has no equivalent, or lowering the coverage threshold.
- Changing the public interface: command line options, file formats, exit codes, environment
  variables, configuration files and plugin names. Users' inventories and scripts depend on them.
- Changing what the collector exchanges with the backend (inventory variables, discovery modes):
  the backend must change too.

## Rules

- Never connect to real devices, in tests or otherwise.
- Never edit the vendored `ntc_templates/` by hand: `make update` replaces it.
- Devices are only read: plugins run no command which changes their configuration.
- Access the backend only through netdoc-sdk: a missing method belongs in the SDK.
- Do not edit `CHANGELOG.md` or version numbers (release-please manages them).
- Update dependencies only for security reasons.
- `.gitignore` is shared by all NetDoc components: keep entries unused here.
- Keep `[tool.poetry] name` in `pyproject.toml`: the dev SBOM needs it.
- Keep Django out of `tests/unit` and `tests/conftest.py`: unit tests must run without backend,
  settings, database, network or device.
- Never publish private backend details in this repository.
- Test data is anonymous: documentation addresses and invented serial numbers.

## Tests

- `tests/unit`: the skeleton only (startup, arguments, configuration, plugin loading). Minimal
  and fast.
- `tests/integration`: the whole chain, from the input (inventory, networks or backend job) to the
  files or the backend database. Only the device is simulated.
- Tests run in parallel in CI: they must not depend on each other or share files.

## Before opening a PR

Run `make lint`, `make unit-test`, `make integration-test` and `make doc`. Do not
weaken or skip tests to make them pass. Say what you could not run.

## Code review

Follow this section when asked for a code review.

Before starting, read:

- NetDocLab/netdoc (private backend): `openapi.yaml`, the inventory it builds and the data it
  accepts
- NetDocLab/netdoc-sdk: the methods, models and exceptions the collector uses
- NetDocLab/netdoc-cli: the `import` command, which reads the collector output
- `Makefile` and `.github/workflows`: how tests run

If you cannot access one of these repositories, stop and say so.

Review the whole repository on `main` and open a pull request with the fixes.

### What to check

1. Security: device and API credentials in output files, logs and exceptions; TLS and SSH
   settings; input from devices and inventories; secrets in the repository and CI; vulnerable
   dependencies.
2. Correctness: errors and partial failures, timeouts, sessions closed, jobs always closed,
   signals, exit codes.
3. Consistency: same behavior in managed and standalone mode and across plugins; data matches
   what the backend expects.
4. Packaging: minimal runtime dependencies, test and development ones in the dev group,
   correct metadata and URLs.
5. Documentation: README, docs/ and mkdocs match the code, examples work, no duplication.
6. CONTRIBUTING.md: structure, test suites, files and commands match the repository.
7. Simplicity: redundant, duplicated or needlessly complex code, unused code, code kept
   only for backward compatibility (state the impact on users and backend).
8. Comments: missing, wrong, outdated or verbose ones.

### Test review

1. Map the existing tests: options, modes, platforms and error cases covered.
2. Fix weak or missing asserts, duplication, repeated fixtures, wrong names or folders.
3. Add the missing ones: uncovered platforms, authentication failures, unreachable devices and
   backend, partial failures, cancellation.

If a new test finds a bug, fix it only if the fix is small; otherwise report it.

### What goes where

- In the PR: documentation, comments, tests, small fixes and local simplifications that
  do not change behavior. Unused code only after confirmation, in separate commits.
  Carry on with the rest of the review while waiting.
- In the report only: large refactorings, design choices, breaking changes.

### Report (PR description)

- Problems found, by severity, with file and line
- What was fixed and what is left to decide
- Unused code: removed after confirmation, or still waiting
- Tests: changed, moved or added, and what is still uncovered
- Commands run with their result, and what could not be verified

## Git

Conventional Commits, one change per commit, comment-only changes apart. Never merge
the PR.
