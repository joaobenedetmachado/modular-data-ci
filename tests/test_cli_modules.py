from modular_data_ci.cli import main


def test_modules_lists_builtins(capsys):
    assert main(["modules"]) == 0
    out = capsys.readouterr().out
    for name in ("aggregation", "custom_sql", "freshness", "schema"):
        assert name in out
    assert "Freshness module" in out


def test_modules_json(capsys):
    import json

    assert main(["modules", "--json"]) == 0
    data = {item["name"]: item for item in json.loads(capsys.readouterr().out)}
    assert data["row_count"]["class"] == "modular_data_ci.modules.row_count.RowCountModule"
