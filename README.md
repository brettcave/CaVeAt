# CaVeAt

Reusable GitHub Actions workflows.

## Python CI

Call the reusable Python CI workflow from another repository. It runs the test command for each configured Python version and can run Ruff linting on eligible pull requests.

| Input | Type | Default | Description |
| --- | --- | --- | --- |
| `python-versions` | string | `'["3.12", "3.13"]'` | JSON array of Python versions to test. |
| `test-command` | string | `uv run --locked --python "$PYTHON_VERSION" --group dev pytest -q` | Shell command used to run the test suite. `$PYTHON_VERSION` is set to the matrix version. |
| `working-directory` | string | `.` | Working directory containing the Python project. |
| `lint` | boolean | `true` | Whether to run Ruff linting on eligible pull requests. |
| `lint-command` | string | `uvx ruff check .` | Shell command used for linting. |
| `lint-python-version` | string | `"3.13"` | Python version used by the lint job. |

Example caller:

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
permissions:
  contents: read
jobs:
  ci:
    uses: brettcave/CaVeAt/.github/workflows/python-ci.yml@main
```

Linting runs only on non-draft pull requests: when opened, when new commits are pushed, when reopened, or when marked ready for review. It is skipped for drafts and for pushes. The caller chooses which pull request events trigger its workflow.

Projects that do not use uv can override `test-command`, for example: `with: { test-command: "python -m pip install pytest && python -m pytest" }`.

## Rails CI

Call the reusable Rails CI workflow from another repository. It runs the Rails test command against PostgreSQL, optionally runs system tests and uploads screenshots on failure, and runs Brakeman, bundler-audit, and importmap audits when available. RuboCop linting runs only on eligible non-draft pull requests.

| Input | Type | Default | Description |
| --- | --- | --- | --- |
| `ruby-version` | string | `""` | Ruby version to use. An empty value uses `ruby/setup-ruby`'s `default`, which reads `.ruby-version`, `.tool-versions`, or `mise.toml`. |
| `postgres-image` | string | `postgres:17` | PostgreSQL container image used by the test job. |
| `working-directory` | string | `.` | Working directory containing the Rails application. |
| `test-command` | string | `bin/rails db:prepare test` | Shell command used to run the test suite. |
| `system-tests` | boolean | `true` | Whether to run system tests. |
| `system-test-command` | string | `bin/rails db:prepare test:system` | Shell command used to run system tests. |
| `scan` | boolean | `true` | Whether to run security and importmap scans. |
| `lint` | boolean | `true` | Whether to run RuboCop on eligible pull requests. |
| `lint-command` | string | `bin/rubocop -f github` | Shell command used for linting. |

Example caller:

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
permissions:
  contents: read
jobs:
  ci:
    uses: brettcave/CaVeAt/.github/workflows/rails-ci.yml@main
```

Callers need `bin/rubocop` and `bin/brakeman` (Rails 8 generates both) and a Rails app configured to use `pg`. The caller chooses which pull request events trigger the workflow.

## Workflow linting

The `actionlint` workflow checks the repository's GitHub Actions workflow files on pull requests and pushes to `main`.
