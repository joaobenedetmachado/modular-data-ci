# Recipes

Short answers to common data quality needs. Each snippet is one entry under `checks:`.

## A table must never be empty

```yaml
- { name: orders_not_empty, module: row_count, table: orders, min: 1 }
```

## Primary key: unique and not null

```yaml
- { name: orders_pk_unique, module: uniqueness, table: orders, columns: [order_id] }
- { name: orders_pk_present, module: not_null, table: orders, columns: [order_id] }
```

## Yesterday's load arrived

```yaml
- name: orders_loaded_yesterday
  module: aggregation
  table: orders
  function: count
  period: { column: created_at, window: 1d }
  condition: "> 0"
```

## Volume did not drop or spike

```yaml
- name: orders_volume_stable
  module: aggregation
  table: orders
  function: count
  period: { column: created_at, window: 1d }
  compare_to_previous: { max_relative_change: 0.5 }
  required: false
```

## Nothing lost between staging and production

```yaml
- name: staging_to_prod_rows
  module: table_comparison
  source: { table: staging.orders }
  target: { table: prod.orders }
  tolerance: { absolute: 10 }
```

## Business rule with the offending rows in the report

```yaml
- name: refunds_not_above_amount
  module: failing_rows
  sql: SELECT order_id, amount, refunded FROM orders WHERE refunded > amount
```

## Check a CSV export before uploading it

```yaml
connection:
  type: duckdb
  files: { export: out/export.csv }
checks:
  - { name: export_ids_unique, module: uniqueness, table: export, columns: [id] }
```

## Only on the main branch, only after the schema passed

```yaml
- name: revenue_target
  module: custom_sql
  sql: SELECT SUM(amount) FROM orders
  condition: ">= 1000"
  when:
    env: { GITHUB_REF_NAME: main }
    depends_on: orders_schema
```

## Warn first, enforce later

Start a new check with `required: false`, watch it for a few runs, then remove the flag. Or set `defaults: { required: false }` for a whole new config and promote checks one at a time.

## Fast checks on pull requests, everything nightly

```yaml
- { name: pk_unique, module: uniqueness, table: orders, columns: [id], tags: [pr] }
```

```bash
modular-data-ci run --tag pr    # pull requests
modular-data-ci run             # nightly schedule
```
