"""Schema-grounded NL2Query engine (NL -> SPARQL 1.1 / Cypher / SQL) with strict read-only guards."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

from rdflib import Graph

ROOT = Path(__file__).resolve().parent.parent
KG_PATH = ROOT / "data" / "graphs" / "industrial_kg.ttl"

FORBIDDEN_PATTERNS = [
    r"\b(INSERT|DELETE|DROP|CLEAR|LOAD|CREATE|MERGE|SET|REMOVE|DETACH|TRUNCATE|ALTER|GRANT|REVOKE|UPDATE)\b",
    r"\bSERVICE\s*<",
    r"\bCALL\s+apoc\.",
    r";\s*(SELECT|ASK|CONSTRUCT|DESCRIBE|PREFIX|BASE|MATCH|WITH|CALL|RETURN|USE|SHOW)\b",
]
FORBIDDEN_RE = re.compile("|".join(FORBIDDEN_PATTERNS), re.IGNORECASE)

TEMPLATES: List[Dict[str, Any]] = [
    {
        "intent": "critical_assets",
        "keywords": ("critical", "asset", "assets", "kritisch", "anlagen"),
        "sparql": (
            "PREFIX ind: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#>\n"
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
            "SELECT ?assetId ?label ?score WHERE {\n"
            "  ?a a ind:IndustrialEquipment ;\n"
            "     ind:canonicalAssetId ?assetId ;\n"
            "     rdfs:label ?label ;\n"
            "     ind:criticalityScore ?score ;\n"
            "     ind:hasCriticalityBand ind:CriticalBand .\n"
            "} ORDER BY DESC(?score)"
        ),
        "cypher": (
            "MATCH (a:Asset {criticalityBand: 'Critical'}) "
            "RETURN a.canonicalAssetId AS assetId, a.label AS label, a.criticalityScore AS score "
            "ORDER BY score DESC"
        ),
        "sql": (
            "SELECT canonical_asset_id AS asset_id, label, criticality_score "
            "FROM industrial_assets WHERE criticality_band = 'Critical' "
            "ORDER BY criticality_score DESC"
        ),
    },
    {
        "intent": "site_emissions",
        "keywords": ("emission", "emissions", "co2", "ghg", "scope", "emissionen"),
        "sparql": (
            "PREFIX ind: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#>\n"
            "PREFIX esg: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#>\n"
            "SELECT ?siteCode (SUM(?co2e) AS ?totalCo2e) WHERE {\n"
            "  ?s a ind:FacilitySite ; ind:siteCode ?siteCode ; esg:hasEmissionRecord ?em .\n"
            "  ?em esg:co2eTonnes ?co2e .\n"
            "} GROUP BY ?siteCode ORDER BY DESC(?totalCo2e)"
        ),
        "cypher": (
            "MATCH (s:FacilitySite)-[:HAS_EMISSION]->(e:EmissionRecord) "
            "RETURN s.siteCode AS siteCode, round(sum(e.co2eTonnes), 2) AS totalCo2e "
            "ORDER BY totalCo2e DESC"
        ),
        "sql": (
            "SELECT site_code, ROUND(SUM(co2e_tonnes), 2) AS total_co2e "
            "FROM emissions_records GROUP BY site_code ORDER BY total_co2e DESC"
        ),
    },
    {
        "intent": "causal_fault_chains",
        "keywords": ("fault", "cause", "causal", "stoppage", "bearing", "fehler", "ursache"),
        "sparql": (
            "PREFIX ind: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#>\n"
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
            "SELECT ?srcLabel ?dstLabel WHERE {\n"
            "  ?f1 ind:directlyCauses ?f2 ; rdfs:label ?srcLabel .\n"
            "  ?f2 rdfs:label ?dstLabel .\n"
            "} ORDER BY ?srcLabel"
        ),
        "cypher": (
            "MATCH (f1:FaultEvent)-[r:DIRECTLY_CAUSES]->(f2:FaultEvent) "
            "RETURN f1.faultId AS sourceFault, f2.faultId AS targetFault, r.causalWeight AS weight "
            "ORDER BY sourceFault"
        ),
        "sql": (
            "SELECT fault_id, fault_type, canonical_asset_id, causal_probability "
            "FROM fault_events ORDER BY causal_probability DESC"
        ),
    },
    {
        "intent": "supplier_lei_audit",
        "keywords": ("supplier", "suppliers", "lei", "gleif", "lieferant"),
        "sparql": (
            "PREFIX esg: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#>\n"
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
            "SELECT ?name ?lei WHERE {\n"
            "  ?sup a esg:SupplierEntity ; rdfs:label ?name ; esg:hasLEI ?lei .\n"
            "} ORDER BY ?name"
        ),
        "cypher": (
            "MATCH (sup:Supplier) "
            "RETURN sup.supplierId AS supplierId, sup.label AS name, sup.lei AS lei "
            "ORDER BY name"
        ),
        "sql": (
            "SELECT supplier_id, label AS name, lei FROM suppliers ORDER BY label"
        ),
    },
    {
        "intent": "geo_hazard_sites",
        "keywords": ("hazard", "copernicus", "flood", "heatwave", "seismic", "risiko"),
        "sparql": (
            "PREFIX ind: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#>\n"
            "PREFIX esg: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#>\n"
            "SELECT ?siteCode ?riskLevel WHERE {\n"
            "  ?s a ind:FacilitySite ; ind:siteCode ?siteCode ; esg:inGeoHazardZone ?hz .\n"
            "  ?hz esg:hazardRiskLevel ?riskLevel .\n"
            "} ORDER BY ?siteCode"
        ),
        "cypher": (
            "MATCH (s:FacilitySite)-[:IN_HAZARD_ZONE]->(z:GeoHazardZone) "
            "RETURN s.siteCode AS siteCode, z.hazardType AS hazardType, z.hazardRiskLevel AS riskLevel "
            "ORDER BY siteCode"
        ),
        "sql": (
            "SELECT site_code, country_iso, data_classification FROM facility_sites ORDER BY site_code"
        ),
    },
]


def assert_read_only_query(query_text: str) -> None:
    if not query_text or not query_text.strip():
        raise ValueError("Empty query is not allowed.")
    hit = FORBIDDEN_RE.search(query_text)
    if hit:
        raise PermissionError(f"Blocked non-read-only or unsafe query construct: '{hit.group(0)}'")


def translate_and_execute(
    question: str,
    execute_sparql: bool = True,
    kg_path: Path = KG_PATH,
) -> Dict[str, Any]:
    # Block direct query injection disguised as natural language
    if FORBIDDEN_RE.search(question):
        raise PermissionError("Input blocked by read-only NL2Query safety guard.")

    low = question.lower()
    best = None
    best_hits = 0
    for tmpl in TEMPLATES:
        hits = sum(1 for kw in tmpl["keywords"] if kw in low)
        if hits > best_hits:
            best_hits = hits
            best = tmpl
    if best is None:
        best = TEMPLATES[0]

    for lang in ("sparql", "cypher", "sql"):
        assert_read_only_query(best[lang])

    rows: List[Dict[str, str]] = []
    if execute_sparql and kg_path.is_file():
        g = Graph().parse(kg_path, format="turtle")
        qres = g.query(best["sparql"])
        vars_ = [str(v) for v in qres.vars]
        for r in qres:
            rows.append({vars_[i]: str(r[i]) for i in range(len(vars_))})

    return {
        "question": question,
        "matched_intent": best["intent"],
        "read_only_verified": True,
        "queries": {
            "sparql": best["sparql"],
            "cypher": best["cypher"],
            "sql": best["sql"],
        },
        "sparql_row_count": len(rows),
        "sparql_rows": rows,
    }


if __name__ == "__main__":
    print(json.dumps(translate_and_execute("Show total CO2 emissions by site"), indent=2))
    sys.exit(0)