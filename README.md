# CaVeAt

Reusable GitHub Actions workflows.

## Python CI

Call the Python CI workflow from another repository:

```yaml
name: CI

on: [push, pull_request]

jobs:
  test:
    uses: brettcave/CaVeAt/.github/workflows/python-ci.yml@main
```

The workflow sets up Python 3.x, installs `pytest`, and runs `python -m pytest`.

## Python uv CI

Call the reusable uv-based Python CI workflow from another repository. It runs the test command for each configured Python version and can run Ruff linting on eligible pull requests.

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
    uses: brettcave/CaVeAt/.github/workflows/python-uv-ci.yml@main
```

Linting runs only on non-draft pull requests: when opened, when new commits are pushed, when reopened, or when marked ready for review. It is skipped for drafts and for pushes. The caller chooses which pull request events trigger its workflow.

## Workflow linting

The `actionlint` workflow checks the repository's GitHub Actions workflow files on pull requests and pushes to `main`.
