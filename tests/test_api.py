import duckdb
import pytest

import modular_data_ci
from modular_data_ci import CheckStatus, run_checks
from modular_data_ci.errors import ConfigError

YAML = """
connection: {type: duckdb, path: "${DB}"}
checks:
  - {name: a, module: row_count, table: t, min: 3, tags: [fast]}
  - {name: b, module: row_count, table: t, max: 1}
"""


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "x.duckdb"
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE t AS SELECT * FROM range(3)")
    return str(path)


def test_run_from_yaml_text(db):
    report = run_checks(YAML, env={"DB": db})
    assert [r.status for r in report.results] == [CheckStatus.SUCCESS, CheckStatus.FAILURE]
    assert not report.passed


def test_run_from_path_with_tags(db, tmp_path):
    path = tmp_path / "c.yml"
    path.write_text(YAML)
    report = run_checks(path, env={"DB": db}, tags=["fast"])
    assert report.passed
    assert report.config_path == str(path)


def test_invalid_config_raises():
    with pytest.raises(ConfigError):
        run_checks("checks: []\nconnection: {type: duckdb}\n", env={})


def test_public_names():
    assert set(modular_data_ci.__all__) >= {"run_checks", "RunReport", "__version__"}
