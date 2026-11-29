"""JSON Schema for the configuration file, for editor completion and validation.

Each check is described per module: the common keys plus that module's params,
selected by ``module``. Plugins installed in the environment are included.
"""

from __future__ import annotations

from typing import Any

from modular_data_ci.config.models import CheckConfig, Config
from modular_data_ci.registry import ModuleRegistry

SCHEMA_URL = "https://json-schema.org/draft/2020-12/schema"


def _common_check_properties() -> tuple[dict[str, Any], dict[str, Any]]:
    schema = CheckConfig.model_json_schema(ref_template="#/$defs/{model}")
    return schema.get("properties", {}), schema.get("$defs", {})


def build_json_schema(registry: ModuleRegistry | None = None) -> dict[str, Any]:
    registry = registry or ModuleRegistry.default()
    root = Config.model_json_schema(ref_template="#/$defs/{model}")
    defs: dict[str, Any] = dict(root.pop("$defs", {}))
    common, common_defs = _common_check_properties()
    defs.update(common_defs)

    variants = []
    for name in registry.names():
        module = registry.get(name)
        params = type(module).params_model.model_json_schema(ref_template="#/$defs/{model}")
        defs.update(params.pop("$defs", {}))
        properties = {**common, **params.get("properties", {})}
        properties["module"] = {"const": name, "description": type(module).summary()}
        variants.append(
            {
                "title": f"{name} check",
                "type": "object",
                "properties": properties,
                "required": sorted({"name", "module", *params.get("required", [])}),
                "additionalProperties": False,
                "if": {"properties": {"module": {"const": name}}},
            }
        )
    defs.pop("CheckConfig", None)
    root["properties"]["checks"] = {
        "type": "array",
        "minItems": 1,
        "items": {
            "type": "object",
            "required": ["name", "module"],
            "properties": {"module": {"enum": registry.names()}},
            "allOf": [{"if": variant.pop("if"), "then": variant} for variant in variants],
        },
    }
    return {"$schema": SCHEMA_URL, "title": "Modular Data CI configuration", **root, "$defs": defs}
