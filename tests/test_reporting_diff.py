import json

import pytest

from modular_data_ci.errors import ConfigError
from modular_data_ci.reporting.diff import diff_statuses, load_statuses, render_diff


def test_diff_kinds():
    changes = diff_statuses(
        {"a": "success", "b": "failure", "c": "error", "d": "success", "e": "skipped"},
        {"a": "failure", "b": "success", "c": "failure", "e": "skipped", "f": "success"},
    )
    assert [(c.name, c.kind) for c in changes] == [
        ("a", "broken"),
        ("b", "fixed"),
        ("c", "changed"),
        ("d", "removed"),
        ("f", "added"),
    ]
    assert "broken   a  success -> failure" in render_diff(changes)
    assert render_diff([]) == "no status changes\n"


def test_load_statuses(tmp_path):
    good = tmp_path / "r.json"
    good.write_text(json.dumps({"results": [{"name": "a", "status": "success"}]}))
    assert load_statuses(good) == {"a": "success"}
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    with pytest.raises(ConfigError, match="not a modular-data-ci JSON report"):
        load_statuses(bad)
