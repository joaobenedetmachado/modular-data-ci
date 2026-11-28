import yaml

from modular_data_ci.cli import main

CONFIG = """
connection: {type: duckdb}
checks:
  - name: fresh
    module: freshness
    table: t
    timestamp_column: ts
    max_age: 2h
    tags: nightly
"""


def test_show_prints_validated_params(tmp_path, capsys):
    cfg = tmp_path / "c.yml"
    cfg.write_text(CONFIG)
    assert main(["show", "-c", str(cfg), "fresh"]) == 0
    data = yaml.safe_load(capsys.readouterr().out)
    assert data["params"]["max_age"] == "PT2H"
    assert data["params"]["where"] is None
    assert data["tags"] == ["nightly"]


def test_show_unknown_check_suggests(tmp_path, capsys):
    cfg = tmp_path / "c.yml"
    cfg.write_text(CONFIG)
    assert main(["show", "-c", str(cfg), "frsh"]) == 2
    assert "did you mean 'fresh'" in capsys.readouterr().err
