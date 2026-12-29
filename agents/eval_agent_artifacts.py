"""Evaluates Ontology Authoring Agent proposals across all 4 manuals + 1 corrupted negative gate test.

Writes generated PR artifacts to agents/generated_prs/ and persists
reports/agent_authoring_report.json and reports/agent_authoring_report.md.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.ontology_author_agent import (
    author_from_manual,
    extract_manual_proposal,
    validate_proposal,
)

ROOT = Path(__file__).resolve().parent.parent
MANUALS_DIR = Path(__file__).resolve().parent / "raw_manuals"
PRS_DIR = Path(__file__).resolve().parent / "generated_prs"
REPORTS_DIR = ROOT / "reports"


def evaluate_all_manuals(
    manuals_dir: Path = MANUALS_DIR,
    prs_dir: Path = PRS_DIR,
    reports_dir: Path = REPORTS_DIR,
) -> Dict[str, Any]:
    manual_files = sorted(manuals_dir.glob("*.md"))
    evaluations: List[Dict[str, Any]] = []
    for mf in manual_files:
        pr_out = prs_dir / mf.stem
        ev = author_from_manual(mf, out_dir=pr_out)
        evaluations.append(ev)

    # Negative corrupted PR proposal test: must be REJECT_PR
    base_prop = copy.deepcopy(extract_manual_proposal(manuals_dir / "pump_p401_manual.md"))
    base_prop["manual_file"] = "corrupted_negative_manual.md"
    base_prop["proposed_classes"].append(
        {
            "curie": "ind:BadContinuantFault",
            "local_name": "BadContinuantFault",
            "parent_curie": "ind:FaultEvent",
            "extra_parents": ["bfo:BFO_0000002"],
            "label_en": "Invalid Disjoint Fault",
            "comment": "Deliberately violates continuant/occurrent disjointness.",
        }
    )
    base_prop["extracted_faults"].append(
        {
            "fault_id": "FLT-BAD-SELF",
            "fault_type": "FaultEvent",
            "causal_probability": 1.35,
            "severity": "HIGH",
            "confidence_score": 0.40,
            "source_span": "Corrupted claim missing citation.",
            "omit_citation": True,
        }
    )
    base_prop["extracted_causal_edges"].append(
        {"source": "FLT-BAD-SELF", "target": "FLT-BAD-SELF", "weight": 0.9, "mechanism": "Invalid loop"}
    )
    negative_eval = validate_proposal(base_prop, out_dir=None)

    approved = sum(1 for e in evaluations if e["pr_decision"] == "APPROVE_PR")
    neg_blocked = negative_eval["pr_decision"] == "REJECT_PR"

    totals = {
        "proposed_classes": sum(e["stats"]["proposed_classes"] for e in evaluations),
        "proposed_properties": sum(e["stats"]["proposed_properties"] for e in evaluations),
        "extracted_faults": sum(e["stats"]["extracted_faults"] for e in evaluations),
        "extracted_causal_edges": sum(e["stats"]["extracted_causal_edges"] for e in evaluations),
        "tbox_triples": sum(e["stats"]["tbox_triples"] for e in evaluations),
        "abox_triples": sum(e["stats"]["abox_triples"] for e in evaluations),
    }

    report: Dict[str, Any] = {
        "status": "PASS" if approved == len(manual_files) and neg_blocked else "FAIL",
        "manuals_processed": len(manual_files),
        "proposals_approved": approved,
        "negative_control_rejected": neg_blocked,
        "totals": totals,
        "evaluations": evaluations,
        "negative_control": negative_eval,
    }

    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "agent_authoring_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    md = [
        "# Ontology Authoring Agent Evaluation Report",
        "",
        f"- **Status:** `{report['status']}`",
        f"- **Valid manuals approved:** `{approved}/{len(manual_files)}`",
        f"- **Corrupted negative PR rejected:** `{neg_blocked}`",
        f"- **Total diff synthesized:** `{totals['proposed_classes']}` classes, `{totals['proposed_properties']}` properties, `{totals['extracted_faults']}` fault events, `{totals['extracted_causal_edges']}` causal edges (`{totals['tbox_triples']}` TBox + `{totals['abox_triples']}` ABox triples)",
        "",
        "| Manual | Asset | Decision | Classes | Props | Faults | Causal Edges | SHACL | Disjoint | CQs |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for e in evaluations:
        ch = e["checks"]
        md.append(
            f"| `{e['manual_file']}` | `{e['asset_id']}` | `{e['pr_decision']}` | "
            f"{e['stats']['proposed_classes']} | {e['stats']['proposed_properties']} | "
            f"{e['stats']['extracted_faults']} | {e['stats']['extracted_causal_edges']} | "
            f"{ch['shacl_gate']['passed']} | {ch['disjointness_check']['passed']} | {ch['sparql_cqs']['passed']} |"
        )
    neg_ch = negative_eval["checks"]
    md.extend(
        [
            f"| *Negative control (`corrupted_negative_manual.md`)* | `{negative_eval['asset_id']}` | `{negative_eval['pr_decision']}` | "
            f"{negative_eval['stats']['proposed_classes']} | {negative_eval['stats']['proposed_properties']} | "
            f"{negative_eval['stats']['extracted_faults']} | {negative_eval['stats']['extracted_causal_edges']} | "
            f"{neg_ch['shacl_gate']['passed']} | {neg_ch['disjointness_check']['passed']} | {neg_ch['sparql_cqs']['passed']} |",
            "",
        ]
    )
    (reports_dir / "agent_authoring_report.md").write_text("\n".join(md), encoding="utf-8")
    return report


if __name__ == "__main__":
    res = evaluate_all_manuals()
    print(json.dumps({k: v for k, v in res.items() if k != "evaluations"}, indent=2))
    sys.exit(0 if res["status"] == "PASS" else 1)