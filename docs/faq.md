# FAQ

**How is this different from dbt tests or Great Expectations?**
It is smaller and CI-first: one YAML file, one command, standard exit codes, GitHub annotations. It does not need a dbt project, and it does not generate data docs or manage expectation suites. If you already use dbt, its tests cover models it builds; this tool also covers raw tables, exports and files.

**Does it modify my data?**
No. Built-in modules only run `SELECT` queries. `custom_sql`, `failing_rows`, `when.sql` and `connection.setup` run whatever you write, so use a read-only database user in CI.

**Which databases are supported?**
DuckDB natively, and anything SQLAlchemy supports through the `sqlalchemy` connection (tested with SQLite; PostgreSQL and MySQL work with their drivers installed).

**Why is a check `skipped`?**
It is disabled (`enabled: false` or its module is disabled), or its `when` condition did not hold. The message says which. `--dry-run` shows the plan without connecting.

**Why does a missing table count as `failure` in `schema` but `error` elsewhere?**
For `schema`, the table's existence is part of what is being checked. Other modules cannot evaluate their rule without it, so the check could not complete.

**Are timestamps compared in UTC?**
Yes. Timestamp columns without a time zone are assumed to hold UTC, and the run's reference time is UTC.

**Can I run only some checks?**
`--only`, `--skip`, `--module` and `--tag`. Filtered checks are left out of the report entirely.

**How do I keep secrets out of the config?**
`${DATABASE_URL}` references read the environment at load time. Locally, `--env-file .env`; in CI, your secret store.

**Can a check depend on another one?**
`when: { depends_on: other_check }`. The dependency must be declared above, so the run order is always the file order.
