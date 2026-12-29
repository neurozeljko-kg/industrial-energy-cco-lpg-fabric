"""Parser for OData v4 $metadata EDMX XML specifications."""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List

EDM_NS = "http://docs.oasis-open.org/odata/ns/edm"
NS = {"edm": EDM_NS}

EDM_TO_XSD = {
    "Edm.String": "xsd:string",
    "Edm.Int32": "xsd:integer",
    "Edm.Int64": "xsd:integer",
    "Edm.Decimal": "xsd:decimal",
    "Edm.Double": "xsd:double",
    "Edm.Boolean": "xsd:boolean",
    "Edm.DateTimeOffset": "xsd:dateTime",
    "Edm.Date": "xsd:date",
}


def _strip_collection(edm_type: str) -> tuple[str, bool]:
    if edm_type.startswith("Collection(") and edm_type.endswith(")"):
        return edm_type[len("Collection(") : -1], True
    return edm_type, False


def _local_name(qualified: str) -> str:
    return qualified.split(".")[-1]


def parse_odata_metadata(path: Path) -> Dict[str, Any]:
    tree = ET.parse(path)
    root = tree.getroot()
    entities: List[Dict[str, Any]] = []
    entity_sets: Dict[str, str] = {}

    for schema in root.findall(".//edm:Schema", NS):
        namespace = schema.attrib.get("Namespace", "")
        for eset in schema.findall(".//edm:EntitySet", NS):
            entity_sets[eset.attrib["Name"]] = _local_name(eset.attrib["EntityType"])

        for etype in schema.findall("edm:EntityType", NS):
            name = etype.attrib["Name"]
            keys = [
                pref.attrib["Name"]
                for pref in etype.findall("edm:Key/edm:PropertyRef", NS)
            ]
            props: List[Dict[str, Any]] = []
            for prop in etype.findall("edm:Property", NS):
                raw_type = prop.attrib.get("Type", "Edm.String")
                nullable = prop.attrib.get("Nullable", "true").lower() != "false"
                entry: Dict[str, Any] = {
                    "name": prop.attrib["Name"],
                    "datatype": EDM_TO_XSD.get(raw_type, "xsd:string"),
                    "source_type": raw_type,
                    "required": (not nullable) or (prop.attrib["Name"] in keys),
                }
                if "MaxLength" in prop.attrib:
                    entry["max_length"] = int(prop.attrib["MaxLength"])
                props.append(entry)

            relations: List[Dict[str, Any]] = []
            for nav in etype.findall("edm:NavigationProperty", NS):
                target_raw, is_many = _strip_collection(nav.attrib["Type"])
                nullable = nav.attrib.get("Nullable", "true").lower() != "false"
                relations.append(
                    {
                        "name": nav.attrib["Name"],
                        "source": name,
                        "target": _local_name(target_raw),
                        "multiplicity": "0..*" if is_many else ("0..1" if nullable else "1"),
                        "spec": "odata_v4",
                    }
                )

            entities.append(
                {
                    "name": name,
                    "namespace": namespace,
                    "source_spec": "odata_v4",
                    "keys": keys,
                    "properties": props,
                    "relations": relations,
                }
            )

    return {
        "spec_type": "odata_v4",
        "source_file": str(path.name),
        "entity_sets": entity_sets,
        "entities": entities,
    }


if __name__ == "__main__":
    default_path = Path(__file__).resolve().parent / "specs" / "sap_asset_odata_metadata.xml"
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else default_path
    print(json.dumps(parse_odata_metadata(target), indent=2))