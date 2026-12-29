"""Observability stack: structured JSON logging, Prometheus metrics, OpenTelemetry tracing & OpenLineage emitter."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

ROOT = Path(__file__).resolve().parent.parent
LINEAGE_LOG = ROOT / "data" / "exports" / "openlineage_events.jsonl"

# Dedicated Prometheus registry avoids duplicate registration during pytest reloads
METRICS_REGISTRY = CollectorRegistry()
HTTP_REQUESTS_TOTAL = Counter(
    "industrial_fabric_http_requests_total",
    "Total HTTP requests served by the Industrial KG Fabric API.",
    ["method", "endpoint", "status"],
    registry=METRICS_REGISTRY,
)
HTTP_LATENCY_SECONDS = Histogram(
    "industrial_fabric_http_request_duration_seconds",
    "HTTP request latency histogram in seconds.",
    ["endpoint"],
    registry=METRICS_REGISTRY,
)
CAUSAL_DIAGNOSES_TOTAL = Counter(
    "industrial_fabric_causal_diagnoses_total",
    "Total C-RME causal root-cause diagnoses executed.",
    registry=METRICS_REGISTRY,
)
PARTNER_EXPORTS_TOTAL = Counter(
    "industrial_fabric_partner_exports_total",
    "Total sanitized partner/public exports generated.",
    ["audience"],
    registry=METRICS_REGISTRY,
)
GRAPH_NODES_GAUGE = Gauge(
    "industrial_fabric_kg_nodes",
    "Canonical LPG node count loaded in the fabric.",
    registry=METRICS_REGISTRY,
)
GRAPH_RELS_GAUGE = Gauge(
    "industrial_fabric_kg_relationships",
    "Canonical LPG relationship count loaded in the fabric.",
    registry=METRICS_REGISTRY,
)


def init_tracer(service_name: str = "industrial-energy-cco-lpg-fabric") -> trace.Tracer:
    if not isinstance(trace.get_tracer_provider(), TracerProvider):
        resource = Resource.create({"service.name": service_name, "service.version": "1.1.0"})
        provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)


def get_json_logger(name: str = "industrial_fabric") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def log_json_event(logger: logging.Logger, event: str, **fields: Any) -> Dict[str, Any]:
    record = {
        "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "event": event,
        **fields,
    }
    logger.info(json.dumps(record))
    return record


def emit_openlineage_event(
    job_name: str,
    event_type: str = "COMPLETE",
    inputs: Optional[List[str]] = None,
    outputs: Optional[List[str]] = None,
    run_id: Optional[str] = None,
    lineage_path: Path = LINEAGE_LOG,
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    evt = {
        "eventType": event_type,
        "eventTime": ts,
        "run": {"runId": run_id or str(uuid.uuid4())},
        "job": {
            "namespace": "industrial-energy-cco-lpg-fabric",
            "name": job_name,
        },
        "inputs": [{"namespace": "industrial-fabric", "name": name} for name in (inputs or [])],
        "outputs": [{"namespace": "industrial-fabric", "name": name} for name in (outputs or [])],
        "producer": "https://github.com/neurozeljko-kg/industrial-energy-cco-lpg-fabric",
        "schemaURL": "https://openlineage.io/spec/2-0-2/OpenLineage.json",
    }
    lineage_path.parent.mkdir(parents=True, exist_ok=True)
    with lineage_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(evt) + "\n")
    return evt


def render_prometheus_metrics() -> tuple[bytes, str]:
    return generate_latest(METRICS_REGISTRY), CONTENT_TYPE_LATEST