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
