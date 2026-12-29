"""Modular tests for Causal Fault Engine (DAG, root-cause, counterfactuals, PROV-O) & MLOps benchmark."""

from __future__ import annotations

from pathlib import Path

import pytest

from reasoning.causal_fault_engine import CausalFaultEngine
from reasoning.eval_causal_and_mlops import run_benchmark


def test_causal_root_causes_and_dag() -> None:
    engine = CausalFaultEngine.from_lpg_file()
    trace = engine.trace_root_causes("FLT-005")
    assert trace["root_causes"] == ["FLT-001", "FLT-003"]
    assert trace["causal_chain_count"] == 2
    assert trace["causal_chains"][0]["path"] == ["FLT-001", "FLT-002", "FLT-004", "FLT-005"]
    assert 0.65 < trace["baseline_probability"] < 0.75


def test_counterfactual_intervention_reduces_risk() -> None:
    engine = CausalFaultEngine.from_lpg_file()
    single = engine.simulate_counterfactual(["FLT-002"], target_fault_id="FLT-005")
    assert single["post_intervention_target_probability"] < single["baseline_target_probability"]
    assert single["relative_risk_reduction_pct"] > 40.0
    assert single["estimated_cost_usd"] == 1450.0
    assert single["risk_adjusted_roi_multiple"] is not None

    double = engine.simulate_counterfactual(["FLT-002", "FLT-003"], target_fault_id="FLT-005")
    assert double["post_intervention_target_probability"] == 0.0
    assert double["relative_risk_reduction_pct"] == 100.0


def test_prov_o_diagnosis_and_cycle_guard() -> None:
    engine = CausalFaultEngine.from_lpg_file()
    doc = engine.diagnose_with_prov("FLT-005", ["FLT-002"])
    assert "prov:Activity" in doc["prov:wasGeneratedBy"]["@type"]
    assert doc["prov:generatedAtTime"].endswith("Z")

    bad_payload = {
        "nodes": [
            {"label": "FaultEvent", "pk_val": "FLT-X", "props": {"causalProbability": 0.5}},
            {"label": "FaultEvent", "pk_val": "FLT-Y", "props": {"causalProbability": 0.5}},
        ],
        "relationships": [
            {"type": "DIRECTLY_CAUSES", "from_val": "FLT-X", "to_val": "FLT-Y", "props": {}},
            {"type": "DIRECTLY_CAUSES", "from_val": "FLT-Y", "to_val": "FLT-X", "props": {}},
        ],
    }
    with pytest.raises(ValueError, match="acyclic"):
        CausalFaultEngine(bad_payload)


def test_causal_mlops_benchmark_report(tmp_path: Path) -> None:
    rep = run_benchmark(inference_iters=40, extraction_iters=20, reports_dir=tmp_path)
    assert rep["status"] == "PASS"
    ont = rep["extraction_comparison"]["bilingual_skos_extractor"]
    base = rep["extraction_comparison"]["naive_english_keyword_baseline"]
    assert ont["f1"] > base["f1"]
    assert ont["f1"] >= 0.90
    assert (tmp_path / "causal_mlops_benchmark.json").is_file()
    assert (tmp_path / "causal_mlops_benchmark.md").is_file()