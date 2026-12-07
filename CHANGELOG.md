# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-06

### Added

- Modules: `row_count`, `not_null`, `uniqueness`, `accepted_values`, `value_range`, `string_length`, `pattern`, `referential_integrity`, `table_comparison`, `failing_rows`.
- Check `tags`, top-level `defaults`, and `--tag` selection.
- DuckDB `files` (views over CSV/Parquet/JSON) and `setup` statements.
- CLI: `init`, `show`, `diff`, `schema`; `run --dry-run`, `--fail-fast`, `--format json`, `--markdown`, `--env-file`.
- JSON Schema for editor completion.
- Python API: `modular_data_ci.run_checks`.
- Total run duration in the summary and the JSON report.
- `include` to split checks across files; `connect_args` for SQLAlchemy connections.
- `list --json`, `modules --json`; descriptions and tags in results and JUnit properties.
- Action input `working-directory`.

### Fixed

- SQLAlchemy sources failed on statements that return no rows.
- DuckDB `TIMESTAMPTZ` columns raised an error because `pytz` was missing.

## [0.1.0] - 2026-11-23

First public release.

### Added

- YAML configuration validated with Pydantic, with readable error locations, environment variable interpolation (`${VAR}`, `${VAR:-default}`) and duplicate-key detection.
- `when` execution conditions: `env`, `depends_on` and `sql`.
- Module registry with entry-point plugins (`modular_data_ci.modules`).
- Execution engine that never stops on a single broken check and always produces a report.
- DuckDB and SQLAlchemy data sources.
- Built-in modules: `schema`, `aggregation`, `freshness`, `custom_sql`.
- CLI: `run`, `validate`, `list`, `modules`; `--only`, `--skip`, `--module`, `-v`, `-q`, `--color`.
- Reports: terminal summary, JSON (`schema_version` 1), JUnit XML, GitHub annotations and job summary.
- Composite GitHub Action with `passed` output.
