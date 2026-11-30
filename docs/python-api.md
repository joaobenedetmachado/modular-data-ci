# Python API

The CLI is a thin layer over a small Python API. Use it to run checks from a notebook, an orchestrator task, or a test suite.

```python
from modular_data_ci import run_checks

report = run_checks("modular-data-ci.yml", tags=["nightly"])

for result in report.results:
    print(result.status.value, result.name, result.message)

if not report.passed:
    raise RuntimeError(f"{report.summary.blocking} blocking data quality failures")
```

`run_checks(config, *, env=None, only=(), skip=(), modules=(), tags=(), fail_fast=False)`

| Argument | Meaning |
|---|---|
| `config` | A path, YAML text (anything containing a newline), or a `Config` object |
| `env` | Variables for `${VAR}` interpolation and `when.env`. Defaults to `os.environ` |
| `only`, `skip`, `modules`, `tags`, `fail_fast` | Same as the CLI options |

It returns a `RunReport` and raises `ConfigError` only when the configuration is invalid. Failing data never raises.

## Inside pytest

```python
import pytest
from modular_data_ci import run_checks


def test_warehouse_quality():
    report = run_checks("modular-data-ci.yml")
    failures = [f"{r.name}: {r.message}" for r in report.results if r.blocking]
    assert not failures, "\n".join(failures)
```

## In an Airflow task

```python
from airflow.decorators import task


@task
def data_quality():
    from modular_data_ci import run_checks

    report = run_checks("/opt/airflow/dags/checks.yml", tags=["daily"])
    if not report.passed:
        raise ValueError(report.model_dump_json(indent=2))
```

## Lower level

`Engine` runs a loaded `Config` and accepts a custom `ModuleRegistry`, a data source factory and a clock, which is how the test suite injects fakes:

```python
from datetime import datetime, timezone
from modular_data_ci.config import load_config
from modular_data_ci.engine import Engine

engine = Engine(clock=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc))
report = engine.run(load_config("modular-data-ci.yml"))
```
