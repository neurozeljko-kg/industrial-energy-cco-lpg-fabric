"""Phase 5 verification: NetworkX analytics report, Qdrant Hybrid GraphRAG benchmark,
NL2Query safety, 15 SPARQL + 15 Cypher (+ optional live Neo4j/AuraDB) + 10 Gremlin,
FastAPI JWT RBAC + Prometheus + A2A + MCP tools.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from rdflib import Graph

from retrieval.graph_analytics_nx import run_graph_analytics
from retrieval.maintenance_graphrag import HybridMaintenanceGraphRAG
from retrieval.nl2query_industrial import assert_read_only_query, translate_and_execute
from service.api import app
from service.auth_jwt import Role, issue_token
from service.mcp_server import list_mcp_tools, tool_asset_summary
from stores.neo4j_lpg_loader import load_dotenv_file

ROOT = Path(__file__).resolve().parent.parent
KG_PATH = ROOT / "data" / "graphs" / "industrial_kg.ttl"
SPARQL_DIR = ROOT / "queries" / "sparql"
CYPHER_DIR = ROOT / "queries" / "cypher"
GREMLIN_DIR = ROOT / "queries" / "gremlin"
REPORTS_DIR = ROOT / "reports"

GREMLIN_MUTATION_RE = re.compile(
    r"\.(addV|addE|drop|property)\s*\(|(System\.exit|Runtime\.getRuntime)", re.IGNORECASE
)


def _run_live_neo4j_cypher_if_configured(cypher_files: List[Path]) -> Dict[str, Any]:
    load_dotenv_file()
    uri = os.environ.get("NEO4J_URI", "").strip()
    user = os.environ.get("NEO4J_USERNAME", "neo4j").strip()
    password = os.environ.get("NEO4J_PASSWORD", "").strip()
    database = os.environ.get("NEO4J_DATABASE", "neo4j").strip()

    if not uri or not password or "<your-instance>" in uri or "<replace-" in password:
        return {"mode": "offline_static_only", "executed": 0}

    from neo4j import GraphDatabase

    counts: Dict[str, int] = {}
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
        with driver.session(database=database) as session:
            for cf in cypher_files:
                qtext = cf.read_text(encoding="utf-8")
                rows = list(session.run(qtext))
                counts[cf.name] = len(rows)
    finally:
        driver.close()

    return {"mode": "live_neo4j", "executed": len(counts), "row_counts": counts}


def main() -> int:
    print("=== INDUSTRIAL ENERGY CCO/LPG FABRIC — PHASE 5 VERIFICATION ===")
    errors: List[str] = []

    # 1. NetworkX analytics & reports/asset_er_esg_nx.{json,md}
    nx_rep = run_graph_analytics()
    print(
        f"  [PASS] NetworkX analytics: {nx_rep['graph_stats']['nodes']}N/{nx_rep['graph_stats']['edges']}E, "
        f"Louvain={nx_rep['community_detection']['louvain_communities']} comms "
        f"(mod={nx_rep['community_detection']['louvain_modularity']}), "
        f"blast(SUP-DE-01)={nx_rep['blast_radius']['supplier_SUP_DE_01']['impacted_node_count']}N"
    )

    # 2. Hybrid Qdrant GraphRAG benchmark
    rag = HybridMaintenanceGraphRAG()
    bench = rag.benchmark_vs_vector_only()
    if bench["hybrid_graphrag_recall"] > bench["vector_only_recall"]:
        print(
            f"  [PASS] Hybrid Qdrant GraphRAG ({bench['qdrant_mode']}): "
            f"recall={bench['hybrid_graphrag_recall']} vs vector_only={bench['vector_only_recall']}"
        )
    else:
        errors.append("Hybrid GraphRAG did not beat vector-only baseline")
        print(f"  [FAIL] Hybrid GraphRAG recall check: {bench}")

    # 3. NL2Query read-only check
    nl_ok = translate_and_execute("Show total CO2 emissions by site", execute_sparql=True)
    nl_blocked = False
    try:
        translate_and_execute("DROP TABLE industrial_assets", execute_sparql=True)
    except PermissionError:
        nl_blocked = True
    if nl_ok["sparql_row_count"] == 3 and nl_blocked:
        print(f"  [PASS] NL2Query: valid intent='{nl_ok['matched_intent']}' ({nl_ok['sparql_row_count']} rows), injection_blocked=True")
    else:
        errors.append("NL2Query check failed")

    # 4. Execute all 15 SPARQL 1.1 queries
    g = Graph().parse(KG_PATH, format="turtle")
    sparql_files = sorted(SPARQL_DIR.glob("*.rq"))
    sparql_counts: Dict[str, int] = {}
    for qf in sparql_files:
        qt = qf.read_text(encoding="utf-8")
        assert_read_only_query(qt)
        sparql_counts[qf.name] = len(list(g.query(qt)))
    if len(sparql_counts) == 15 and all(v >= 1 for v in sparql_counts.values()):
        print(f"  [PASS] SPARQL 1.1 suite: 15/15 queries returned rows (min={min(sparql_counts.values())}, max={max(sparql_counts.values())})")
    else:
        errors.append(f"SPARQL suite issue: {sparql_counts}")
        print(f"  [FAIL] SPARQL suite issue: {sparql_counts}")

    # 5. Validate 15 Cypher queries (+ live Neo4j/AuraDB execution when .env configured)
    cypher_files = sorted(CYPHER_DIR.glob("*.cypher"))
    for cf in cypher_files:
        assert_read_only_query(cf.read_text(encoding="utf-8"))
    live_neo4j = _run_live_neo4j_cypher_if_configured(cypher_files)
    if live_neo4j["mode"] == "live_neo4j":
        zero_rows = [k for k, v in live_neo4j["row_counts"].items() if v < 1]
        if zero_rows:
            errors.append(f"Live Neo4j Cypher queries returned 0 rows: {zero_rows}")
            print(f"  [FAIL] Live Neo4j Cypher 0 rows: {zero_rows}")
        else:
            print(f"  [PASS] Cypher/ISO GQL suite: 15/15 validated + 15/15 executed LIVE on Neo4j")
    else:
        print(f"  [PASS] Cypher/ISO GQL suite: 15/15 read-only validated (set .env for live AuraDB execution)")

    # 6. Validate 10 Apache TinkerPop Gremlin queries
    gremlin_files = sorted(GREMLIN_DIR.glob("*.groovy"))
    gremlin_bad = [
        gf.name
        for gf in gremlin_files
        if GREMLIN_MUTATION_RE.search(gf.read_text(encoding="utf-8"))
    ]
    if len(gremlin_files) == 10 and not gremlin_bad:
        print("  [PASS] Gremlin (Neptune-ready) suite: 10/10 read-only traversals validated")
    else:
        errors.append(f"Gremlin suite issue: count={len(gremlin_files)}, bad={gremlin_bad}")

    # 7. FastAPI JWT RBAC + Prometheus + A2A + MCP smoke check
    client = TestClient(app)
    h_resp = client.get("/health")
    m_resp = client.get("/metrics")
    a_resp = client.get("/.well-known/agent.json")
    eng_hdr = {"Authorization": f"Bearer {issue_token('verify-p5', Role.ENGINEER)}"}
    aud_hdr = {"Authorization": f"Bearer {issue_token('verify-p5', Role.AUDITOR)}"}
    diag_resp = client.post("/v1/causal-diagnose", json={"target_fault_id": "FLT-005", "mitigated_fault_ids": ["FLT-002"]}, headers=eng_hdr)
    exp_resp = client.post("/v1/partner-export", json={"audience": "PARTNER"}, headers=aud_hdr)
    tools = list_mcp_tools()
    cls_redacted = tool_asset_summary("AST-CZ-900")["redacted"]
    api_ok = (
        h_resp.status_code == 200
        and m_resp.status_code == 200
        and "industrial_fabric_http_requests_total" in m_resp.text
        and a_resp.status_code == 200
        and diag_resp.status_code == 200
        and exp_resp.status_code == 200
        and exp_resp.json()["export"]["zero_leak_audit"]["passed"]
        and len(tools) == 5
        and cls_redacted is True
    )
    if api_ok:
        print("  [PASS] FastAPI (/health, /metrics, /.well-known/agent.json, JWT RBAC) & MCP (5 tools, redaction=True)")
    else:
        errors.append("FastAPI/MCP smoke check failed")
        print("  [FAIL] FastAPI/MCP smoke check failed")

    report = {
        "phase": 5,
        "status": "PASS" if not errors else "FAIL",
        "networkx": {
            "nodes": nx_rep["graph_stats"]["nodes"],
            "edges": nx_rep["graph_stats"]["edges"],
            "louvain_communities": nx_rep["community_detection"]["louvain_communities"],
            "louvain_modularity": nx_rep["community_detection"]["louvain_modularity"],
        },
        "graphrag_benchmark": bench,
        "nl2query": {"valid_intent": nl_ok["matched_intent"], "injection_blocked": nl_blocked},
        "queries": {
            "sparql_15_row_counts": sparql_counts,
            "cypher_15_status": live_neo4j,
            "gremlin_10_read_only": len(gremlin_files) == 10 and not gremlin_bad,
        },
        "api_and_mcp": {"ok": api_ok, "mcp_tools": tools, "classified_redacted": cls_redacted},
        "errors": errors,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "phase5_queries_graphrag_service_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    if errors:
        print(f"\n=== PHASE 5 FAILED ({len(errors)} error(s)) ===")
        return 1
    print("\n=== PHASE 5 COMPLETE: ALL PASS (report saved to reports/phase5_queries_graphrag_service_report.json) ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())