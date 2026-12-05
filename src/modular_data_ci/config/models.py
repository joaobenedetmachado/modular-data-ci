"""Top-level configuration schema.

The config layer validates the *shape* of the file (connection, check names,
flags, execution conditions). Module-specific settings are kept as
``CheckConfig.params`` and validated by the module's own ``params_model``, so new
modules never require changes here.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from modular_data_ci.config.when import WhenConfig

CHECK_NAME_PATTERN = r"^[A-Za-z0-9_][A-Za-z0-9_.\-]*$"
TAG_PATTERN = r"^[A-Za-z0-9_][A-Za-z0-9_.\-]*$"


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DuckDBConnection(_StrictModel):
    type: Literal["duckdb"]
    path: str = ":memory:"
    read_only: bool = False
    setup: tuple[str, ...] = ()
    """SQL statements run once after connecting (INSTALL/LOAD, ATTACH, CREATE VIEW...)."""
    files: dict[str, str] = Field(default_factory=dict)
    """Views over data files: ``{orders: data/orders.parquet}``. CSV, Parquet and JSON."""

    @field_validator("files")
    @classmethod
    def _view_names(cls, value: dict[str, str]) -> dict[str, str]:
        for name in value:
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
                raise ValueError(f"invalid view name {name!r}")
        return value


class SQLAlchemyConnection(_StrictModel):
    type: Literal["sqlalchemy"]
    url: str = Field(min_length=1)
    connect_args: dict[str, Any] = Field(default_factory=dict)
    """Passed to the DBAPI driver, e.g. ``{options: "-c statement_timeout=30000"}``."""


ConnectionConfig = Annotated[
    DuckDBConnection | SQLAlchemyConnection,
    Field(discriminator="type"),
]


class ModuleSettings(_StrictModel):
    enabled: bool = True
    """When False, every check using this module is skipped."""


class CheckConfig(BaseModel):
    """One configured check.

    Common keys are declared below. Every other key belongs to the module and is
    exposed through :attr:`params`.
    """

    model_config = ConfigDict(extra="allow", frozen=True)

    name: str = Field(pattern=CHECK_NAME_PATTERN, max_length=128)
    module: str = Field(min_length=1)
    enabled: bool = True
    required: bool = True
    """When False, a failure is reported but does not fail the run."""
    description: str | None = None
    tags: tuple[str, ...] = ()
    """Free-form labels used to select checks, e.g. ``--tag nightly``."""
    when: WhenConfig | None = None

    @field_validator("tags", mode="before", json_schema_input_type=str | list[str])
    @classmethod
    def _tags(cls, value: Any) -> Any:
        value = [value] if isinstance(value, str) else value
        for tag in value or ():
            if not isinstance(tag, str) or not re.match(TAG_PATTERN, tag):
                raise ValueError(f"invalid tag {tag!r}; use letters, digits, '_', '-' and '.'")
        return value

    @property
    def params(self) -> dict[str, Any]:
        return dict(self.model_extra or {})


class CheckDefaults(_StrictModel):
    """Values applied to every check that does not set them itself."""

    enabled: bool | None = None
    required: bool | None = None
    tags: tuple[str, ...] | None = None


class Config(_StrictModel):
    version: Literal[1] = 1
    connection: ConnectionConfig
    defaults: CheckDefaults = Field(default_factory=CheckDefaults)
    modules: dict[str, ModuleSettings] = Field(default_factory=dict)
    checks: list[CheckConfig] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _apply_defaults(cls, data: Any) -> Any:
        if not isinstance(data, dict) or not isinstance(data.get("defaults"), dict):
            return data
        defaults = {k: v for k, v in data["defaults"].items() if k in CheckDefaults.model_fields}
        checks = data.get("checks")
        if not isinstance(checks, list):
            return data
        merged = [{**defaults, **check} if isinstance(check, dict) else check for check in checks]
        return {**data, "checks": merged}

    @field_validator("checks")
    @classmethod
    def _unique_names(cls, checks: list[CheckConfig]) -> list[CheckConfig]:
        duplicates = sorted(name for name, n in Counter(c.name for c in checks).items() if n > 1)
        if duplicates:
            raise ValueError(f"check names must be unique; duplicated: {', '.join(duplicates)}")
        return checks

    @model_validator(mode="after")
    def _dependencies_declared_earlier(self) -> Config:
        position = {check.name: index for index, check in enumerate(self.checks)}
        problems = []
        for index, check in enumerate(self.checks):
            for dependency in (check.when.depends_on or ()) if check.when else ():
                if dependency == check.name:
                    problems.append(f"check '{check.name}' cannot depend on itself")
                elif dependency not in position:
                    problems.append(f"check '{check.name}' depends on unknown check '{dependency}'")
                elif position[dependency] > index:
                    problems.append(
                        f"check '{check.name}' depends on '{dependency}', which is declared "
                        f"later; move '{dependency}' above '{check.name}'"
                    )
        if problems:
            raise ValueError("; ".join(problems))
        return self

    @model_validator(mode="after")
    def _module_settings_are_used(self) -> Config:
        used = {check.module for check in self.checks}
        unused = sorted(set(self.modules) - used)
        if unused:
            raise ValueError(
                f"'modules' lists {', '.join(unused)}, but no check uses "
                f"{'it' if len(unused) == 1 else 'them'} (typo?)"
            )
        return self

    def module_enabled(self, module: str) -> bool:
        settings = self.modules.get(module)
        return settings is None or settings.enabled

    def get_check(self, name: str) -> CheckConfig:
        for check in self.checks:
            if check.name == name:
                return check
        raise KeyError(name)
