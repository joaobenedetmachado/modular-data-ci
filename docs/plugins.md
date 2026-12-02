# Writing a plugin module

A plugin is a normal Python package that exposes a `ValidationModule` through an entry point. Once installed next to `modular-data-ci`, its module can be used in YAML like a built-in one, appears in `modular-data-ci modules`, and is included in `modular-data-ci schema`.

A complete example lives in [`examples/plugin/`](../examples/plugin/).

## 1. The module

```python
from pydantic import Field

from modular_data_ci.modules import ExecutionContext, ModuleParams, ValidationModule
from modular_data_ci.results import CheckOutcome


class EvenRowsParams(ModuleParams):  # unknown keys are rejected
    table: str = Field(min_length=1)


class EvenRowsModule(ValidationModule[EvenRowsParams]):
    """Even rows: the table has an even number of rows."""  # shown by `modules`

    name = "even_rows"  # used as `module: even_rows`
    params_model = EvenRowsParams

    def run(self, params: EvenRowsParams, context: ExecutionContext) -> CheckOutcome:
        source = context.source
        count = source.scalar(f"SELECT COUNT(*) FROM {source.quote(params.table)}")
        if count % 2:
            return CheckOutcome.failure(f"{count} rows, expected an even number", rows=count)
        return CheckOutcome.success(f"{count} rows", rows=count)
```

Rules:

- Use `source.quote()` for table and column names and `source.placeholder()` plus bind parameters for values. Never format user values into SQL.
- Use `context.now` instead of `datetime.now()`, so every check in a run shares one reference time.
- Return a `CheckOutcome`. Raising is fine for unexpected problems; the engine reports it as `error`.
- Put anything useful for debugging in the outcome's keyword details; they end up in the JSON report.

## 2. The entry point

```toml
[project.entry-points."modular_data_ci.modules"]
even_rows = "my_package:EvenRowsModule"
```

The entry point name must equal the module's `name`. Names already used by built-in modules are rejected.

## 3. Testing it

```python
import duckdb
from datetime import datetime, timezone

from modular_data_ci.connections.duckdb_source import DuckDBSource
from modular_data_ci.modules import ExecutionContext


def test_even_rows():
    conn = duckdb.connect()
    conn.execute("CREATE TABLE t AS SELECT * FROM range(4)")
    context = ExecutionContext(
        source=DuckDBSource.from_connection(conn), now=datetime.now(timezone.utc)
    )
    module = EvenRowsModule()
    outcome = module.run(module.parse_params({"table": "t"}), context)
    assert outcome.status.value == "success"
```

## Registering without packaging

For a one-off module inside a project, register it in code and use the Python API:

```python
from modular_data_ci.engine import Engine
from modular_data_ci.registry import ModuleRegistry

registry = ModuleRegistry.default()
registry.register(EvenRowsModule)
report = Engine(registry).run(config)
```
