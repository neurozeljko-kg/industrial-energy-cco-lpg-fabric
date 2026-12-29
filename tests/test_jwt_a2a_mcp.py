"""Modular tests for FastAPI JWT RBAC, Prometheus /metrics, A2A Agent Card, OpenLineage & MCP server."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from service.api import app
from service.auth_jwt import Role, issue_token
from service.mcp_server import (
    list_mcp_tools,
    tool_asset_summary,
    tool_causal_diagnose,
    tool_graphrag_search,
    tool_nl2query,
    tool_partner_export_summary,
)

client = TestClient(app)


def _auth(role: Role, sub: str = "pytest-user") -> dict[str, str]:
    token = issue_token(subject=sub, role=role)
    return {"Authorization": f"Bearer {token}"}


def test_public_health_metrics_and_a2a_card() -> None:
    h = client.get("/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["nodes"] == 54
    assert body["relationships"] == 60

    card = client.get("/.well-known/agent.json")
    assert card.status_code == 200
    card_json = card.json()
    assert card_json["protocolVersion"] == "0.2.5"
    assert len(card_json["skills"]) == 5

    m = client.get("/metrics")
    assert m.status_code == 200
    assert "industrial_fabric_http_requests_total" in m.text
    assert "industrial_fabric_kg_nodes" in m.text


def test_jwt_rbac_asset_lineage_and_pii_scoping() -> None:
    # Missing token -> 401
    assert client.get("/v1/asset-lineage", params={"asset_id": "AST-DE-401"}).status_code == 401

    # Viewer can access PUBLIC AST-CN-311, cannot access INTERNAL AST-DE-401 or PARTNER supplier
    v_pub = client.get("/v1/asset-lineage", params={"asset_id": "AST-CN-311"}, headers=_auth(Role.VIEWER))
    assert v_pub.status_code == 200
    assert v_pub.json()["suppliers"] == []
    assert "ownerEmail" not in v_pub.json()["asset"]

    v_int = client.get("/v1/asset-lineage", params={"asset_id": "AST-DE-401"}, headers=_auth(Role.VIEWER))
    assert v_int.status_code == 403

    # Engineer accesses INTERNAL AST-DE-401 (PII scrubbed), blocked on CLASSIFIED AST-CZ-900
    e_int = client.get("/v1/asset-lineage", params={"asset_id": "AST-DE-401"}, headers=_auth(Role.ENGINEER))
    assert e_int.status_code == 200
    assert "ownerEmail" not in e_int.json()["asset"]
    assert "internalCostUsd" not in e_int.json()["asset"]

    e_cls = client.get("/v1/asset-lineage", params={"asset_id": "AST-CZ-900"}, headers=_auth(Role.ENGINEER))
    assert e_cls.status_code == 403

    # Auditor accesses CLASSIFIED AST-CZ-900 with full fields
    a_cls = client.get("/v1/asset-lineage", params={"asset_id": "AST-CZ-900"}, headers=_auth(Role.AUDITOR))
    assert a_cls.status_code == 200
    assert "ownerEmail" in a_cls.json()["asset"]


def test_causal_maintenance_compiler_partner_export_rbac() -> None:
    diag = client.post(
        "/v1/causal-diagnose",
        json={"target_fault_id": "FLT-005", "mitigated_fault_ids": ["FLT-002"]},
        headers=_auth(Role.ENGINEER),
    )
    assert diag.status_code == 200
    assert "prov:Activity" in diag.json()["prov:wasGeneratedBy"]["@type"]

    # Maintenance plan blocked for Viewer, allowed for Engineer
    assert (
        client.post(
            "/v1/maintenance-plan",
            json={"target_fault_id": "FLT-005"},
            headers=_auth(Role.VIEWER),
        ).status_code
        == 403
    )
    mp = client.post(
        "/v1/maintenance-plan",
        json={"target_fault_id": "FLT-005", "include_bpmn_sync_preview": True},
        headers=_auth(Role.ENGINEER),
    )
    assert mp.status_code == 200
    assert len(mp.json()["recommended_interventions"]) == 2
    assert mp.json()["bpmn_sync_dry_run"] is not None

    # Schema compile blocked for Auditor, allowed for Engineer
    assert client.post("/v1/schema-compile", headers=_auth(Role.AUDITOR)).status_code == 403
    assert client.post("/v1/schema-compile", headers=_auth(Role.ENGINEER)).status_code == 200

    # Partner export blocked for Engineer, allowed for Auditor (zero leaks)
    assert (
        client.post(
            "/v1/partner-export",
            json={"audience": "PARTNER"},
            headers=_auth(Role.ENGINEER),
        ).status_code
        == 403
    )
    exp = client.post(
        "/v1/partner-export",
        json={"audience": "PARTNER", "pseudonymize_suppliers": True},
        headers=_auth(Role.AUDITOR),
    )
    assert exp.status_code == 200
    assert exp.json()["export"]["zero_leak_audit"]["passed"] is True

    # OpenLineage log appended
    ol_path = Path(__file__).resolve().parent.parent / "data" / "exports" / "openlineage_events.jsonl"
    assert ol_path.is_file()
    last_evt = json.loads(ol_path.read_text(encoding="utf-8").splitlines()[-1])
    assert last_evt["eventType"] == "COMPLETE"


def test_nl2query_and_graphrag_endpoints_and_guards() -> None:
    ok = client.post(
        "/v1/nl2query",
        json={"question": "Show total CO2 emissions by site", "execute_sparql": True},
        headers=_auth(Role.VIEWER),
    )
    assert ok.status_code == 200
    assert ok.json()["sparql_row_count"] == 3

    blocked = client.post(
        "/v1/nl2query",
        json={"question": "DELETE WHERE { ?s ?p ?o }", "execute_sparql": True},
        headers=_auth(Role.VIEWER),
    )
    assert blocked.status_code == 400

    rag = client.post(
        "/v1/graphrag",
        json={"question": "Pump P-401 vibration spike bearing wear", "top_k": 2, "max_hops": 2},
        headers=_auth(Role.ENGINEER),
    )
    assert rag.status_code == 200
    assert rag.json()["vector_dim"] == 384
    assert rag.json()["graph_context"]["expanded_node_count"] >= 3


def test_mcp_server_tools_and_redaction() -> None:
    tools = list_mcp_tools()
    assert len(tools) == 5

    diag = tool_causal_diagnose("FLT-005", ["FLT-002"])
    assert diag["root_cause_trace"]["causal_chain_count"] == 2

    cls_res = tool_asset_summary("AST-CZ-900")
    assert cls_res["redacted"] is True

    int_res = tool_asset_summary("AST-DE-401")
    assert int_res["redacted"] is False
    assert "ownerEmail" not in int_res["asset"]

    rag_res = tool_graphrag_search("Conveyor Cell R-310 thermal derating", top_k=2)
    assert rag_res["vector_dim"] == 384

    nl_res = tool_nl2query("List critical assets")
    assert nl_res["sparql_row_count"] == 3

    exp_res = tool_partner_export_summary("PARTNER")
    assert exp_res["zero_leak_audit"]["passed"] is True