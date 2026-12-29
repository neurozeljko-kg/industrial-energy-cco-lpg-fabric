"""Modular tests for Cross-Product Asset ER (Delta Lake), ESG/RDF-star graph build, VKG/OBDA/RML & Partner Anonymizer."""

from __future__ import annotations

import json
from pathlib import Path

from rdflib import Graph

from ingestion.cross_product_er.asset_er_pipeline import run_asset_er
from ingestion.external_federation.build_federated_kg import build_all
from security.partner_anonymizer import run_anonymizer_exports, sanitize_lpg_export
from stores.fuseki_loader import inspect_local_artifacts
from stores.neo4j_lpg_loader import load_to_neo4j, validate_lpg_payload

ROOT = Path(__file__).resolve().parent.parent


def test_cross_product_asset_er_and_delta(tmp_path: Path) -> None:
    res = run_asset_er(
        delta_dir=tmp_path / "delta_cad",
        parquet_path=tmp_path / "canonical_assets.parquet",
        resolved_path=tmp_path / "resolved.json",
    )
    assert res["delta_rows"] == 6
    assert res["resolved_count"] == 6
    assert res["recall_proxy"] == 1.0
    ids = {a["canonical_asset_id"] for a in res["assets"]}
    assert ids == {"AST-DE-401", "AST-DE-402", "AST-CN-310", "AST-CN-311", "AST-CZ-900", "AST-CZ-901"}


def test_federated_kg_rdfstar_and_lpg_payload() -> None:
    summary = build_all(validate_shacl=True)
    assert summary["status"] == "PASS"
    assert summary["shacl_conforms"] is True
    assert summary["rdfstar_statements"] == 4
    assert summary["lpg_nodes"] == 54
    assert summary["lpg_relationships"] == 60

    kg_path = ROOT / "data" / "graphs" / "industrial_kg.ttl"
    assert len(Graph().parse(kg_path, format="turtle")) >= 200

    star_txt = (ROOT / "data" / "graphs" / "industrial_kg_rdfstar.ttls").read_text(encoding="utf-8")
    assert star_txt.count("<<") == 4


def test_vkg_obda_and_rml_artifacts_valid() -> None:
    sql_txt = (ROOT / "ingestion" / "vkg_obda" / "postgres_schema.sql").read_text(encoding="utf-8")
    assert "CREATE EXTENSION IF NOT EXISTS vector" in sql_txt
    assert "manual_chunks" in sql_txt
    assert "vector(384)" in sql_txt

    obda_txt = (ROOT / "ingestion" / "vkg_obda" / "industrial_vkg.obda").read_text(encoding="utf-8")
    assert "[PrefixDeclaration]" in obda_txt
    assert "[MappingDeclaration]" in obda_txt
    assert "industrial-assets-mapping" in obda_txt

    rml_g = Graph().parse(ROOT / "ingestion" / "vkg_obda" / "rml_mapping.ttl", format="turtle")
    assert len(rml_g) >= 20


def test_partner_and_public_anonymizer_zero_leak() -> None:
    audit = run_anonymizer_exports()
    assert audit["status"] == "PASS"
    assert audit["partner_tier"]["zero_leak_audit"]["passed"] is True
    assert audit["public_tier"]["zero_leak_audit"]["passed"] is True

    payload = json.loads((ROOT / "data" / "graphs" / "lpg_payload.json").read_text(encoding="utf-8"))
    partner_doc = sanitize_lpg_export(payload, audience="PARTNER", pseudonymize_suppliers=True)
    partner_blob = json.dumps(partner_doc)
    for forbidden in (
        "AST-CZ-900",
        "SITE-CZ-01",
        "SUP-CZ-01",
        "CMP-BLD-900",
        "SNS-VIB-900",
        "WO-1003",
        "ownerEmail",
        "internalCostUsd",
        "classifiedNote",
        "Dual-use high-output",
    ):
        assert forbidden not in partner_blob, f"Forbidden value leaked into PARTNER export: {forbidden}"

    # Verify AST-CN-310 (PARTNER) and AST-CN-311 (PUBLIC) remain available
    kept_ids = {n["pk_val"] for n in partner_doc["nodes"] if n["label"] == "Asset"}
    assert kept_ids == {"AST-CN-310", "AST-CN-311", "AST-CZ-901"}


def test_loaders_offline_validation() -> None:
    payload = json.loads((ROOT / "data" / "graphs" / "lpg_payload.json").read_text(encoding="utf-8"))
    val = validate_lpg_payload(payload)
    assert val["valid"] is True
    assert val["bad_labels"] == []
    assert val["bad_rels"] == []

    neo4j_dry = load_to_neo4j(dry_run=True)
    assert neo4j_dry["status"] == "PASS"

    fuseki_counts = inspect_local_artifacts()
    assert fuseki_counts["data/graphs/industrial_kg_rdfstar.ttls"] == 4