# Contributing

## Setup

```bash
git clone https://github.com/Shahoud867/aeronet-lite.git
cd aeronet-lite
pip install -r requirements-dev.txt
```

## Before submitting a change

```bash
make check   # ruff + mypy + pytest
```

All three must pass. CI runs the same checks on every push and pull request.

## Guidelines

- Keep modules free of import-time side effects (no training models, no
  `print()`, no network calls at import time).
- Add or update tests under `tests/unit/` for behavior changes, and
  `tests/integration/` for changes that cross module boundaries.
- Prefer `logging` over `print()` for anything beyond a CLI entry point.
- Functions that consume randomness (grid generation, delivery generation,
  the GA fleet selector) must accept a `seed` parameter so runs stay
  reproducible in tests.
- Run `make format` to auto-fix lint issues before committing.

## Commit messages

Keep the first line under ~70 characters and explain *why* the change was
made, not just what changed.
