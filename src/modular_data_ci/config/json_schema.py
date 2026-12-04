"""JSON Schema for the configuration file, for editor completion and validation.

Each check is described per module: the common keys plus that module's params,
selected by ``module``. Plugins installed in the environment are included.
"""

from __future__ import annotations

from typing import Any

from modular_data_ci.config.models import CheckConfig, Config
from modular_data_ci.registry import ModuleRegistry

SCHEMA_URL = "https://json-schema.org/draft/2020-12/schema"
ENV_REFERENCE = {"type": "string", "pattern": r"\$\{[A-Za-z_][A-Za-z0-9_]*(:-[^}]*)?\}"}
_NON_STRING = {"boolean", "integer", "number"}
CONDITION_SHORTHAND = {
    "type": "string",
    "pattern": r"^\s*(==|!=|>=|<=|>|<)\s*[-+]?\d",
    "description": "Shorthand condition, e.g. '> 0' or '== 100'",
}


def _allow_env_references(node: Any) -> Any:
    """Typed values may be written as ``${VAR}`` and converted after interpolation."""
    if isinstance(node, list):
        return [_allow_env_references(item) for item in node]
    if not isinstance(node, dict):
        return node
    if node.get("$ref") == "#/$defs/Condition":  # shorthand: "> 0"
        return {"anyOf": [node, CONDITION_SHORTHAND]}
    node = {key: _allow_env_references(value) for key, value in node.items()}
    kind = node.get("type")
    if isinstance(kind, str) and kind in _NON_STRING:
        keep = {k: node.pop(k) for k in ("title", "description", "default") if k in node}
        return {**keep, "anyOf": [node, ENV_REFERENCE]}
    return node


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
    root["properties"]["include"] = {
        "description": "Files (globs allowed) whose 'checks' are appended to this file's",
        "anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}],
    }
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
    schema = {
        **root,
        "$schema": SCHEMA_URL,
        "title": "Modular Data CI configuration",
        "$defs": defs,
    }
    result: dict[str, Any] = _allow_env_references(schema)
    return result
