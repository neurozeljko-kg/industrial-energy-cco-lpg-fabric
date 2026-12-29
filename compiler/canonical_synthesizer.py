"""Multi-Spec Canonical Synthesizer:
OData v4 + OpenAPI 3.1 + AsyncAPI 3.0 + ArchiMate/SysML XML
  -> OWL/TTL + JSON-LD @context + SHACL + Neo4j LPG/n10s DDL + Gremlin schema map + mapping reports.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rdflib import BNode, Graph, Literal, Namespace, OWL, RDF, RDFS, URIRef, XSD
from rdflib.collection import Collection

from compiler.archimate_xmi_parser import parse_archimate_xmi
from compiler.odata_parser import parse_odata_metadata
from compiler.openapi_asyncapi_parser import parse_asyncapi, parse_openapi

ROOT = Path(__file__).resolve().parent.parent
SPECS_DIR = ROOT / "compiler" / "specs"
OUT_DIR = ROOT / "compiler" / "generated"
REPORTS_DIR = ROOT / "reports"

SYN_NS_STR = "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/synthesized#"
IND_NS_STR = "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#"
ESG_NS_STR = "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#"
IOF_NS_STR = "https://spec.industrialontologies.org/ontology/core/Core/"
SOSA_NS_STR = "http://www.w3.org/ns/sosa/"
SH_NS_STR = "http://www.w3.org/ns/shacl#"

SYN = Namespace(SYN_NS_STR)
IND = Namespace(IND_NS_STR)
ESG = Namespace(ESG_NS_STR)
IOF = Namespace(IOF_NS_STR)
SOSA = Namespace(SOSA_NS_STR)
SH = Namespace(SH_NS_STR)

ENTITY_TO_CORE: Dict[str, URIRef] = {
    "FacilityPlant": IND.FacilitySite,
    "FacilitySite": IND.FacilitySite,
    "ProductionLine": IND.ProductionLine,
    "WorkCell": IND.WorkCell,
    "EquipmentAsset": IND.IndustrialEquipment,
    "ComponentPart": IOF.MaterialArtifact,
    "BillOfMaterialLine": IND.BOMLineItem,
    "MaintenanceOrder": IND.MaintenanceWorkOrder,
    "SupplierProfile": ESG.SupplierEntity,
    "SensorDevice": SOSA.Sensor,
    "TelemetryObservation": SOSA.Observation,
    "CausalFaultEvent": IND.FaultEvent,
    "SafetyInspectionProcess": IND.SafetyInspectionProcess,
    "GeoHazardZone": ESG.GeoHazardZone,
}

XSD_MAP = {
    "xsd:string": XSD.string,
    "xsd:integer": XSD.integer,
    "xsd:decimal": XSD.decimal,
    "xsd:double": XSD.double,
    "xsd:boolean": XSD.boolean,
    "xsd:dateTime": XSD.dateTime,
    "xsd:date": XSD.date,
}

GREMLIN_TYPE_MAP = {
    "xsd:string": "String",
    "xsd:integer": "Integer",
    "xsd:decimal": "Double",
    "xsd:double": "Double",
    "xsd:boolean": "Boolean",
    "xsd:dateTime": "Date",
    "xsd:date": "Date",
}


def _to_upper_snake(name: str) -> str:
    s1 = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s1).upper()


def _merge_property(bucket: Dict[str, Dict[str, Any]], prop: Dict[str, Any], spec_name: str) -> None:
    pname = prop["name"]
    if pname not in bucket:
        bucket[pname] = {
            "name": pname,
            "datatype": prop.get("datatype", "xsd:string"),
            "required": bool(prop.get("required", False)),
            "sources": [spec_name],
        }
    else:
        entry = bucket[pname]
        entry["required"] = entry["required"] or bool(prop.get("required", False))
        if spec_name not in entry["sources"]:
            entry["sources"].append(spec_name)
    entry = bucket[pname]
    for opt_key in ("max_length", "pattern", "minimum", "maximum", "enum"):
        if opt_key in prop and opt_key not in entry:
            entry[opt_key] = prop[opt_key]


def build_canonical_ir(specs_dir: Path = SPECS_DIR) -> Dict[str, Any]:
    odata = parse_odata_metadata(specs_dir / "sap_asset_odata_metadata.xml")
    openapi = parse_openapi(specs_dir / "erp_inventory_openapi.yaml")
    asyncapi = parse_asyncapi(specs_dir / "scada_telemetry_asyncapi.yaml")
    archimate = parse_archimate_xmi(specs_dir / "plant_archimate_sysml.xml")

    entities: Dict[str, Dict[str, Any]] = {}
    relations: List[Dict[str, Any]] = []
    seen_rel_keys = set()

    for spec in (odata, openapi, asyncapi, archimate):
        spec_type = spec["spec_type"]
        for ent in spec["entities"]:
            ename = ent["name"]
            if ename not in entities:
                core_uri = ENTITY_TO_CORE.get(ename)
                entities[ename] = {
                    "name": ename,
                    "core_alignment": str(core_uri) if core_uri else None,
                    "sources": [spec_type],
                    "keys": list(ent.get("keys", [])),
                    "description": ent.get("description", ""),
                    "properties": {},
                }
            else:
                if spec_type not in entities[ename]["sources"]:
                    entities[ename]["sources"].append(spec_type)
                for k in ent.get("keys", []):
                    if k not in entities[ename]["keys"]:
                        entities[ename]["keys"].append(k)
                if ent.get("description") and not entities[ename]["description"]:
                    entities[ename]["description"] = ent["description"]

            for prop in ent.get("properties", []):
                _merge_property(entities[ename]["properties"], prop, spec_type)

            for rel in ent.get("relations", []):
                rkey = (rel["source"], rel["name"], rel["target"])
                if rkey not in seen_rel_keys:
                    seen_rel_keys.add(rkey)
                    relations.append(rel)

    for rel in archimate.get("relationships", []):
        rkey = (rel["source"], rel["name"], rel["target"])
        if rkey not in seen_rel_keys:
            seen_rel_keys.add(rkey)
            relations.append(rel)

    return {
        "specs_summary": {
            "odata_v4": {"file": odata["source_file"], "entities": len(odata["entities"])},
            "openapi_3_1": {
                "file": openapi["source_file"],
                "endpoints": len(openapi["endpoints"]),
                "entities": len(openapi["entities"]),
            },
            "asyncapi_3_0": {
                "file": asyncapi["source_file"],
                "channels": len(asyncapi["channels"]),
                "entities": len(asyncapi["entities"]),
            },
            "archimate_xmi": {
                "file": archimate["source_file"],
                "entities": len(archimate["entities"]),
                "relationships": len(archimate["relationships"]),
            },
        },
        "entities": entities,
        "relationships": relations,
    }


def emit_owl_ttl(ir: Dict[str, Any], out_path: Path) -> int:
    g = Graph()
    g.bind("syn", SYN)
    g.bind("ind", IND)
    g.bind("esg", ESG)
    g.bind("iof", IOF)
    g.bind("sosa", SOSA)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("xsd", XSD)

    ont = URIRef(SYN_NS_STR.rstrip("#"))
    g.add((ont, RDF.type, OWL.Ontology))
    g.add((ont, RDFS.label, Literal("Synthesized Multi-Spec Canonical Ontology", lang="en")))
    g.add((ont, OWL.versionInfo, Literal("1.0.0")))

    declared_props = set()
    for ename, ent in sorted(ir["entities"].items()):
        cls_uri = SYN[ename]
        g.add((cls_uri, RDF.type, OWL.Class))
        g.add((cls_uri, RDFS.label, Literal(ename, lang="en")))
        comment = ent["description"] or f"Synthesized from specs: {', '.join(ent['sources'])}"
        g.add((cls_uri, RDFS.comment, Literal(comment, lang="en")))
        if ent["core_alignment"]:
            g.add((cls_uri, RDFS.subClassOf, URIRef(ent["core_alignment"])))

        for pname, pspec in sorted(ent["properties"].items()):
            puri = SYN[pname]
            if puri not in declared_props:
                declared_props.add(puri)
                g.add((puri, RDF.type, OWL.DatatypeProperty))
                g.add((puri, RDFS.label, Literal(pname, lang="en")))
                g.add((puri, RDFS.range, XSD_MAP.get(pspec["datatype"], XSD.string)))
                g.add((puri, RDFS.comment, Literal(f"Sources: {', '.join(pspec['sources'])}", lang="en")))

    for rel in ir["relationships"]:
        rname = rel["name"][0].lower() + rel["name"][1:] if rel["name"] else "relatesTo"
        ruri = SYN[rname]
        g.add((ruri, RDF.type, OWL.ObjectProperty))
        g.add((ruri, RDFS.label, Literal(rel["name"], lang="en")))
        if rel["source"] in ir["entities"]:
            g.add((ruri, RDFS.domain, SYN[rel["source"]]))
        if rel["target"] in ir["entities"]:
            g.add((ruri, RDFS.range, SYN[rel["target"]]))
        if rel.get("semantic_property"):
            g.add((ruri, RDFS.seeAlso, Literal(rel["semantic_property"])))

    g.serialize(destination=out_path, format="turtle")
    return len(g)


def emit_jsonld_context(ir: Dict[str, Any], out_path: Path) -> int:
    ctx: Dict[str, Any] = {
        "syn": SYN_NS_STR,
        "ind": IND_NS_STR,
        "esg": ESG_NS_STR,
        "iof": IOF_NS_STR,
        "sosa": SOSA_NS_STR,
        "xsd": str(XSD),
    }
    for ename in sorted(ir["entities"]):
        ctx[ename] = f"syn:{ename}"
        for pname, pspec in sorted(ir["entities"][ename]["properties"].items()):
            if pname not in ctx:
                ctx[pname] = {"@id": f"syn:{pname}", "@type": pspec["datatype"]}
    for rel in ir["relationships"]:
        rname = rel["name"][0].lower() + rel["name"][1:]
        if rname not in ctx:
            ctx[rname] = {"@id": f"syn:{rname}", "@type": "@id"}

    payload = {"@context": ctx}
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return len(ctx)


def emit_shacl_shapes(ir: Dict[str, Any], out_path: Path) -> int:
    g = Graph()
    g.bind("syn", SYN)
    g.bind("sh", SH)
    g.bind("xsd", XSD)
    g.bind("rdfs", RDFS)

    shape_count = 0
    for ename, ent in sorted(ir["entities"].items()):
        if not ent["properties"]:
            continue
        shape_uri = SYN[f"{ename}Shape"]
        g.add((shape_uri, RDF.type, SH.NodeShape))
        g.add((shape_uri, SH.targetClass, SYN[ename]))
        g.add((shape_uri, RDFS.label, Literal(f"Synthesized shape for {ename}", lang="en")))
        shape_count += 1

        for pname, pspec in sorted(ent["properties"].items()):
            ps = BNode()
            g.add((shape_uri, SH.property, ps))
            g.add((ps, SH.path, SYN[pname]))
            g.add((ps, SH.datatype, XSD_MAP.get(pspec["datatype"], XSD.string)))
            if pspec["required"]:
                g.add((ps, SH.minCount, Literal(1, datatype=XSD.integer)))
            if "max_length" in pspec:
                g.add((ps, SH.maxLength, Literal(pspec["max_length"], datatype=XSD.integer)))
            if "pattern" in pspec:
                g.add((ps, SH.pattern, Literal(pspec["pattern"], datatype=XSD.string)))
            if "minimum" in pspec:
                g.add((ps, SH.minInclusive, Literal(pspec["minimum"])))
            if "maximum" in pspec:
                g.add((ps, SH.maxInclusive, Literal(pspec["maximum"])))
            if "enum" in pspec:
                list_node = BNode()
                Collection(g, list_node, [Literal(v) for v in pspec["enum"]])
                g.add((ps, SH["in"], list_node))

    g.serialize(destination=out_path, format="turtle")
    return shape_count


def emit_neo4j_ddl(ir: Dict[str, Any], out_path: Path) -> int:
    lines: List[str] = [
        "// Auto-generated by compiler/canonical_synthesizer.py",
        "// Constraints & indexes run on both Neo4j AuraDB Free and local Neo4j 5.",
        "",
    ]
    stmt_count = 0
    for ename, ent in sorted(ir["entities"].items()):
        if ent["keys"]:
            pk = ent["keys"][0]
            cname = f"syn_{ename.lower()}_{pk.lower()}_uq"
            lines.append(
                f"CREATE CONSTRAINT {cname} IF NOT EXISTS "
                f"FOR (n:{ename}) REQUIRE n.{pk} IS UNIQUE;"
            )
            stmt_count += 1
        if "dataClassification" in ent["properties"]:
            iname = f"syn_{ename.lower()}_classification_idx"
            lines.append(
                f"CREATE INDEX {iname} IF NOT EXISTS "
                f"FOR (n:{ename}) ON (n.dataClassification);"
            )
            stmt_count += 1

    lines.extend(
        [
            "",
            "// Optional neosemantics (n10s) RDF profile — requires local Neo4j 5 with n10s plugin",
            "// (not available on Neo4j AuraDB Free).",
            "// CALL n10s.graphconfig.init({",
            '//   handleVocabUris: "SHORTEN",',
            '//   handleMultival: "ARRAY",',
            "//   applyNeo4jNaming: true",
            "// });",
            f'// CALL n10s.nsprefixes.add("syn", "{SYN_NS_STR}");',
            f'// CALL n10s.nsprefixes.add("ind", "{IND_NS_STR}");',
            f'// CALL n10s.nsprefixes.add("esg", "{ESG_NS_STR}");',
            "",
        ]
    )
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return stmt_count


def emit_gremlin_schema_map(ir: Dict[str, Any], out_path: Path) -> int:
    vertices: Dict[str, Any] = {}
    for ename, ent in sorted(ir["entities"].items()):
        vertices[ename] = {
            "label": ename,
            "rdf_alignment": ent["core_alignment"],
            "primary_key": ent["keys"][0] if ent["keys"] else None,
            "properties": {
                pname: {
                    "type": GREMLIN_TYPE_MAP.get(pspec["datatype"], "String"),
                    "required": pspec["required"],
                }
                for pname, pspec in sorted(ent["properties"].items())
            },
            "sources": ent["sources"],
        }

    edges: List[Dict[str, Any]] = []
    for rel in ir["relationships"]:
        edges.append(
            {
                "label": _to_upper_snake(rel["name"]),
                "from": rel["source"],
                "to": rel["target"],
                "rdf_property": rel.get("semantic_property") or f"syn:{rel['name']}",
                "source_spec": rel["spec"],
            }
        )

    payload = {
        "schema_version": "1.1.0",
        "target_engines": ["Amazon Neptune (Gremlin)", "Apache TinkerPop 3.7"],
        "vertices": vertices,
        "edges": edges,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return len(vertices) + len(edges)


def synthesize_all(
    specs_dir: Path = SPECS_DIR,
    out_dir: Path = OUT_DIR,
    reports_dir: Path = REPORTS_DIR,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    ir = build_canonical_ir(specs_dir)
    owl_triples = emit_owl_ttl(ir, out_dir / "synthesized_ontology.ttl")
    ctx_terms = emit_jsonld_context(ir, out_dir / "synthesized_context.jsonld")
    shacl_shapes = emit_shacl_shapes(ir, out_dir / "synthesized_shapes.shacl.ttl")
    ddl_statements = emit_neo4j_ddl(ir, out_dir / "neo4j_lpg_n10s_ddl.cypher")
    gremlin_elements = emit_gremlin_schema_map(ir, out_dir / "gremlin_schema_map.json")

    total_props = sum(len(e["properties"]) for e in ir["entities"].values())
    multi_source = [
        ename for ename, ent in sorted(ir["entities"].items()) if len(ent["sources"]) > 1
    ]

    report: Dict[str, Any] = {
        "status": "PASS",
        "specs_parsed": ir["specs_summary"],
        "canonical_ir": {
            "entities": len(ir["entities"]),
            "properties": total_props,
            "relationships": len(ir["relationships"]),
            "multi_source_merged_entities": multi_source,
        },
        "generated_artifacts": {
            "synthesized_ontology.ttl": {"triples": owl_triples},
            "synthesized_context.jsonld": {"context_terms": ctx_terms},
            "synthesized_shapes.shacl.ttl": {"node_shapes": shacl_shapes},
            "neo4j_lpg_n10s_ddl.cypher": {"ddl_statements": ddl_statements},
            "gremlin_schema_map.json": {"vertices_plus_edges": gremlin_elements},
        },
    }

    (reports_dir / "compiler_synthesis_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    md_lines = [
        "# Multi-Spec Compiler Synthesis Report",
        "",
        f"- **Status:** `{report['status']}`",
        f"- **Canonical entities:** `{len(ir['entities'])}` ({total_props} properties, {len(ir['relationships'])} relationships)",
        f"- **Cross-spec merged entities:** `{', '.join(multi_source)}`",
        "",
        "## Parsed Input Specifications",
        "| Spec Type | File | Summary |",
        "| :--- | :--- | :--- |",
        f"| OData v4 | `{ir['specs_summary']['odata_v4']['file']}` | {ir['specs_summary']['odata_v4']['entities']} entities |",
        f"| OpenAPI 3.1 | `{ir['specs_summary']['openapi_3_1']['file']}` | {ir['specs_summary']['openapi_3_1']['endpoints']} endpoints, {ir['specs_summary']['openapi_3_1']['entities']} schemas |",
        f"| AsyncAPI 3.0 | `{ir['specs_summary']['asyncapi_3_0']['file']}` | {ir['specs_summary']['asyncapi_3_0']['channels']} channels, {ir['specs_summary']['asyncapi_3_0']['entities']} schemas |",
        f"| ArchiMate/SysML | `{ir['specs_summary']['archimate_xmi']['file']}` | {ir['specs_summary']['archimate_xmi']['entities']} elements, {ir['specs_summary']['archimate_xmi']['relationships']} relationships |",
        "",
        "## Synthesized Outputs",
        "| Artifact | Count |",
        "| :--- | :---: |",
        f"| `compiler/generated/synthesized_ontology.ttl` | {owl_triples} triples |",
        f"| `compiler/generated/synthesized_context.jsonld` | {ctx_terms} terms |",
        f"| `compiler/generated/synthesized_shapes.shacl.ttl` | {shacl_shapes} NodeShapes |",
        f"| `compiler/generated/neo4j_lpg_n10s_ddl.cypher` | {ddl_statements} DDL statements |",
        f"| `compiler/generated/gremlin_schema_map.json` | {gremlin_elements} vertices + edges |",
        "",
    ]
    (reports_dir / "compiler_synthesis_report.md").write_text(
        "\n".join(md_lines), encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    result = synthesize_all()
    print(json.dumps(result, indent=2))