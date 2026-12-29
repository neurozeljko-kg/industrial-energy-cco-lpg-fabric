"""Model Context Protocol (MCP) server exposing read-only Digital Twin, C-RME & ESG tools.

Exports pure Python tool functions (directly unit-testable) and binds them to
FastMCP when running as a stdio MCP server.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from reasoning.causal_fault_engine import CausalFaultEngine
from retrieval.maintenance_graphrag import HybridMaintenanceGraphRAG
from retrieval.nl2query_industrial import translate_and_execute
from security.partner_anonymizer import sanitize_lpg_export

ROOT = Path(__file__).resolve().parent.parent
LPG_PATH = ROOT / "data" / "graphs" / "lpg_payload.json"


def tool_causal_diagnose(
    target_fault_id: str = "FLT-005",
    mitigated_fault_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Trace causal fault root causes, simulate counterfactual mitigation & emit PROV-O JSON-LD."""
    engine = CausalFaultEngine.from_lpg_file(LPG_PATH)
    return engine.diagnose_with_prov(
        target_fault_id=target_fault_id,
        mitigated_fault_ids=mitigated_fault_ids or ["FLT-002"],
    )


def tool_asset_summary(asset_id: str) -> Dict[str, Any]:
    """Return classification-safe summary for a canonical asset ID (non-CLASSIFIED view)."""
    payload = json.loads(LPG_PATH.read_text(encoding="utf-8"))
    node = next((n for n in payload["nodes"] if n["label"] == "Asset" and n["pk_val"] == asset_id), None)
    if node is None:
        return {"found": False, "asset_id": asset_id}
    tier = node["props"].get("dataClassification", "INTERNAL")
    if tier == "CLASSIFIED":
        return {"found": True, "asset_id": asset_id, "redacted": True, "reason": "CLASSIFIED asset requires Auditor/Admin clearance."}
    safe = {k: v for k, v in node["props"].items() if k not in {"ownerEmail", "internalCostUsd", "classifiedNote"}}
    return {"found": True, "redacted": False, "asset": safe}


def tool_graphrag_search(question: str, top_k: int = 3) -> Dict[str, Any]:
    """Run hybrid Qdrant + LPG GraphRAG search restricted to PUBLIC/PARTNER/INTERNAL tiers."""
    rag = HybridMaintenanceGraphRAG(lpg_path=LPG_PATH)
    return rag.query(
        question=question,
        top_k=top_k,
        max_hops=2,
        allowed_tiers={"PUBLIC", "PARTNER", "INTERNAL"},
    )


def tool_nl2query(question: str) -> Dict[str, Any]:
    """Translate natural language into read-only SPARQL/Cypher/SQL and execute SPARQL."""
    return translate_and_execute(question, execute_sparql=True)


def tool_partner_export_summary(audience: str = "PARTNER") -> Dict[str, Any]:
    """Preview zero-leak sanitized export metrics for PUBLIC or PARTNER tier."""
    payload = json.loads(LPG_PATH.read_text(encoding="utf-8"))
    doc = sanitize_lpg_export(payload, audience=audience, pseudonymize_suppliers=True)
    return {
        "audience_tier": doc["audience_tier"],
        "node_count": doc["node_count"],
        "relationship_count": doc["relationship_count"],
        "redacted_node_count": doc["redacted_node_count"],
        "zero_leak_audit": doc["zero_leak_audit"],
    }


def list_mcp_tools() -> List[str]:
    return [
        "causal_diagnose",
        "asset_summary",
        "graphrag_search",
        "nl2query",
        "partner_export_summary",
    ]


def build_mcp_server():
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("industrial-energy-cco-lpg-fabric")
    server.tool(name="causal_diagnose")(tool_causal_diagnose)
    server.tool(name="asset_summary")(tool_asset_summary)
    server.tool(name="graphrag_search")(tool_graphrag_search)
    server.tool(name="nl2query")(tool_nl2query)
    server.tool(name="partner_export_summary")(tool_partner_export_summary)
    return server


if __name__ == "__main__":
    mcp_app = build_mcp_server()
    mcp_app.run()