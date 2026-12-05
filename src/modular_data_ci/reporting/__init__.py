"""Reporting layer: turn a :class:`RunReport` into terminal output and files."""

from modular_data_ci.reporting.diff import diff_statuses, load_statuses, render_diff
from modular_data_ci.reporting.github import (
    append_step_summary,
    in_github_actions,
    render_annotations,
    render_markdown,
)
from modular_data_ci.reporting.json_report import render_json, write_json
from modular_data_ci.reporting.junit import render_junit, write_junit
from modular_data_ci.reporting.terminal import render_terminal, use_color

__all__ = [
    "append_step_summary",
    "diff_statuses",
    "in_github_actions",
    "load_statuses",
    "render_annotations",
    "render_diff",
    "render_json",
    "render_junit",
    "render_markdown",
    "render_terminal",
    "use_color",
    "write_json",
    "write_junit",
]
