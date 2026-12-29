"""Modular tests for Kafka streaming telemetry SHACL gate & MongoDB/NoSQL mapper."""

from __future__ import annotations

from pipelines.nosql.mongo_document_mapper import map_mongo_documents, run_mongo_mapper
from pipelines.streaming.kafka_telemetry_consumer import run_consumer


def test_kafka_replay_accepts_valid_and_quarantines_invalid_with_rule_codes() -> None:
    res = run_consumer()
    assert res["mode"] == "ci_replay"
    assert res["total_events"] == 7
    assert res["accepted_count"] == 4
    assert res["quarantined_count"] == 3
    assert "OBS-KAFKA-401-01" in res["accepted_ids"]
    assert "FLT-KAFKA-01" in res["accepted_ids"]

    by_id = {q["event_id"]: q["rule_codes"] for q in res["quarantined_events"]}
    assert by_id["OBS-KAFKA-BAD-UNIT"] == ["IND-07"]
    assert by_id["OBS-KAFKA-BAD-OBS"] == ["IND-08"]
    assert by_id["FLT-KAFKA-BAD-LOOP"] == ["IND-11"]


def test_mongo_document_mapper_shacl_valid_and_catches_bad_lei() -> None:
    out = run_mongo_mapper()
    assert out["mode"] == "offline_json_fixture"
    assert out["documents_mapped"] == 2
    assert out["shacl_conforms"] is True
    assert out["lpg_node_count"] == 6
    assert out["lpg_relationship_count"] == 4

    bad_doc = [
        {
            "_id": "bad_doc",
            "canonical_asset_id": "AST-DE-401",
            "asset_class": "PumpAsset",
            "label": "Pump P-401",
            "site_code": "SITE-DE-01",
            "criticality_score": 0.9,
            "mtbf_hours": 1000.0,
            "mttr_hours": 5.0,
            "data_classification": "INTERNAL",
            "freshness_timestamp": "2026-12-29T09:00:00Z",
            "components": [
                {
                    "component_id": "CMP-BAD",
                    "label": "Bad Bearing",
                    "supplier_id": "SUP-BAD",
                    "supplier_name": "Bad Supplier",
                    "supplier_lei": "BAD_LEI",
                }
            ],
        }
    ]
    try:
        map_mongo_documents(bad_doc, validate_shacl=True)
    except ValueError as exc:
        assert "IND-10" in str(exc)
    else:
        raise AssertionError("Expected SHACL failure [IND-10] for invalid LEI")


def test_kafka_avro_and_json_schema_contracts() -> None:
    import json
    from pathlib import Path

    sdir = Path(__file__).resolve().parent.parent / "pipelines" / "streaming"
    avsc = json.loads((sdir / "telemetry_event.avsc").read_text(encoding="utf-8"))
    jschema = json.loads((sdir / "telemetry_event.schema.json").read_text(encoding="utf-8"))
    events = json.loads((sdir / "sample_telemetry_events.json").read_text(encoding="utf-8"))

    assert avsc["type"] == "record"
    assert len(jschema["oneOf"]) == 2
    obs_branch = jschema["oneOf"][0]["properties"]["payload"]
    flt_branch = jschema["oneOf"][1]["properties"]["payload"]
    allowed_units = set(obs_branch["properties"]["unit"]["enum"])
    obs_req = set(obs_branch["required"])
    flt_req = set(flt_branch["required"])

    valid_hits = 0
    for ev in events:
        pl = ev["payload"]
        if ev["event_type"] == "TelemetryObservation":
            if obs_req.issubset(pl) and pl["unit"] in allowed_units:
                valid_hits += 1
        elif ev["event_type"] == "CausalFaultEvent":
            if flt_req.issubset(pl) and pl.get("directlyCauses") != pl.get("faultId"):
                valid_hits += 1
    assert valid_hits == 4
