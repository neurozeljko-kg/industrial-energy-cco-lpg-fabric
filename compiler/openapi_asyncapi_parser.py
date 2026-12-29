"""Parsers for OpenAPI 3.1 REST specs and AsyncAPI 3.0 event specifications."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import yaml


def _json_type_to_xsd(prop_schema: Dict[str, Any]) -> str:
    raw_type = prop_schema.get("type", "string")
    if isinstance(raw_type, list):
        non_null = [t for t in raw_type if t != "null"]
        raw_type = non_null[0] if non_null else "string"
    fmt = prop_schema.get("format")
    if fmt == "date-time":
        return "xsd:dateTime"
    if fmt == "date":
        return "xsd:date"
    mapping = {
        "string": "xsd:string",
        "integer": "xsd:integer",
        "number": "xsd:decimal",
        "boolean": "xsd:boolean",
    }
    return mapping.get(raw_type, "xsd:string")


def _extract_schemas(schemas: Dict[str, Any], spec_type: str) -> List[Dict[str, Any]]:
    entities: List[Dict[str, Any]] = []
    for name, schema in schemas.items():
        if not isinstance(schema, dict) or schema.get("type") != "object":
            continue
        required_set = set(schema.get("required", []))
        props: List[Dict[str, Any]] = []
        for prop_name, prop_def in schema.get("properties", {}).items():
            if not isinstance(prop_def, dict):
                continue
            item: Dict[str, Any] = {
                "name": prop_name,
                "datatype": _json_type_to_xsd(prop_def),
                "source_type": str(prop_def.get("type", "string")),
                "required": prop_name in required_set,
            }
            if "pattern" in prop_def:
                item["pattern"] = prop_def["pattern"]
            if "minimum" in prop_def:
                item["minimum"] = prop_def["minimum"]
            if "maximum" in prop_def:
                item["maximum"] = prop_def["maximum"]
            if "enum" in prop_def:
                item["enum"] = list(prop_def["enum"])
            props.append(item)

        entities.append(
            {
                "name": name,
                "source_spec": spec_type,
                "keys": [],
                "properties": props,
                "relations": [],
            }
        )
    return entities


def parse_openapi(path: Path) -> Dict[str, Any]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    schemas = doc.get("components", {}).get("schemas", {})
    paths_summary: List[str] = []
    for route, methods in doc.get("paths", {}).items():
        for method in methods:
            if method.lower() in {"get", "post", "put", "patch", "delete"}:
                paths_summary.append(f"{method.upper()} {route}")
    return {
        "spec_type": "openapi_3_1",
        "source_file": path.name,
        "version": doc.get("info", {}).get("version", ""),
        "endpoints": paths_summary,
        "entities": _extract_schemas(schemas, "openapi_3_1"),
    }


def parse_asyncapi(path: Path) -> Dict[str, Any]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    schemas = doc.get("components", {}).get("schemas", {})
    channels = [
        {"name": ch_name, "address": ch_def.get("address", "")}
        for ch_name, ch_def in doc.get("channels", {}).items()
    ]
    messages = list(doc.get("components", {}).get("messages", {}).keys())
    return {
        "spec_type": "asyncapi_3_0",
        "source_file": path.name,
        "version": doc.get("info", {}).get("version", ""),
        "channels": channels,
        "messages": messages,
        "entities": _extract_schemas(schemas, "asyncapi_3_0"),
    }


if __name__ == "__main__":
    specs_dir = Path(__file__).resolve().parent / "specs"
    if len(sys.argv) > 1:
        p = Path(sys.argv[1])
        out = parse_asyncapi(p) if "asyncapi" in p.name else parse_openapi(p)
    else:
        out = {
            "openapi": parse_openapi(specs_dir / "erp_inventory_openapi.yaml"),
            "asyncapi": parse_asyncapi(specs_dir / "scada_telemetry_asyncapi.yaml"),
        }
    print(json.dumps(out, indent=2))