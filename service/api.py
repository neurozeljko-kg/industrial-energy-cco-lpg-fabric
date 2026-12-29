"""Production-oriented Async FastAPI service for the Industrial Digital Twin & C-RME Fabric.

Endpoints:
  - GET  /health                    (public liveness + graph counts)
  - GET  /metrics                   (Prometheus exposition format)
  - GET  /.well-known/agent.json    (A2A Agent Card discovery)
  - GET  /v1/asset-lineage          (JWT: Viewer/Engineer/Auditor/Admin, tier-filtered)
  - POST /v1/causal-diagnose        (JWT: Viewer/Engineer/Auditor/Admin, PROV-O JSON-LD)
  - POST /v1/maintenance-plan       (JWT: Engineer/Auditor/Admin, ROI + BPMN dry-run)
  - POST /v1/schema-compile         (JWT: Engineer/Admin, Multi-Spec Compiler + OpenLineage)
  - POST /v1/partner-export         (JWT: Auditor/Admin, zero-leak export + OpenLineage)
  - POST /v1/nl2query               (JWT: Viewer/Engineer/Auditor/Admin, read-only guards)
  - POST /v1/graphrag               (JWT: Viewer/Engineer/Auditor/Admin, tier-filtered Qdrant+LPG)
"""

from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field

from compiler.canonical_synthesizer import synthesize_all
from reasoning.causal_fault_engine import CausalFaultEngine
from retrieval.maintenance_graphrag import HybridMaintenanceGraphRAG
from retrieval.nl2query_industrial import translate_and_execute
from security.partner_anonymizer import sanitize_lpg_export
from service.auth_jwt import Role, get_current_principal, require_roles
from service.observability import (
    CAUSAL_DIAGNOSES_TOTAL,
    GRAPH_NODES_GAUGE,
    GRAPH_RELS_GAUGE,
    HTTP_LATENCY_SECONDS,
    HTTP_REQUESTS_TOTAL,
    PARTNER_EXPORTS_TOTAL,
    emit_openlineage_event,
    get_json_logger,
    init_tracer,
    log_json_event,
    render_prometheus_metrics,
)
from sync_engine.process_work_sync import run_sync

ROOT = Path(__file__).resolve().parent.parent
LPG_PATH = ROOT / "data" / "graphs" / "lpg_payload.json"
AGENT_CARD_PATH = Path(__file__).resolve().parent / "a2a_agent_card.json"

logger = get_json_logger()
tracer = init_tracer()


def _load_lpg() -> Dict[str, Any]:
    return json.loads(LPG_PATH.read_text(encoding="utf-8"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if LPG_PATH.is_file():
        payload = _load_lpg()
        GRAPH_NODES_GAUGE.set(payload.get("node_count", 0))
        GRAPH_RELS_GAUGE.set(payload.get("relationship_count", 0))
    log_json_event(logger, "service_startup", version="1.1.0")
    yield
    log_json_event(logger, "service_shutdown")


app = FastAPI(
    title="Industrial Energy & C-RME Knowledge Fabric API",
    version="1.1.0",
    description="BFO 2020 + CCO + IOF Core Digital Twin, Causal Reliability, ESG/GHG & Zero-Leak Partner Export API.",
    lifespan=lifespan,
)


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    start = time.perf_counter()
    path = request.url.path
    with tracer.start_as_current_span(f"{request.method} {path}"):
        response = await call_next(request)
    elapsed = time.perf_counter() - start
    HTTP_REQUESTS_TOTAL.labels(method=request.method, endpoint=path, status=str(response.status_code)).inc()
    HTTP_LATENCY_SECONDS.labels(endpoint=path).observe(elapsed)
    log_json_event(
        logger,
        "http_request",
        method=request.method,
        path=path,
        status_code=response.status_code,
        duration_ms=round(elapsed * 1000.0, 3),
    )
    return response


# ------------------------------------------------------------------------------
# Pydantic Request Models
# ------------------------------------------------------------------------------
class CausalDiagnoseRequest(BaseModel):
    target_fault_id: str = Field(default="FLT-005", examples=["FLT-005"])
    mitigated_fault_ids: List[str] = Field(default_factory=lambda: ["FLT-002"], examples=[["FLT-002"]])


class MaintenancePlanRequest(BaseModel):
    target_fault_id: str = Field(default="FLT-005")
    include_bpmn_sync_preview: bool = Field(default=True)


class PartnerExportRequest(BaseModel):
    audience: str = Field(default="PARTNER", pattern="^(PUBLIC|PARTNER)$")
    pseudonymize_suppliers: bool = Field(default=True)


class NL2QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, examples=["Show total CO2 emissions by site"])
    execute_sparql: bool = Field(default=True)


class GraphRAGRequest(BaseModel):
    question: str = Field(..., min_length=3, examples=["Pump P-401 vibration spike bearing wear"])
    top_k: int = Field(default=3, ge=1, le=10)
    max_hops: int = Field(default=2, ge=1, le=3)


# ------------------------------------------------------------------------------
# Public Discovery & Telemetry Endpoints
# ------------------------------------------------------------------------------
@app.get("/health", tags=["Platform"])
async def health() -> Dict[str, Any]:
    payload = _load_lpg() if LPG_PATH.is_file() else {"node_count": 0, "relationship_count": 0}
    GRAPH_NODES_GAUGE.set(payload.get("node_count", 0))
    GRAPH_RELS_GAUGE.set(payload.get("relationship_count", 0))
    return {
        "status": "ok",
        "service": "industrial-energy-cco-lpg-fabric",
        "version": "1.1.0",
        "nodes": payload.get("node_count", 0),
        "relationships": payload.get("relationship_count", 0),
    }


@app.get("/metrics", tags=["Platform"])
async def metrics() -> Response:
    body, content_type = render_prometheus_metrics()
    return Response(content=body, media_type=content_type)


@app.get("/.well-known/agent.json", tags=["A2A"])
async def agent_card() -> Dict[str, Any]:
    if not AGENT_CARD_PATH.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent card not found.")
    return json.loads(AGENT_CARD_PATH.read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------
# Secured Domain Endpoints (JWT RBAC)
# ------------------------------------------------------------------------------
@app.get("/v1/asset-lineage", tags=["Digital Twin"])
async def asset_lineage(
    asset_id: str = Query(..., examples=["AST-DE-401"]),
    principal: Dict[str, Any] = Depends(get_current_principal),
) -> Dict[str, Any]:
    payload = _load_lpg()
    allowed = principal["allowed_classifications"]
    nodes_by_key = {(n["label"], n["pk_val"]): n for n in payload["nodes"]}
    asset = nodes_by_key.get(("Asset", asset_id))
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Asset not found: {asset_id}")

    asset_cls = asset["props"].get("dataClassification", "INTERNAL")
    if asset_cls not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{principal['role'].value}' cannot access '{asset_cls}' asset '{asset_id}'.",
        )

    scrub_pii = principal["role"] not in {Role.AUDITOR, Role.ADMIN}
    safe_props = {
        k: v
        for k, v in asset["props"].items()
        if not (scrub_pii and k in {"ownerEmail", "internalCostUsd", "classifiedNote"})
    }

    components: List[Dict[str, Any]] = []
    suppliers: List[Dict[str, Any]] = []
    sensors: List[Dict[str, Any]] = []
    faults: List[Dict[str, Any]] = []
    site: Optional[Dict[str, Any]] = None

    for rel in payload["relationships"]:
        if rel["from_label"] == "Asset" and rel["from_val"] == asset_id:
            tgt = nodes_by_key.get((rel["to_label"], rel["to_val"]))
            if not tgt:
                continue
            tcls = tgt["props"].get("dataClassification")
            if tcls and tcls not in allowed:
                continue
            if rel["type"] == "HAS_PART":
                components.append(tgt["props"])
            elif rel["type"] == "MONITORED_BY":
                sensors.append(tgt["props"])
            elif rel["type"] == "LOCATED_AT":
                site = tgt["props"]
        elif rel["type"] == "AFFECTS_ASSET" and rel["to_val"] == asset_id:
            src = nodes_by_key.get(("FaultEvent", rel["from_val"]))
            if src and src["props"].get("dataClassification", "INTERNAL") in allowed:
                faults.append(src["props"])

    comp_ids = {c["componentId"] for c in components}
    for rel in payload["relationships"]:
        if rel["type"] == "SUPPLIED_BY" and rel["from_val"] in comp_ids:
            sup = nodes_by_key.get(("Supplier", rel["to_val"]))
            if sup and sup["props"].get("dataClassification", "INTERNAL") in allowed:
                suppliers.append(sup["props"])

    return {
        "asset": safe_props,
        "site": site,
        "components": components,
        "suppliers": suppliers,
        "sensors": sensors,
        "fault_events": faults,
        "caller_role": principal["role"].value,
    }


@app.post("/v1/causal-diagnose", tags=["C-RME Reasoning"])
async def causal_diagnose(
    req: CausalDiagnoseRequest,
    principal: Dict[str, Any] = Depends(get_current_principal),
) -> Dict[str, Any]:
    payload = _load_lpg()
    allowed = principal["allowed_classifications"]
    fault_node = next(
        (n for n in payload["nodes"] if n["label"] == "FaultEvent" and n["pk_val"] == req.target_fault_id),
        None,
    )
    if fault_node is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Fault not found: {req.target_fault_id}")
    fcls = fault_node["props"].get("dataClassification", "INTERNAL")
    if fcls not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{principal['role'].value}' cannot access '{fcls}' fault '{req.target_fault_id}'.",
        )

    engine = CausalFaultEngine(payload)
    try:
        diagnosis = engine.diagnose_with_prov(
            target_fault_id=req.target_fault_id,
            mitigated_fault_ids=req.mitigated_fault_ids,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    CAUSAL_DIAGNOSES_TOTAL.inc()
    return diagnosis


@app.post("/v1/maintenance-plan", tags=["C-RME Reasoning"])
async def maintenance_plan(
    req: MaintenancePlanRequest,
    principal: Dict[str, Any] = Depends(require_roles(Role.ENGINEER, Role.AUDITOR, Role.ADMIN)),
) -> Dict[str, Any]:
    payload = _load_lpg()
    engine = CausalFaultEngine(payload)
    options: List[Dict[str, Any]] = []
    for inv in engine.interventions.values():
        tf = inv.get("target_fault")
        if not tf:
            continue
        sim = engine.simulate_counterfactual([tf], target_fault_id=req.target_fault_id)
        options.append(
            {
                "intervention_id": inv["interventionId"],
                "label": inv["label"],
                "target_fault": tf,
                "target_component": inv.get("targetComponent"),
                "cost_usd": sim["estimated_cost_usd"],
                "relative_risk_reduction_pct": sim["relative_risk_reduction_pct"],
                "risk_adjusted_savings_usd": sim["risk_adjusted_savings_usd"],
                "risk_adjusted_roi_multiple": sim["risk_adjusted_roi_multiple"],
            }
        )
    options.sort(key=lambda o: o["relative_risk_reduction_pct"], reverse=True)

    sync_preview = (
        run_sync(dry_run=True, write_reports=False)
        if req.include_bpmn_sync_preview
        else None
    )
    return {
        "requested_by": principal["sub"],
        "role": principal["role"].value,
        "target_fault_id": req.target_fault_id,
        "recommended_interventions": options,
        "bpmn_sync_dry_run": sync_preview["summary"] if sync_preview else None,
    }


@app.post("/v1/schema-compile", tags=["Compiler"])
async def schema_compile(
    principal: Dict[str, Any] = Depends(require_roles(Role.ENGINEER, Role.ADMIN)),
) -> Dict[str, Any]:
    report = synthesize_all()
    emit_openlineage_event(
        job_name="schema_compile_api",
        event_type="COMPLETE",
        inputs=["compiler/specs/*"],
        outputs=["compiler/generated/*"],
    )
    return {"triggered_by": principal["sub"], "report": report}


@app.post("/v1/partner-export", tags=["Security & Governance"])
async def partner_export(
    req: PartnerExportRequest,
    principal: Dict[str, Any] = Depends(require_roles(Role.AUDITOR, Role.ADMIN)),
) -> Dict[str, Any]:
    payload = _load_lpg()
    export_doc = sanitize_lpg_export(
        payload,
        audience=req.audience,
        pseudonymize_suppliers=req.pseudonymize_suppliers,
    )
    PARTNER_EXPORTS_TOTAL.labels(audience=req.audience).inc()
    emit_openlineage_event(
        job_name=f"partner_export_{req.audience.lower()}",
        event_type="COMPLETE",
        inputs=["data/graphs/lpg_payload.json"],
        outputs=[f"api:/v1/partner-export?audience={req.audience}"],
    )
    return {"requested_by": principal["sub"], "export": export_doc}


@app.post("/v1/nl2query", tags=["Retrieval"])
async def nl2query(
    req: NL2QueryRequest,
    _principal: Dict[str, Any] = Depends(get_current_principal),
) -> Dict[str, Any]:
    try:
        return translate_and_execute(req.question, execute_sparql=req.execute_sparql)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@app.post("/v1/graphrag", tags=["Retrieval"])
async def graphrag(
    req: GraphRAGRequest,
    principal: Dict[str, Any] = Depends(get_current_principal),
) -> Dict[str, Any]:
    rag = HybridMaintenanceGraphRAG()
    return rag.query(
        question=req.question,
        top_k=req.top_k,
        max_hops=req.max_hops,
        allowed_tiers=principal["allowed_classifications"],
    )