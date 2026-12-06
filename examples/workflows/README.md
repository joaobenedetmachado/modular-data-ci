# Example workflows

Copy one into `.github/workflows/` of your repository.

| File | When to use it |
|---|---|
| [`data-quality-action.yml`](data-quality-action.yml) | The default: the action on pull requests, pushes and a daily schedule, reports uploaded as artifacts |
| [`data-quality-pip.yml`](data-quality-pip.yml) | You prefer plain `pip install` and the CLI |
| [`data-quality-postgres.yml`](data-quality-postgres.yml) | Checks against a throwaway Postgres seeded in the job |
| [`data-quality-nightly.yml`](data-quality-nightly.yml) | Fast `pr`-tagged checks on pull requests, everything nightly |

All of them need the database URL as a repository secret (`DATABASE_URL`) unless the data lives in the repository.
