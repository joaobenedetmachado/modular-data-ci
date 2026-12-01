# Contributing

Thanks for helping. Issues and pull requests are welcome.

## Setup

```bash
git clone https://github.com/joaobenedetmachado/modular-data-ci
cd modular-data-ci
uv sync
uv run pytest
```

Optional: `uvx pre-commit install` runs Ruff and basic file checks on every commit.

## Before opening a pull request

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest
```

- Keep changes focused; one feature or fix per pull request.
- Add tests for new behaviour. Module tests run against DuckDB; add a SQLite case in `tests/test_modules_sqlite.py` when SQL differs between dialects.
- Update the docs in `docs/` and add a line under **Unreleased** in `CHANGELOG.md`.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `test:`, `ci:`, `refactor:`.

## Adding a built-in module

1. Create `src/modular_data_ci/modules/<name>.py` with a `ModuleParams` subclass and a `ValidationModule` subclass (see `row_count.py` for a small example).
2. Register it in `_builtin_modules()` in `registry.py`.
3. Add `tests/test_module_<name>.py`.
4. Document it in `docs/configuration.md` and the README module table.

Modules must only use the `DataSource` protocol (`quote()` for identifiers, `placeholder()` for values) so they work on every backend.

## Scope

The project validates data in CI. Orchestration, scheduling, dashboards and hosted services are out of scope; see [PROJECT_PLAN.md](PROJECT_PLAN.md).
