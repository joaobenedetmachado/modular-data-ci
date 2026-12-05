# Configuration reference

A configuration file is YAML. A complete example lives in [`examples/modular-data-ci.yml`](../examples/modular-data-ci.yml).

```yaml
version: 1            # optional, only 1 is supported
connection: { ... }   # required
include: [ ... ]      # optional
defaults: { ... }     # optional
modules: { ... }      # optional
checks: [ ... ]       # required, at least one
```

## Editor completion

Generate the JSON Schema once (it includes installed plugins) and point the YAML language server at it, e.g. in VS Code with the Red Hat YAML extension:

```bash
modular-data-ci schema -o .modular-data-ci.schema.json
```

```yaml
# yaml-language-server: $schema=.modular-data-ci.schema.json
version: 1
```

Unknown keys are rejected everywhere, so typos fail loudly instead of being ignored. Duplicate keys in a mapping are also rejected.

## `connection`

| Type | Keys |
|---|---|
| `duckdb` | `path` (default `:memory:`), `read_only` (default `false`), `files`, `setup` (see below). Relative paths are relative to the working directory. A missing file is an error (DuckDB would otherwise create an empty database) |
| `sqlalchemy` | `url` (required), `connect_args` (passed to the driver, e.g. a statement timeout). Needs `pip install modular-data-ci[sqlalchemy]` plus the database driver. Passwords are hidden in connection error messages |

```yaml
connection:
  type: sqlalchemy
  url: ${DATABASE_URL}
```

### Checking files with DuckDB

`files` maps view names to CSV, Parquet or JSON files (globs such as `data/*.parquet` work), so checks can run on files without loading them into a database first. `setup` runs SQL right after connecting, e.g. to load an extension or attach another database.

```yaml
connection:
  type: duckdb            # in-memory
  files:
    orders: exports/orders.csv
    events: lake/events/*.parquet
  setup:
    - INSTALL httpfs
    - LOAD httpfs
```

A missing file or a failing setup statement makes every check report `error` with the reason.

## `include`

Split checks across files. Paths are relative to the including file; globs are expanded in sorted order. Included files may only contain `checks:`; their checks are appended after the main file's, in order. `${VAR}` interpolation and validation run on the merged result.

```yaml
# modular-data-ci.yml
connection: { type: duckdb, path: warehouse.duckdb }
include:
  - checks/*.yml
```

```yaml
# checks/orders.yml
checks:
  - { name: orders_not_empty, module: row_count, table: orders, min: 1 }
```

## `defaults`

Values for every check that does not set them: `enabled`, `required`, `tags`.

```yaml
defaults:
  required: false     # start in warning mode, promote checks one by one
  tags: [warehouse]
```

## `modules`

Settings applied to every check of a module. Today only `enabled`:

```yaml
modules:
  aggregation:
    enabled: false   # every aggregation check is reported as skipped
```

Listing a module that no check uses is an error (it is almost always a typo).

## `checks`

Each check is a mapping. These keys are common to every module:

| Key | Default | Meaning |
|---|---|---|
| `name` | required | Unique. Letters, digits, `_`, `.`, `-`; max 128 characters |
| `module` | required | A built-in module (below) or a plugin; `modular-data-ci modules` lists them |
| `enabled` | `true` | `false` reports the check as `skipped` |
| `required` | `true` | `false` reports failures without failing the run |
| `description` | none | Free text shown in reports |
| `tags` | none | A tag or list of tags for selecting checks with `--tag` |
| `when` | none | Execution conditions, see below |

Every other key belongs to the module. See [Modules](#modules) below.

### `when`: execution conditions

All parts that are present must hold (logical AND). When they do not, the check is reported as `skipped` with the reason.

```yaml
when:
  env:
    TARGET: prod                       # must equal
    GITHUB_REF_NAME: [main, release]   # must equal one of
  depends_on: [orders_schema]          # these checks must have ended in success
  sql: SELECT COUNT(*) > 0 FROM orders # must return true or a non-zero number
```

| Part | Rules |
|---|---|
| `env` | Values are compared as strings. YAML `true`/`false` match the strings `"true"`/`"false"`. An unset variable never matches |
| `depends_on` | A name or a list of names. Dependencies must be declared **above** the check, so the run order is always the file order and cycles are impossible. A dependency that was skipped, failed, errored, or was filtered out of the run skips the dependent check |
| `sql` | Evaluated last, only if `env` and `depends_on` hold. `NULL` or no rows counts as false. A non-boolean, non-numeric result is reported as `error` |

## Modules

Table and column names are quoted for the target database, so `schema.table`, mixed case and reserved words work. Timestamp columns are assumed to hold UTC.

### `schema`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | Table name, optionally `schema.table` |
| `columns` | required | Mapping of column name to spec (below). Names match case-insensitively |
| `allow_extra_columns` | `true` | `false` fails when the table has columns not listed |

Column spec: `type` (optional), `required` (default `true`: the column must exist), `nullable` (default `true`; `false` counts NULL values and fails if any).

Types compare case-insensitively with common synonyms: `int`/`integer`/`int4`, `bigint`/`int8`, `double`/`float8`/`double precision`, `varchar`/`text`/`string`, `boolean`/`bool`, `timestamp`/`datetime`, `decimal`/`numeric`. Without parentheses the size is ignored (`varchar` matches `VARCHAR(255)`); with parentheses it must match exactly (`decimal(18,2)`).

A missing table is a `failure`.

```yaml
- name: orders_schema
  module: schema
  table: orders
  columns:
    order_id: { type: integer, nullable: false }
    coupon_code: { type: varchar, required: false }
  allow_extra_columns: false
```

### `freshness`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `timestamp_column` | required | |
| `max_age` | required | Duration: `90s`, `30m`, `24h`, `7d`, `2w`, or seconds |
| `where` | none | SQL filter applied before taking the newest timestamp |

Fails when the newest timestamp is older than `max_age` relative to the run's start, or when there are no rows.

### `aggregation`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `function` | required | `count`, `count_distinct`, `sum`, `avg`, `min`, `max` |
| `column` | none | Required for every function except `count` (`count` without a column is `COUNT(*)`) |
| `where` | none | SQL filter |
| `period` | none | `{column, window}`: only rows in `[now - window, now)` |
| `condition` | | Compare the aggregate with a value: `"> 0"` or `{operator, value, tolerance}` |
| `compare_to_previous` | | `{max_relative_change}`: compare with the window before (`[now - 2*window, now - window)`). Needs `period` |

Exactly one of `condition` or `compare_to_previous`. A NULL aggregate (no matching rows) fails a `condition`. With `compare_to_previous`, NULL counts as 0; 0 in both periods passes, 0 then non-zero fails (the relative change is undefined).

Tolerance: `absolute` (same unit as the value) and/or `relative` (fraction of the value); the larger allowance wins. `{operator: "==", value: 1000, tolerance: {relative: 0.05}}` accepts 950 to 1050.

### `custom_sql`

| Key | Meaning |
|---|---|
| `sql` | Query returning exactly one row with one numeric or boolean column |
| `condition` | Same as aggregation |

No rows or NULL is a `failure`. More than one row or column, or a non-numeric value, is an `error`. Booleans count as 1 and 0.

```yaml
- name: no_negative_amounts
  module: custom_sql
  sql: SELECT COUNT(*) FROM orders WHERE amount < 0
  condition: "== 0"
```

### `row_count`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `min` | none | Fewest rows allowed |
| `max` | none | Most rows allowed |
| `where` | none | SQL filter |

At least one of `min` or `max`.

```yaml
- name: orders_not_empty
  module: row_count
  table: orders
  min: 1
```

### `not_null`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `columns` | required | List of columns that must not contain NULL |
| `max_nulls` | `0` | NULLs tolerated per column |
| `where` | none | SQL filter |

Runs one query for all columns. The message lists each offending column with its NULL count.

```yaml
- name: customer_contact_complete
  module: not_null
  table: customers
  columns: [email, country]
```

### `uniqueness`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `columns` | required | A column or a list forming a composite key |
| `ignore_nulls` | `true` | Skip rows with a NULL in any key column |
| `where` | none | SQL filter |
| `sample_size` | `5` | Duplicated keys included in `details.sample` (0 to 100) |

```yaml
- name: one_row_per_order
  module: uniqueness
  table: order_items
  columns: [order_id, line_number]
```

### `accepted_values`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `column` | required | |
| `values` | required | Allowed values (strings, numbers or booleans) |
| `allow_null` | `true` | `false` counts NULL as an unexpected value |
| `where` | none | SQL filter |
| `sample_size` | `10` | Unexpected values listed in `details.unexpected_values` with their counts |

Values are passed as bind parameters, never pasted into SQL.

```yaml
- name: known_order_status
  module: accepted_values
  table: orders
  column: status
  values: [pending, paid, shipped, cancelled]
```

### `value_range`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `column` | required | Numeric column |
| `min` | none | Lower bound |
| `max` | none | Upper bound |
| `inclusive` | `true` | `false` treats values equal to a bound as out of range |
| `where` | none | SQL filter |

NULLs are ignored; combine with `not_null` to forbid them. On failure the message includes the smallest and largest offending values.

```yaml
- name: sane_discounts
  module: value_range
  table: orders
  column: discount_pct
  min: 0
  max: 100
```

### `pattern`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `column` | required | |
| `regex` | required | Every non-NULL value must match the **whole** expression |
| `where` | none | SQL filter |
| `sample_size` | `5` | Non-matching values in `details.sample` |

On DuckDB, PostgreSQL and MySQL/MariaDB the match runs in SQL. On other databases the distinct values are fetched and matched in Python, which is fine for low-cardinality columns but slow for large ones. Write expressions that work in both RE2/POSIX and Python syntax (avoid lookarounds).

```yaml
- name: valid_emails
  module: pattern
  table: customers
  column: email
  regex: '[^@\s]+@[^@\s]+\.[a-z]+'
```

### `referential_integrity`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | Child table |
| `column` | required | Foreign key column |
| `references` | required | `{table, column}` of the parent |
| `where` | none | Filter on the child table (alias `c`) |
| `sample_size` | `5` | Missing key values in `details.sample` |

NULL foreign keys are ignored; use `not_null` to forbid them.

```yaml
- name: orders_have_customers
  module: referential_integrity
  table: orders
  column: customer_id
  references: { table: customers, column: id }
```

### `table_comparison`

| Key | Default | Meaning |
|---|---|---|
| `source` | required | `{table, where}`: the reference side |
| `target` | required | `{table, where}`: the side that must match |
| `function` | `count` | `count`, `count_distinct`, `sum`, `min`, `max` |
| `column` | none | Required for every function except `count` |
| `tolerance` | none | `{absolute, relative}`, relative to the source value |

NULL aggregates count as 0. Both tables must be reachable from the same connection.

```yaml
- name: no_rows_lost_in_transform
  module: table_comparison
  source: { table: raw.orders, where: "status != 'test'" }
  target: { table: analytics.orders }
```

### `failing_rows`

| Key | Default | Meaning |
|---|---|---|
| `sql` | required | A SELECT returning the rows that break the rule |
| `max_rows` | `0` | Rows tolerated |
| `sample_size` | `5` | Rows included in `details.sample` |

The query is wrapped as a subquery, so it must not end with anything but an optional `;`. Prefer this over `custom_sql` when the offending rows themselves are useful in the report.

```yaml
- name: shipped_orders_have_tracking
  module: failing_rows
  sql: |
    SELECT order_id, status FROM orders
    WHERE status = 'shipped' AND tracking_code IS NULL
```

### `string_length`

| Key | Default | Meaning |
|---|---|---|
| `table` | required | |
| `column` | required | |
| `min_length` | none | |
| `max_length` | none | |
| `where` | none | SQL filter |

Uses the database's `LENGTH()`. NULLs are ignored.

```yaml
- name: iso_country_codes
  module: string_length
  table: customers
  column: country
  min_length: 2
  max_length: 2
```

## Environment variables

Any string value can reference environment variables:

| Syntax | Result |
|---|---|
| `${VAR}` | Value of `VAR`. The config is invalid if `VAR` is not set |
| `${VAR:-default}` | Value of `VAR`, or `default` when unset or empty |
| `$${VAR}` | The literal text `${VAR}` |

Interpolation happens after YAML parsing, on values only, so a variable can never inject YAML structure. `$1` and `$$` (common in SQL) are left untouched. Typed fields still validate after interpolation, so `enabled: ${RUN_SLOW:-false}` works.

Use variables for secrets instead of committing them:

```yaml
connection:
  type: sqlalchemy
  url: ${DATABASE_URL}
```

## Selecting checks

The order of decisions for each check:

1. CLI filters (`--only`, `--skip`, `--module`, `--tag`, see [cli.md](cli.md)) remove checks from the run and the report entirely. Unknown names are an error.
2. `enabled: false` on the check, or `enabled: false` on its module, reports it as `skipped`.
3. `when` is evaluated at run time, in file order.

## Errors

Invalid configuration exits with code `2` and lists every problem with its location:

```
Invalid configuration in modular-data-ci.yml (3 problems):
  - connection.pth: unknown key
  - checks[0] (orders_fresh).enabled: Input should be a valid boolean, unable to interpret input
  - checks[1] (b).when: 'when' needs at least one of 'env', 'depends_on' or 'sql'
```
