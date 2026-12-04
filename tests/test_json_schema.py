import json

from modular_data_ci.config.json_schema import build_json_schema


def test_schema_covers_every_module():
    schema = build_json_schema()
    items = schema["properties"]["checks"]["items"]
    assert "freshness" in items["properties"]["module"]["enum"]
    freshness = next(
        rule["then"]
        for rule in items["allOf"]
        if rule["if"]["properties"]["module"]["const"] == "freshness"
    )
    assert {"table", "timestamp_column", "max_age"} <= set(freshness["required"])
    assert "tags" in freshness["properties"]
    assert freshness["additionalProperties"] is False


def test_schema_is_json_serializable_and_refs_resolve():
    schema = build_json_schema()
    text = json.dumps(schema)
    for ref in {part.split('"')[0] for part in text.split('"$ref": "#/$defs/')[1:]}:
        assert ref in schema["$defs"], ref


def test_example_configs_validate_against_schema():
    from pathlib import Path

    import jsonschema
    import yaml

    schema = build_json_schema()
    root = Path(__file__).parent.parent / "examples"
    for path in [root / "modular-data-ci.yml", root / "csv" / "modular-data-ci.yml"]:
        jsonschema.validate(yaml.safe_load(path.read_text()), schema)


def test_schema_rejects_unknown_module_key():
    import jsonschema
    import pytest

    config = {
        "connection": {"type": "duckdb"},
        "checks": [{"name": "a", "module": "row_count", "table": "t", "min": 1, "mn": 2}],
    }
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(config, build_json_schema())


def test_typed_fields_accept_env_references():
    import jsonschema

    config = {
        "connection": {"type": "duckdb", "read_only": "${RO:-false}"},
        "checks": [{"name": "a", "module": "row_count", "table": "t", "min": "${MIN}"}],
    }
    jsonschema.validate(config, build_json_schema())


def test_schema_accepts_include():
    import jsonschema

    config = {
        "connection": {"type": "duckdb"},
        "include": ["checks/*.yml"],
        "checks": [{"name": "a", "module": "row_count", "table": "t", "min": 1}],
    }
    jsonschema.validate(config, build_json_schema())
