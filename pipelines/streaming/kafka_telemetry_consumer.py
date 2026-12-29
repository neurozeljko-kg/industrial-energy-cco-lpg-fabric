"""Kafka telemetry & fault event consumer with SHACL guardrail gate.

Modes:
  - CI / local replay mode (default): consumes JSON events from sample_telemetry_events.json.
  - Live Kafka mode (when bootstrap_servers is configured and kafka-python is installed).

Every incoming event is mapped to BFO/CCO + SSN/SOSA + QUDT RDF and validated against
rules/industrial_guardrails.shacl.ttl before acceptance into the RDF/LPG staging batch.
Invalid messages are quarantined with exact [IND-XX] SHACL rule codes.
"""

from __future__ import annotations

import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, RDF, RDFS, XSD
from rdflib.namespace import SH

ROOT = Path(__file__).resolve().parent.parent.parent
SHAPES_PATH = ROOT / "rules" / "industrial_guardrails.shacl.ttl"
DEFAULT_SAMPLE = Path(__file__).resolve().parent / "sample_telemetry_events.json"

IND = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#")
ESG = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#")
SOSA = Namespace("http://www.w3.org/ns/sosa/")
QUDT = Namespace("http://qudt.org/schema/qudt/")
UNIT = Namespace("http://qudt.org/vocab/unit/")
EX = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/data#")

UNIT_MAP = {
    "mm/s": UNIT["MilliM-PER-SEC"],
    "degC": UNIT["DEG_C"],
    "A": UNIT["A"],
    "kWh": UNIT["KiloW-HR"],
    "kgCO2e": UNIT["KiloGM-CO2E"],
    "tCO2e": UNIT["TONNE-CO2E"],
}

CLASS_MAP = {
    "PUBLIC": IND.PublicClass,
    "INTERNAL": IND.InternalClass,
    "PARTNER": IND.PartnerClass,
    "CLASSIFIED": IND.ClassifiedClass,
}

CODE_RE = re.compile(r"\[(IND-\d{2})\]")


def _uri_id(raw: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", str(raw).replace("-", "_"))


def _extract_rule_codes(results_graph: Graph) -> List[str]:
    codes: Set[str] = set()
    for res in results_graph.subjects(RDF.type, SH.ValidationResult):
        for msg in results_graph.objects(res, SH.resultMessage):
            for hit in CODE_RE.findall(str(msg)):
                codes.add(hit)
    return sorted(codes)


def event_to_rdf_and_lpg(event: Dict[str, Any]) -> Tuple[Graph, Dict[str, Any]]:
    etype = event.get("event_type", "")
    p = event.get("payload", {})
    g = Graph()
    g.bind("ind", IND)
    g.bind("esg", ESG)
    g.bind("sosa", SOSA)
    g.bind("qudt", QUDT)
    g.bind("unit", UNIT)
    g.bind("ex", EX)

    lpg_batch: Dict[str, Any] = {"nodes": [], "relationships": []}

    if etype == "TelemetryObservation":
        obs_id = p["obsId"]
        obs_uri = EX[_uri_id(obs_id)]
        res_uri = EX[f"RES_{_uri_id(obs_id)}"]
        sen_uri = EX[_uri_id(p["sensorId"])]
        ast_uri = EX[_uri_id(p["canonicalAssetId"])]

        unit_raw = str(p.get("unit", ""))
        unit_uri = UNIT_MAP.get(unit_raw, EX[f"UnapprovedUnit_{_uri_id(unit_raw)}"])

        g.add((res_uri, RDF.type, SOSA.Result))
        g.add((res_uri, RDF.type, QUDT.QuantityValue))
        if p.get("numericValue") is not None:
            g.add((res_uri, QUDT.numericValue, Literal(Decimal(str(p["numericValue"])), datatype=XSD.decimal)))
        if unit_raw:
            g.add((res_uri, QUDT.unit, unit_uri))

        g.add((obs_uri, RDF.type, SOSA.Observation))
        g.add((obs_uri, SOSA.madeBySensor, sen_uri))
        g.add((obs_uri, SOSA.hasFeatureOfInterest, ast_uri))
        if p.get("observableProperty"):
            g.add((obs_uri, SOSA.observedProperty, ESG[p["observableProperty"]]))
        if p.get("resultTime"):
            g.add((obs_uri, SOSA.resultTime, Literal(p["resultTime"], datatype=XSD.dateTime)))
        g.add((obs_uri, SOSA.hasResult, res_uri))

        lpg_batch["nodes"].append(
            {
                "label": "Observation",
                "pk_key": "obsId",
                "pk_val": obs_id,
                "props": {
                    "obsId": obs_id,
                    "observableProperty": p.get("observableProperty", ""),
                    "numericValue": float(p["numericValue"]) if p.get("numericValue") is not None else None,
                    "unit": unit_raw,
                    "resultTime": p.get("resultTime", ""),
                    "sourceChannel": p.get("sourceChannel", "kafka"),
                },
            }
        )
        lpg_batch["relationships"].append(
            {
                "type": "PRODUCED_OBSERVATION",
                "from_label": "Sensor",
                "from_key": "sensorId",
                "from_val": p["sensorId"],
                "to_label": "Observation",
                "to_key": "obsId",
                "to_val": obs_id,
                "props": {"topic": event.get("topic", "")},
            }
        )
        return g, lpg_batch

    if etype == "CausalFaultEvent":
        fid = p["faultId"]
        furi = EX[_uri_id(fid)]
        cit_uri = EX[f"CIT_{_uri_id(fid)}"]
        doc_id = p.get("sourceDoc", "DOC-P401")
        doc_uri = EX[_uri_id(doc_id)]

        g.add((doc_uri, RDF.type, ESG.SourceDocument))
        g.add((furi, RDF.type, IND.FaultEvent))
        if p.get("faultType"):
            g.add((furi, RDF.type, IND[p["faultType"]]))
        g.add((furi, RDFS.label, Literal(p.get("label", fid), lang="en")))
        if p.get("causalProbability") is not None:
            g.add(
                (furi, IND.causalProbability, Literal(Decimal(str(p["causalProbability"])), datatype=XSD.decimal))
            )
        if p.get("canonicalAssetId"):
            g.add((furi, IND.affectsAsset, EX[_uri_id(p["canonicalAssetId"])]))
        if p.get("dataClassification") in CLASS_MAP:
            g.add((furi, IND.hasDataClassification, CLASS_MAP[p["dataClassification"]]))
        if p.get("directlyCauses"):
            g.add((furi, IND.directlyCauses, EX[_uri_id(p["directlyCauses"])]))

        g.add((furi, ESG.hasCitation, cit_uri))
        g.add((cit_uri, RDF.type, ESG.ClaimCitation))
        if p.get("confidenceScore") is not None:
            g.add(
                (cit_uri, ESG.confidenceScore, Literal(Decimal(str(p["confidenceScore"])), datatype=XSD.decimal))
            )
        if p.get("sourceSpan"):
            g.add((cit_uri, ESG.sourceSpan, Literal(p["sourceSpan"])))
        g.add((cit_uri, ESG.citesDocument, doc_uri))
        g.add((cit_uri, ESG.extractionModel, Literal("kafka-stream-consumer-v1")))

        lpg_batch["nodes"].append(
            {
                "label": "FaultEvent",
                "pk_key": "faultId",
                "pk_val": fid,
                "props": {
                    "faultId": fid,
                    "faultType": p.get("faultType", "FaultEvent"),
                    "label": p.get("label", fid),
                    "causalProbability": float(p.get("causalProbability", 0.0)),
                    "severity": p.get("severity", "MEDIUM"),
                    "occurredAt": p.get("occurredAt", ""),
                    "dataClassification": p.get("dataClassification", "INTERNAL"),
                },
            }
        )
        lpg_batch["relationships"].append(
            {
                "type": "AFFECTS_ASSET",
                "from_label": "FaultEvent",
                "from_key": "faultId",
                "from_val": fid,
                "to_label": "Asset",
                "to_key": "canonicalAssetId",
                "to_val": p["canonicalAssetId"],
                "props": {},
            }
        )
        return g, lpg_batch

    raise ValueError(f"Unsupported Kafka event_type: '{etype}'")


def process_event_batch(
    events: List[Dict[str, Any]],
    shapes_path: Path = SHAPES_PATH,
) -> Dict[str, Any]:
    shapes_g = Graph().parse(shapes_path, format="turtle")
    accepted_rdf = Graph()
    accepted_lpg_nodes: List[Dict[str, Any]] = []
    accepted_lpg_rels: List[Dict[str, Any]] = []
    accepted_ids: List[str] = []
    quarantined: List[Dict[str, Any]] = []

    for event in events:
        payload = event.get("payload", {})
        eid = payload.get("obsId") or payload.get("faultId") or "unknown"
        event_g, lpg_batch = event_to_rdf_and_lpg(event)
        conforms, results_g, report_txt = validate(
            event_g, shacl_graph=shapes_g, inference="none", abort_on_first=False
        )
        if conforms:
            accepted_rdf += event_g
            accepted_lpg_nodes.extend(lpg_batch["nodes"])
            accepted_lpg_rels.extend(lpg_batch["relationships"])
            accepted_ids.append(eid)
        else:
            quarantined.append(
                {
                    "event_id": eid,
                    "event_type": event.get("event_type"),
                    "topic": event.get("topic"),
                    "rule_codes": _extract_rule_codes(results_g),
                    "reason_excerpt": report_txt.splitlines()[0] if report_txt else "SHACL validation failure",
                }
            )

    return {
        "status": "PASS",
        "total_events": len(events),
        "accepted_count": len(accepted_ids),
        "quarantined_count": len(quarantined),
        "accepted_ids": accepted_ids,
        "quarantined_events": quarantined,
        "accepted_rdf_triples": len(accepted_rdf),
        "accepted_lpg_nodes": accepted_lpg_nodes,
        "accepted_lpg_relationships": accepted_lpg_rels,
    }


def run_consumer(
    sample_path: Path = DEFAULT_SAMPLE,
    bootstrap_servers: Optional[str] = None,
    max_messages: int = 50,
) -> Dict[str, Any]:
    servers = bootstrap_servers or os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "").strip()
    if servers:
        try:
            from kafka import KafkaConsumer  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Install kafka-python to consume from a live Kafka broker.") from exc
        consumer = KafkaConsumer(
            bootstrap_servers=servers.split(","),
            auto_offset_reset="earliest",
            consumer_timeout_ms=3000,
            value_deserializer=lambda b: json.loads(b.decode("utf-8")),
        )
        consumer.subscribe(pattern=r"^plant\..*")
        events: List[Dict[str, Any]] = []
        for msg in consumer:
            events.append(msg.value)
            if len(events) >= max_messages:
                break
        consumer.close()
        result = process_event_batch(events)
        result["mode"] = "live_kafka"
        return result

    events = json.loads(sample_path.read_text(encoding="utf-8"))
    result = process_event_batch(events)
    result["mode"] = "ci_replay"
    return result


if __name__ == "__main__":
    summary = run_consumer()
    printable = {k: v for k, v in summary.items() if k not in {"accepted_lpg_nodes", "accepted_lpg_relationships"}}
    print(json.dumps(printable, indent=2))
    sys.exit(0)