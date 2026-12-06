"""Command line entry point.

    modular-data-ci run --config modular-data-ci.yml --report report.json

Exit codes: 0 all required checks passed, 1 a required check failed or errored,
2 invalid arguments or configuration.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import yaml

from modular_data_ci import __version__
from modular_data_ci.config import Config, load_config, plan_checks
from modular_data_ci.config.env_file import merged_env
from modular_data_ci.config.json_schema import build_json_schema
from modular_data_ci.engine import Engine
from modular_data_ci.errors import ConfigError, ModularDataCIError
from modular_data_ci.registry import ModuleRegistry, resolve_checks
from modular_data_ci.reporting import (
    append_step_summary,
    diff_statuses,
    in_github_actions,
    load_statuses,
    render_annotations,
    render_diff,
    render_json,
    render_markdown,
    render_terminal,
    use_color,
    write_json,
    write_junit,
)
from modular_data_ci.results import EXIT_CHECKS_FAILED, EXIT_OK, EXIT_USAGE_ERROR
from modular_data_ci.scaffold import starter_config

DEFAULT_CONFIG_NAMES = ("modular-data-ci.yml", "modular-data-ci.yaml", ".modular-data-ci.yml")
CONFIG_ENV_VAR = "MDCI_CONFIG"
EXIT_INTERRUPTED = 130


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="modular-data-ci",
        description="Configuration-driven data quality checks for CI.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="<command>")

    run = commands.add_parser("run", help="run the configured checks")
    _add_config_argument(run)
    run.add_argument("--report", type=Path, help="write a JSON report to this path")
    run.add_argument("--junit", type=Path, help="write a JUnit XML report to this path")
    run.add_argument("--markdown", type=Path, help="write a Markdown summary to this path")
    run.add_argument(
        "-x",
        "--fail-fast",
        action="store_true",
        help="stop after the first required check that fails (the rest are skipped)",
    )
    run.add_argument(
        "--dry-run",
        action="store_true",
        help="validate and print which checks would run, without connecting",
    )
    run.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="stdout format (default: text); json prints the full report",
    )
    run.add_argument(
        "--color",
        choices=["auto", "always", "never"],
        default="auto",
        help="colorize output (default: auto; honours NO_COLOR)",
    )
    noise = run.add_mutually_exclusive_group()
    noise.add_argument(
        "-v", "--verbose", action="count", default=0, help="show check details (-vv: all)"
    )
    noise.add_argument("-q", "--quiet", action="store_true", help="only list failing checks")
    run.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="NAME",
        help="run only this check (repeatable)",
    )
    run.add_argument(
        "--skip",
        action="append",
        default=[],
        metavar="NAME",
        help="leave out this check (repeatable)",
    )
    run.add_argument(
        "--module",
        action="append",
        default=[],
        metavar="MODULE",
        help="run only checks of this module (repeatable)",
    )
    run.add_argument(
        "--tag",
        action="append",
        default=[],
        metavar="TAG",
        help="run only checks with this tag (repeatable; any tag matches)",
    )
    validate = commands.add_parser(
        "validate", help="check the configuration without connecting to the data source"
    )
    _add_config_argument(validate)

    listing = commands.add_parser("list", help="list the configured checks")
    _add_config_argument(listing)
    listing.add_argument("--json", action="store_true", help="print JSON")

    show = commands.add_parser("show", help="print one check with its validated settings")
    _add_config_argument(show)
    show.add_argument("name", help="check name")

    diff = commands.add_parser("diff", help="compare check statuses between two JSON reports")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="exit 1 when a check went from success to anything else",
    )

    schema = commands.add_parser(
        "schema", help="print the JSON Schema of the config file (for editor completion)"
    )
    schema.add_argument("-o", "--output", type=Path, help="write to this file instead of stdout")

    init = commands.add_parser("init", help="write a starter configuration file")
    init.add_argument("path", nargs="?", type=Path, default=Path(DEFAULT_CONFIG_NAMES[0]))
    init.add_argument("--connection", choices=["duckdb", "sqlalchemy"], default="duckdb")
    init.add_argument("--table", default="my_table", help="table used in the example checks")
    init.add_argument("--force", action="store_true", help="overwrite an existing file")

    modules = commands.add_parser(
        "modules", help="list available validation modules (built-in and plugins)"
    )
    modules.add_argument("--json", action="store_true", help="print JSON")
    return parser


def _add_config_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--env-file",
        action="append",
        default=[],
        type=Path,
        metavar="PATH",
        help="read variables from a .env file (repeatable; real environment variables win)",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        help=f"configuration file (default: ${CONFIG_ENV_VAR}, then {DEFAULT_CONFIG_NAMES[0]})",
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return EXIT_OK
    try:
        return _command(args.command)(args)
    except ModularDataCIError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE_ERROR
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return EXIT_INTERRUPTED


def _run(args: argparse.Namespace) -> int:
    args.config = find_config(args.config)
    env = merged_env(os.environ, args.env_file)
    config = load_config(args.config, env=env)
    if args.dry_run:
        return _dry_run(args, config)
    report = Engine(env=env).run(
        config,
        only=_split(args.only),
        skip=_split(args.skip),
        modules=_split(args.module),
        tags=_split(args.tag),
        config_path=str(args.config),
        fail_fast=args.fail_fast,
    )
    if args.format == "json":
        sys.stdout.write(render_json(report) + "\n")
    else:
        color = use_color(args.color, sys.stdout)
        sys.stdout.write(
            render_terminal(report, color=color, verbosity=-1 if args.quiet else args.verbose)
        )
    if in_github_actions():
        if args.format == "text":  # keep stdout parseable in json mode
            sys.stdout.write(render_annotations(report, str(args.config)))
        append_step_summary(report)
    try:
        if args.report:
            write_json(report, args.report)
        if args.junit:
            write_junit(report, args.junit)
        if args.markdown:
            args.markdown.parent.mkdir(parents=True, exist_ok=True)
            args.markdown.write_text(render_markdown(report), encoding="utf-8")
        written = [path for path in (args.report, args.junit, args.markdown) if path]
        if written and args.format == "text":
            print(f"reports: {', '.join(str(path) for path in written)}")
    except OSError as exc:
        print(f"error: cannot write report: {exc}", file=sys.stderr)
        return EXIT_USAGE_ERROR
    return report.exit_code


def _split(values: Sequence[str]) -> list[str]:
    """Accept both ``--only a --only b`` and ``--only a,b``."""
    return [part.strip() for value in values for part in value.split(",") if part.strip()]


def _dry_run(args: argparse.Namespace, config: Config) -> int:
    resolve_checks(config, ModuleRegistry.default(), source=str(args.config))
    plan = plan_checks(
        config,
        only=_split(args.only),
        skip=_split(args.skip),
        modules=_split(args.module),
        tags=_split(args.tag),
    )
    for planned in plan:
        check = planned.check
        state = "run " if planned.will_run else "skip"
        note = f" - {planned.skip_reason}" if planned.skip_reason else ""
        when = " (has when)" if check.when and planned.will_run else ""
        print(f"  {state}  {check.name} [{check.module}]{when}{note}")
    will_run = sum(1 for planned in plan if planned.will_run)
    print(f"\n{will_run} of {len(plan)} selected checks would run (dry run, nothing executed)")
    return EXIT_OK


def _validate(args: argparse.Namespace) -> int:
    path = find_config(args.config)
    config = load_config(path, env=merged_env(os.environ, args.env_file))
    resolve_checks(config, ModuleRegistry.default(), source=str(path))
    enabled = sum(1 for check in config.checks if check.enabled)
    print(f"{path}: OK ({len(config.checks)} checks, {enabled} enabled)")
    return EXIT_OK


def _list(args: argparse.Namespace) -> int:
    config = load_config(find_config(args.config), env=merged_env(os.environ, args.env_file))
    if args.json:
        data = [
            {
                "name": check.name,
                "module": check.module,
                "enabled": check.enabled and config.module_enabled(check.module),
                "required": check.required,
                "tags": list(check.tags),
                "description": check.description,
            }
            for check in config.checks
        ]
        print(json.dumps(data, indent=2))
        return EXIT_OK
    rows = [("NAME", "MODULE", "ENABLED", "REQUIRED", "TAGS", "DESCRIPTION")]
    for check in config.checks:
        enabled = check.enabled and config.module_enabled(check.module)
        rows.append(
            (
                check.name,
                check.module,
                "yes" if enabled else "no",
                "yes" if check.required else "no",
                ",".join(check.tags) or "-",
                check.description or "",
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(5)]
    for row in rows:
        cells = [cell.ljust(width) for cell, width in zip(row[:5], widths, strict=True)]
        print("  ".join([*cells, row[5]]).rstrip())
    return EXIT_OK


def _modules(args: argparse.Namespace) -> int:
    registry = ModuleRegistry.default()
    if args.json:
        classes = {name: type(registry.get(name)) for name in registry.names()}
        data = [
            {"name": name, "summary": cls.summary(), "class": f"{cls.__module__}.{cls.__name__}"}
            for name, cls in classes.items()
        ]
        print(json.dumps(data, indent=2))
        return EXIT_OK
    width = max(len(name) for name in registry.names())
    for name in registry.names():
        module = registry.get(name)
        print(f"{name.ljust(width)}  {type(module).summary()}".rstrip())
    return EXIT_OK


def _show(args: argparse.Namespace) -> int:
    path = find_config(args.config)
    config = load_config(path, env=merged_env(os.environ, args.env_file))
    resolved = resolve_checks(config, ModuleRegistry.default(), source=str(path))
    if args.name not in resolved:
        close = difflib.get_close_matches(args.name, resolved, n=1)
        hint = f"; did you mean '{close[0]}'?" if close else ""
        print(f"error: no check named '{args.name}'{hint}", file=sys.stderr)
        return EXIT_USAGE_ERROR
    item = resolved[args.name]
    check = item.check
    data = {
        "name": check.name,
        "module": check.module,
        "enabled": check.enabled and config.module_enabled(check.module),
        "required": check.required,
        "description": check.description,
        "tags": list(check.tags),
        "when": check.when.model_dump(mode="json", exclude_none=True) if check.when else None,
        "params": item.params.model_dump(mode="json"),
    }
    print(yaml.safe_dump(data, sort_keys=False, allow_unicode=True).rstrip())
    return EXIT_OK


def _diff(args: argparse.Namespace) -> int:
    changes = diff_statuses(load_statuses(args.before), load_statuses(args.after))
    sys.stdout.write(render_diff(changes))
    if args.fail_on_regression and any(change.kind == "broken" for change in changes):
        return EXIT_CHECKS_FAILED
    return EXIT_OK


def _schema(args: argparse.Namespace) -> int:
    text = json.dumps(build_json_schema(), indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        sys.stdout.write(text)
    return EXIT_OK


def _init(args: argparse.Namespace) -> int:
    if args.path.exists() and not args.force:
        print(f"error: {args.path} already exists (use --force to overwrite)", file=sys.stderr)
        return EXIT_USAGE_ERROR
    args.path.parent.mkdir(parents=True, exist_ok=True)
    args.path.write_text(
        starter_config(connection_type=args.connection, table=args.table), encoding="utf-8"
    )
    print(f"wrote {args.path}; edit it, then run: modular-data-ci validate -c {args.path}")
    return EXIT_OK


def find_config(explicit: Path | None, cwd: Path | None = None) -> Path:
    """Explicit path, then ``$MDCI_CONFIG``, then the first default name that exists."""
    if explicit is not None:
        return explicit
    if env_path := os.environ.get(CONFIG_ENV_VAR):
        return Path(env_path)
    base = cwd or Path.cwd()
    for name in DEFAULT_CONFIG_NAMES:
        if (base / name).is_file():
            return Path(name)
    raise ConfigError(
        DEFAULT_CONFIG_NAMES[0],
        [f"file not found (also looked for {', '.join(DEFAULT_CONFIG_NAMES[1:])}; use --config)"],
    )


def _command(name: str) -> Callable[[argparse.Namespace], int]:
    """Handler for a sub-command, looked up at call time so tests can patch handlers."""
    handlers: dict[str, Callable[[argparse.Namespace], int]] = {
        "run": _run,
        "validate": _validate,
        "list": _list,
        "modules": _modules,
        "init": _init,
        "show": _show,
        "diff": _diff,
        "schema": _schema,
    }
    return handlers[name]
