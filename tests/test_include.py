import pytest

from modular_data_ci.config import load_config, parse_config
from modular_data_ci.errors import ConfigError

ROW = "  - {{name: {0}, module: row_count, table: t, min: 1}}\n"


def test_include_appends_checks_in_order(tmp_path):
    (tmp_path / "checks").mkdir()
    (tmp_path / "checks" / "b.yml").write_text("checks:\n" + ROW.format("b"))
    (tmp_path / "checks" / "a.yml").write_text("checks:\n" + ROW.format("a1") + ROW.format("a2"))
    (tmp_path / "extra.yml").write_text("checks:\n" + ROW.format("z"))
    main = tmp_path / "main.yml"
    main.write_text(
        "connection: {type: duckdb}\ninclude: [checks/*.yml, extra.yml]\nchecks:\n"
        + ROW.format("main")
    )
    config = load_config(main, env={})
    assert [c.name for c in config.checks] == ["main", "a1", "a2", "b", "z"]


def test_include_errors(tmp_path):
    (tmp_path / "bad.yml").write_text("connection: {type: duckdb}\nchecks: []\n")
    main = tmp_path / "main.yml"
    main.write_text("connection: {type: duckdb}\ninclude: [bad.yml, nothing/*.yml]\n")
    with pytest.raises(ConfigError) as exc:
        load_config(main, env={})
    assert "may only contain 'checks' (found connection)" in str(exc.value)
    assert "no file matches 'nothing/*.yml'" in str(exc.value)


def test_include_needs_a_file():
    with pytest.raises(ConfigError, match="only works when loading a file"):
        parse_config("include: x.yml\n", env={})
