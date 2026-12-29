"""Unit & artifact verification tests for the Multi-Spec Compiler."""

from __future__ import annotations

import json
from pathlib import Path

from rdflib import Graph, OWL, RDF, SH

from compiler.canonical_synthesizer import build_canonical_ir, synthesize_all

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "compiler" / "generated"
REPORTS_DIR = ROOT / "reports"


def test_canonical_ir_merges_all_four_specs() -> None:
    ir = build_canonical_ir()
    summary = ir["specs_summary"]
    assert summary["odata_v4"]["entities"] == 5
    assert summary["openapi_3_1"]["endpoints"] == 4
    assert summary["asyncapi_3_0"]["channels"] == 3
    assert summary["archimate_xmi"]["relationships"] == 8

    entities = ir["entities"]
    assert len(entities) == 15
    assert set(entities["EquipmentAsset"]["sources"]) == {
        "odata_v4",
        "openapi_3_1",
        "archimate_xmi",
    }
    assert set(entities["MaintenanceOrder"]["sources"]) == {"odata_v4", "openapi_3_1"}
    assert set(entities["CausalFaultEvent"]["sources"]) == {
        "asyncapi_3_0",
        "archimate_xmi",
    }


def test_synthesize_all_outputs_valid_artifacts_and_reports(tmp_path: Path) -> None:
    out_dir = tmp_path / "generated"
    rep_dir = tmp_path / "reports"
    report = synthesize_all(out_dir=out_dir, reports_dir=rep_dir)
    assert report["status"] == "PASS"

    owl_g = Graph().parse(out_dir / "synthesized_ontology.ttl", format="turtle")
    assert len(set(owl_g.subjects(RDF.type, OWL.Class))) == 15

    shacl_g = Graph().parse(out_dir / "synthesized_shapes.shacl.ttl", format="turtle")
    assert len(set(shacl_g.subjects(RDF.type, SH.NodeShape))) == 9

    ctx = json.loads((out_dir / "synthesized_context.jsonld").read_text(encoding="utf-8"))
    assert "@context" in ctx
    assert "EquipmentAsset" in ctx["@context"]
    assert "canonicalAssetId" in ctx["@context"]

    ddl = (out_dir / "neo4j_lpg_n10s_ddl.cypher").read_text(encoding="utf-8")
    assert "CREATE CONSTRAINT" in ddl
    assert "n10s.graphconfig.init" in ddl

    gremlin_map = json.loads((out_dir / "gremlin_schema_map.json").read_text(encoding="utf-8"))
    assert len(gremlin_map["vertices"]) == 15
    assert len(gremlin_map["edges"]) >= 8

    assert (rep_dir / "compiler_synthesis_report.json").is_file()
    assert (rep_dir / "compiler_synthesis_report.md").is_file()


def test_workspace_generated_artifacts_exist() -> None:
    synthesize_all()
    for name in (
        "synthesized_ontology.ttl",
        "synthesized_context.jsonld",
        "synthesized_shapes.shacl.ttl",
        "neo4j_lpg_n10s_ddl.cypher",
        "gremlin_schema_map.json",
    ):
        assert (OUT_DIR / name).is_file(), f"Missing generated artifact: {name}"
    assert (REPORTS_DIR / "compiler_synthesis_report.json").is_file()
    assert (REPORTS_DIR / "compiler_synthesis_report.md").is_file()