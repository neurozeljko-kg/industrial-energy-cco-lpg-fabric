"""Modular tests for Ontology Authoring Agent (4 manuals approved + corrupted negative PR rejected)."""

from __future__ import annotations

import copy
from pathlib import Path

from agents.eval_agent_artifacts import evaluate_all_manuals
from agents.ontology_author_agent import (
    author_from_manual,
    extract_manual_proposal,
    validate_proposal,
)

ROOT = Path(__file__).resolve().parent.parent
MANUALS_DIR = ROOT / "agents" / "raw_manuals"


def test_all_four_manuals_produce_approved_pr_packages(tmp_path: Path) -> None:
    report = evaluate_all_manuals(
        manuals_dir=MANUALS_DIR,
        prs_dir=tmp_path / "prs",
        reports_dir=tmp_path / "reports",
    )
    assert report["status"] == "PASS"
    assert report["manuals_processed"] == 4
    assert report["proposals_approved"] == 4
    assert report["negative_control_rejected"] is True
    assert report["totals"]["proposed_classes"] == 8
    assert report["totals"]["proposed_properties"] == 4

    for mf in sorted(MANUALS_DIR.glob("*.md")):
        pr_dir = tmp_path / "prs" / mf.stem
        assert (pr_dir / "proposal.json").is_file()
        assert (pr_dir / "tbox_diff.ttl").is_file()
        assert (pr_dir / "abox_diff.ttl").is_file()
        assert (pr_dir / "pr_description.md").is_file()

    assert (tmp_path / "reports" / "agent_authoring_report.json").is_file()
    assert (tmp_path / "reports" / "agent_authoring_report.md").is_file()


def test_corrupted_proposal_blocked_by_disjoint_shacl_and_cqs() -> None:
    prop = copy.deepcopy(extract_manual_proposal(MANUALS_DIR / "pump_p401_manual.md"))
    prop["proposed_classes"].append(
        {
            "curie": "ind:BadNode",
            "local_name": "BadNode",
            "parent_curie": "ind:FaultEvent",
            "extra_parents": ["bfo:BFO_0000002"],
            "label_en": "Broken Class",
            "comment": "Inherits disjoint occurrent and continuant.",
        }
    )
    prop["extracted_faults"].append(
        {
            "fault_id": "FLT-BAD-99",
            "fault_type": "FaultEvent",
            "causal_probability": 1.8,
            "severity": "HIGH",
            "confidence_score": 0.3,
            "source_span": "Missing citation claim.",
            "omit_citation": True,
        }
    )
    prop["extracted_causal_edges"].append(
        {"source": "FLT-BAD-99", "target": "FLT-BAD-99", "weight": 0.9, "mechanism": "loop"}
    )

    ev = validate_proposal(prop)
    assert ev["pr_decision"] == "REJECT_PR"
    assert ev["checks"]["disjointness_check"]["passed"] is False
    assert ev["checks"]["shacl_gate"]["passed"] is False
    assert ev["checks"]["sparql_cqs"]["passed"] is False


def test_single_manual_pump_p401_authoring() -> None:
    ev = author_from_manual(MANUALS_DIR / "pump_p401_manual.md")
    assert ev["pr_decision"] == "APPROVE_PR"
    assert ev["checks"]["sparql_cqs"]["details"]["CQ-AG-03_causal_edges_acyclic"] is True