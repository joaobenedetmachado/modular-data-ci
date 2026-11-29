import json

from modular_data_ci.cli import main


def report(path, **statuses):
    path.write_text(
        json.dumps({"results": [{"name": n, "status": s} for n, s in statuses.items()]})
    )
    return str(path)


def test_diff_command(tmp_path, capsys):
    before = report(tmp_path / "a.json", x="success", y="failure")
    after = report(tmp_path / "b.json", x="failure", y="success")
    assert main(["diff", before, after]) == 0
    out = capsys.readouterr().out
    assert "broken" in out
    assert "fixed" in out
    assert main(["diff", before, after, "--fail-on-regression"]) == 1
    assert main(["diff", after, before, "--fail-on-regression"]) == 1
    assert main(["diff", before, before, "--fail-on-regression"]) == 0
