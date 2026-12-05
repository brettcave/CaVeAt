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
