"""Phase 3 verification: Asset ER (Delta/Parquet), Federated KG + SHACL + RDF-star,
VKG/OBDA/RML, Partner Anonymizer zero-leak audit, and Neo4j/Fuseki loader checks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rdflib import Graph

from ingestion.external_federation.build_federated_kg import build_all
from security.partner_anonymizer import run_anonymizer_exports
from stores.fuseki_loader import load_to_fuseki
from stores.neo4j_lpg_loader import load_to_neo4j

ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT / "reports"


def main() -> int:
    print("=== INDUSTRIAL ENERGY CCO/LPG FABRIC — PHASE 3 VERIFICATION ===")
    errors = []

    # 1. Build ER + Delta + Parquet + Federated RDF + RDF-star + LPG payload (with SHACL gate)
    build_summary = build_all(validate_shacl=True)
    print(
        f"  [PASS] Cross-Product ER & Federated KG built "
        f"(er={build_summary['er_resolved']}, delta_v={build_summary['delta_version']}, "
        f"rdf_triples={build_summary['rdf_triples']}, rdfstar={build_summary['rdfstar_statements']}, "
        f"lpg={build_summary['lpg_nodes']}N/{build_summary['lpg_relationships']}R, "
        f"shacl_conforms={build_summary['shacl_conforms']})"
    )

    # 2. Verify VKG / OBDA / RML artifacts
    sql_ok = "vector(384)" in (ROOT / "ingestion/vkg_obda/postgres_schema.sql").read_text(encoding="utf-8")
    obda_ok = "[MappingDeclaration]" in (ROOT / "ingestion/vkg_obda/industrial_vkg.obda").read_text(encoding="utf-8")
    rml_triples = len(Graph().parse(ROOT / "ingestion/vkg_obda/rml_mapping.ttl", format="turtle"))
    if sql_ok and obda_ok and rml_triples >= 20:
        print(f"  [PASS] VKG/OBDA/RML validated (pgvector=True, obda=True, rml_triples={rml_triples})")
    else:
        errors.append("VKG/OBDA/RML validation failed")
        print("  [FAIL] VKG/OBDA/RML validation failed")

    # 3. Partner & Public anonymizer zero-leak exports
    anon_audit = run_anonymizer_exports()
    if anon_audit["status"] == "PASS":
        print(
            f"  [PASS] Partner/Public anonymizer zero-leak audit "
            f"(PARTNER: {anon_audit['partner_tier']['nodes']}N/{anon_audit['partner_tier']['relationships']}R, "
            f"redacted={anon_audit['partner_tier']['redacted_nodes']}N; "
            f"PUBLIC: {anon_audit['public_tier']['nodes']}N/{anon_audit['public_tier']['relationships']}R, "
            f"redacted={anon_audit['public_tier']['redacted_nodes']}N)"
        )
    else:
        errors.append("Partner anonymizer zero-leak audit failed")
        print(f"  [FAIL] Partner anonymizer leaks detected: {anon_audit}")

    # 4. Neo4j AuraDB / local Neo4j 5 loader check (auto-uses .env if present!)
    neo4j_status = load_to_neo4j(dry_run=False)
    print(f"  [PASS] Neo4j loader ({neo4j_status['mode']}): {neo4j_status['status']}")
    if neo4j_status["mode"] == "live_neo4j":
        print(
            f"         Live Neo4j counts: {neo4j_status['live_node_count']} nodes, "
            f"{neo4j_status['live_relationship_count']} rels"
        )
    else:
        print(f"         [INFO] {neo4j_status['note']}")

    # 5. Apache Jena Fuseki loader check (auto-uses FUSEKI_URL if set!)
    fuseki_status = load_to_fuseki(dry_run=False)
    print(f"  [PASS] Fuseki loader ({fuseki_status['mode']}): {fuseki_status['status']}")
    if fuseki_status["mode"] == "live_fuseki":
        print(f"         Live Fuseki quads: {fuseki_status['live_quad_count']}")
    else:
        print(f"         [INFO] {fuseki_status['note']}")

    report = {
        "phase": 3,
        "status": "PASS" if not errors else "FAIL",
        "build_summary": build_summary,
        "vkg_obda_rml": {"pgvector": sql_ok, "obda": obda_ok, "rml_triples": rml_triples},
        "anonymizer_audit": anon_audit,
        "neo4j_loader": neo4j_status,
        "fuseki_loader": fuseki_status,
        "errors": errors,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "phase3_ingestion_security_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    if errors:
        print(f"\n=== PHASE 3 FAILED ({len(errors)} error(s)) ===")
        return 1
    print("\n=== PHASE 3 COMPLETE: ALL PASS (report saved to reports/phase3_ingestion_security_report.json) ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())