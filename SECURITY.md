# Security policy

## Supported versions

Only the latest release receives fixes.

## Reporting a vulnerability

Please do not open a public issue. Use GitHub's private vulnerability reporting ("Report a vulnerability" under the Security tab of this repository). You should get an answer within a week.

## Things to know

- Configuration files can contain SQL that runs with the permissions of the configured connection. Treat a config file like code and review changes to it.
- Use a read-only database user for CI checks.
- Keep credentials out of the config: use `${DATABASE_URL}` and your CI's secret store. Passwords are hidden in connection error messages, but reports include check messages and samples of failing rows, so avoid checks that sample sensitive columns, or set `sample_size: 0`.
