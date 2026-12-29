"""MongoDB / NoSQL JSON document-to-KG mapper (BFO 2020 + CCO + IOF + SSN/SOSA + LPG).

Supports live MongoDB collections (when MONGO_URI is set and pymongo is installed)
and deterministic offline JSON batch fixture mode for CI and local testing.
"""

from __future__ import annotations

import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent.parent
SHAPES_PATH = ROOT / "rules" / "industrial_guardrails.shacl.ttl"
DEFAULT_SAMPLE = Path(__file__).resolve().parent / "sample_mongo_documents.json"

IND = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#")
ESG = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#")
IOF = Namespace("https://spec.industrialontologies.org/ontology/core/Core/")
SOSA = Namespace("http://www.w3.org/ns/sosa/")
QUDT = Namespace("http://qudt.org/schema/qudt/")
UNIT = Namespace("http://qudt.org/vocab/unit/")
EX = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/data#")

CLASS_MAP = {
    "PUBLIC": IND.PublicClass,
    "INTERNAL": IND.InternalClass,
    "PARTNER": IND.PartnerClass,
    "CLASSIFIED": IND.ClassifiedClass,
}
UNIT_MAP = {
    "mm/s": UNIT["MilliM-PER-SEC"],
    "degC": UNIT["DEG_C"],
    "A": UNIT["A"],
    "kWh": UNIT["KiloW-HR"],
    "kgCO2e": UNIT["KiloGM-CO2E"],
    "tCO2e": UNIT["TONNE-CO2E"],
}


def _uri_id(raw: str) -> str:
    return raw.replace("-", "_")


def map_mongo_documents(
    docs: List[Dict[str, Any]],
    validate_shacl: bool = True,
    shapes_path: Path = SHAPES_PATH,
) -> Dict[str, Any]:
    g = Graph()
    g.bind("ind", IND)
    g.bind("esg", ESG)
    g.bind("iof", IOF)
    g.bind("sosa", SOSA)
    g.bind("qudt", QUDT)
    g.bind("unit", UNIT)
    g.bind("ex", EX)

    lpg_nodes: List[Dict[str, Any]] = []
    lpg_rels: List[Dict[str, Any]] = []

    for doc in docs:
        cid = doc["canonical_asset_id"]
        auri = EX[_uri_id(cid)]
        g.add((auri, RDF.type, IND.IndustrialEquipment))
        if doc.get("asset_class"):
            g.add((auri, RDF.type, IND[doc["asset_class"]]))
        g.add((auri, RDFS.label, Literal(doc["label"], lang="en")))
        g.add((auri, IND.canonicalAssetId, Literal(cid)))
        g.add((auri, IND.criticalityScore, Literal(Decimal(str(doc["criticality_score"])), datatype=XSD.decimal)))
        g.add((auri, IND.mtbfHours, Literal(Decimal(str(doc["mtbf_hours"])), datatype=XSD.decimal)))
        g.add((auri, IND.mttrHours, Literal(Decimal(str(doc["mttr_hours"])), datatype=XSD.decimal)))
        g.add((auri, IND.hasDataClassification, CLASS_MAP[doc["data_classification"]]))
        g.add((auri, IND.freshnessTimestamp, Literal(doc["freshness_timestamp"], datatype=XSD.dateTime)))
        g.add((auri, IND.locatedAtFacility, EX[_uri_id(doc["site_code"])]))

        lpg_nodes.append(
            {
                "label": "Asset",
                "pk_key": "canonicalAssetId",
                "pk_val": cid,
                "props": {
                    "canonicalAssetId": cid,
                    "assetClass": doc.get("asset_class", "IndustrialEquipment"),
                    "label": doc["label"],
                    "criticalityScore": float(doc["criticality_score"]),
                    "dataClassification": doc["data_classification"],
                    "freshnessTimestamp": doc["freshness_timestamp"],
                    "sourceDocId": doc.get("_id", ""),
                },
            }
        )

        for comp in doc.get("components", []):
            curi = EX[_uri_id(comp["component_id"])]
            spuri = EX[_uri_id(comp["supplier_id"])]
            g.add((curi, RDF.type, IOF.MaterialArtifact))
            g.add((curi, RDFS.label, Literal(comp["label"], lang="en")))
            g.add((auri, IND.hasPart, curi))
            g.add((curi, IND.suppliedBy, spuri))

            g.add((spuri, RDF.type, ESG.SupplierEntity))
            g.add((spuri, RDFS.label, Literal(comp["supplier_name"], lang="en")))
            g.add((spuri, ESG.hasLEI, Literal(comp["supplier_lei"])))

            lpg_nodes.append(
                {
                    "label": "Component",
                    "pk_key": "componentId",
                    "pk_val": comp["component_id"],
                    "props": {
                        "componentId": comp["component_id"],
                        "label": comp["label"],
                    },
                }
            )
            lpg_nodes.append(
                {
                    "label": "Supplier",
                    "pk_key": "supplierId",
                    "pk_val": comp["supplier_id"],
                    "props": {
                        "supplierId": comp["supplier_id"],
                        "label": comp["supplier_name"],
                        "lei": comp["supplier_lei"],
                    },
                }
            )
            lpg_rels.extend(
                [
                    {
                        "type": "HAS_PART",
                        "from_label": "Asset",
                        "from_key": "canonicalAssetId",
                        "from_val": cid,
                        "to_label": "Component",
                        "to_key": "componentId",
                        "to_val": comp["component_id"],
                        "props": {},
                    },
                    {
                        "type": "SUPPLIED_BY",
                        "from_label": "Component",
                        "from_key": "componentId",
                        "from_val": comp["component_id"],
                        "to_label": "Supplier",
                        "to_key": "supplierId",
                        "to_val": comp["supplier_id"],
                        "props": {},
                    },
                ]
            )

        obs = doc.get("latest_observation")
        if obs:
            obs_uri = EX[_uri_id(obs["obs_id"])]
            res_uri = EX[f"RES_{_uri_id(obs['obs_id'])}"]
            sen_uri = EX[_uri_id(obs["sensor_id"])]
            g.add((res_uri, RDF.type, SOSA.Result))
            g.add((res_uri, RDF.type, QUDT.QuantityValue))
            g.add((res_uri, QUDT.numericValue, Literal(Decimal(str(obs["numeric_value"])), datatype=XSD.decimal)))
            g.add((res_uri, QUDT.unit, UNIT_MAP[obs["unit"]]))

            g.add((obs_uri, RDF.type, SOSA.Observation))
            g.add((obs_uri, SOSA.madeBySensor, sen_uri))
            g.add((obs_uri, SOSA.observedProperty, ESG[obs["observable_property"]]))
            g.add((obs_uri, SOSA.hasFeatureOfInterest, auri))
            g.add((obs_uri, SOSA.resultTime, Literal(obs["result_time"], datatype=XSD.dateTime)))
            g.add((obs_uri, SOSA.hasResult, res_uri))

    conforms = True
    report_txt = ""
    if validate_shacl:
        shapes_g = Graph().parse(shapes_path, format="turtle")
        conforms, _, report_txt = validate(g, shacl_graph=shapes_g, inference="none", abort_on_first=False)
        if not conforms:
            raise ValueError(f"MongoDB mapped RDF failed SHACL guardrails:\n{report_txt}")

    return {
        "status": "PASS",
        "documents_mapped": len(docs),
        "rdf_triples": len(g),
        "lpg_node_count": len(lpg_nodes),
        "lpg_relationship_count": len(lpg_rels),
        "shacl_conforms": conforms,
        "lpg_nodes": lpg_nodes,
        "lpg_relationships": lpg_rels,
    }


def run_mongo_mapper(
    sample_path: Path = DEFAULT_SAMPLE,
    mongo_uri: Optional[str] = None,
    db_name: str = "industrial_fabric",
    collection_name: str = "field_inspections",
) -> Dict[str, Any]:
    uri = mongo_uri or os.environ.get("MONGO_URI", "").strip()
    if uri:
        try:
            from pymongo import MongoClient  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Install pymongo to read from a live MongoDB instance.") from exc
        client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        try:
            docs = list(client[db_name][collection_name].find({}))
        finally:
            client.close()
        result = map_mongo_documents(docs, validate_shacl=True)
        result["mode"] = "live_mongodb"
        return result

    docs = json.loads(sample_path.read_text(encoding="utf-8"))
    result = map_mongo_documents(docs, validate_shacl=True)
    result["mode"] = "offline_json_fixture"
    return result


if __name__ == "__main__":
    out = run_mongo_mapper()
    printable = {k: v for k, v in out.items() if k not in {"lpg_nodes", "lpg_relationships"}}
    print(json.dumps(printable, indent=2))
    sys.exit(0)