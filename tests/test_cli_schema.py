import json

from modular_data_ci.cli import main


def test_schema_to_stdout_and_file(tmp_path, capsys):
    assert main(["schema"]) == 0
    assert json.loads(capsys.readouterr().out)["title"] == "Modular Data CI configuration"
    assert main(["schema", "-o", str(tmp_path / "s" / "schema.json")]) == 0
    assert (tmp_path / "s" / "schema.json").exists()
