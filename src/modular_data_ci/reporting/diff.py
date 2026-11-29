"""Compare two JSON reports: which checks changed status between runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from modular_data_ci.errors import ConfigError


@dataclass(frozen=True)
class StatusChange:
    name: str
    before: str | None
    """None when the check is new."""
    after: str | None
    """None when the check was removed."""

    @property
    def kind(self) -> str:
        if self.before is None:
            return "added"
        if self.after is None:
            return "removed"
        if self.after == "success":
            return "fixed"
        if self.before == "success":
            return "broken"
        return "changed"


def load_statuses(path: str | Path) -> dict[str, str]:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {result["name"]: result["status"] for result in data["results"]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ConfigError(str(path), [f"not a modular-data-ci JSON report ({exc})"]) from None


def diff_statuses(before: dict[str, str], after: dict[str, str]) -> list[StatusChange]:
    names = list(before) + [name for name in after if name not in before]
    return [
        StatusChange(name, before.get(name), after.get(name))
        for name in names
        if before.get(name) != after.get(name)
    ]


def render_diff(changes: list[StatusChange]) -> str:
    if not changes:
        return "no status changes\n"
    width = max(len(change.name) for change in changes)
    lines = [
        f"  {change.kind:<8} {change.name.ljust(width)}  "
        f"{change.before or '-'} -> {change.after or '-'}"
        for change in changes
    ]
    return "\n".join(lines) + "\n"
