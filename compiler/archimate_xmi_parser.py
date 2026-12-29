"""Parser for ArchiMate 3.0 / SysML / UML XML architecture models."""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List

AM_NS = "http://www.opengroup.org/xsd/archimate/3.0/"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
NS = {"am": AM_NS}


def parse_archimate_xmi(path: Path) -> Dict[str, Any]:
    tree = ET.parse(path)
    root = tree.getroot()
    id_to_name: Dict[str, str] = {}
    entities: List[Dict[str, Any]] = []

    for elem in root.findall(".//am:elements/am:element", NS):
        eid = elem.attrib["identifier"]
        name_node = elem.find("am:name", NS)
        doc_node = elem.find("am:documentation", NS)
        name = name_node.text.strip() if name_node is not None and name_node.text else eid
        doc = doc_node.text.strip() if doc_node is not None and doc_node.text else ""
        id_to_name[eid] = name
        entities.append(
            {
                "id": eid,
                "name": name,
                "layer": elem.attrib.get("layer", ""),
                "archimate_type": elem.attrib.get("type", ""),
                "stereotype": elem.attrib.get("stereotype", name),
                "description": doc,
                "source_spec": "archimate_xmi",
                "keys": [],
                "properties": [],
                "relations": [],
            }
        )

    relationships: List[Dict[str, Any]] = []
    for rel in root.findall(".//am:relationships/am:relationship", NS):
        src = id_to_name.get(rel.attrib["source"], rel.attrib["source"])
        tgt = id_to_name.get(rel.attrib["target"], rel.attrib["target"])
        name_node = rel.find("am:name", NS)
        rel_name = name_node.text.strip() if name_node is not None and name_node.text else rel.attrib["identifier"]
        relationships.append(
            {
                "id": rel.attrib["identifier"],
                "name": rel_name,
                "archimate_type": rel.attrib.get("type", "Association"),
                "source": src,
                "target": tgt,
                "semantic_property": rel.attrib.get("semanticProperty", ""),
                "spec": "archimate_xmi",
            }
        )

    return {
        "spec_type": "archimate_xmi",
        "source_file": path.name,
        "entities": entities,
        "relationships": relationships,
    }


if __name__ == "__main__":
    default_path = Path(__file__).resolve().parent / "specs" / "plant_archimate_sysml.xml"
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else default_path
    print(json.dumps(parse_archimate_xmi(target), indent=2))