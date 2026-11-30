"""Python API: run checks from code (notebooks, Airflow tasks, pytest).

from modular_data_ci import run_checks

report = run_checks("modular-data-ci.yml", tags=["nightly"])
if not report.passed:
    raise RuntimeError(report.summary)
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path

from modular_data_ci.config import Config, load_config, parse_config
from modular_data_ci.engine import Engine
from modular_data_ci.results import RunReport


def run_checks(
    config: str | Path | Config,
    *,
    env: Mapping[str, str] | None = None,
    only: Iterable[str] = (),
    skip: Iterable[str] = (),
    modules: Iterable[str] = (),
    tags: Iterable[str] = (),
    fail_fast: bool = False,
) -> RunReport:
    """Load ``config`` (a path, YAML text or a :class:`Config`) and run it.

    Raises :class:`~modular_data_ci.errors.ConfigError` for invalid configuration;
    data problems are reported in the returned :class:`RunReport`, not raised.
    """
    config_path: str | None = None
    if isinstance(config, Config):
        loaded = config
    elif isinstance(config, Path) or (isinstance(config, str) and "\n" not in config):
        config_path = str(config)
        loaded = load_config(config, env=env)
    else:
        loaded = parse_config(config, env=env)
    return Engine(env=env).run(
        loaded,
        only=only,
        skip=skip,
        modules=modules,
        tags=tags,
        config_path=config_path,
        fail_fast=fail_fast,
    )
