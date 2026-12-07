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

## Delete merged branch

Call the reusable workflow when a pull request closes. It deletes the head branch only when the pull request was merged, the branch belongs to the same repository, is not the default or a protected branch, still points to the merged head SHA, and is not used by another open pull request as its head or base. Fork branches and branches that fail any safety check are left alone. An already-deleted branch is treated as success; other GitHub API errors fail the job.

Example caller:

```yaml
name: Delete merged branch
on:
  pull_request:
    branches: [main]
    types: [closed]
permissions: {}
jobs:
  delete-merged-branch:
    if: github.event.pull_request.merged == true
    permissions:
      contents: write
      pull-requests: read
    uses: brettcave/CaVeAt/.github/workflows/delete-merged-branch.yml@main
```

The reusable workflow takes no inputs or secrets and reads pull request data from the caller's event context. `contents: write` permits branch deletion, while `pull-requests: read` permits the open-pull-request safety checks. The workflow does not check out the caller repository or use third-party actions. The equivalent caller in CaVeAt is `.github/workflows/cleanup-branches.yml`.

Run the tests with:

`uv run --no-project --with pytest --with pyyaml pytest -q tests`

## Workflow linting

The `actionlint` workflow checks the repository's GitHub Actions workflow files on pull requests and pushes to `main`.
