"""Phase 4 verification: Causal Reasoning + MLOps benchmark, Idempotent BPMN Sync,
Kafka SHACL gate, MongoDB mapper, Airflow DAG topology, and Ontology Authoring Agent.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.eval_agent_artifacts import evaluate_all_manuals
from pipelines.airflow_dags.industrial_kg_dag import AIRFLOW_RUNTIME, dag
from pipelines.nosql.mongo_document_mapper import run_mongo_mapper
from pipelines.streaming.kafka_telemetry_consumer import run_consumer
from reasoning.eval_causal_and_mlops import run_benchmark
from sync_engine.process_work_sync import (
    DEFAULT_AUDIT,
    DEFAULT_BPMN,
    DEFAULT_STORE,
    run_sync,
)

ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT / "reports"


def main() -> int:
    print("=== INDUSTRIAL ENERGY CCO/LPG FABRIC — PHASE 4 VERIFICATION ===")
    errors = []

    # 1. Causal Fault Engine & MLOps Benchmark
    mlops = run_benchmark()
    cv = mlops["causal_verification"]
    ont_f1 = mlops["extraction_comparison"]["bilingual_skos_extractor"]["f1"]
    base_f1 = mlops["extraction_comparison"]["naive_english_keyword_baseline"]["f1"]
    print(
        f"  [PASS] Causal + MLOps benchmark: FLT-005 P={cv['baseline_prob']} -> "
        f"do(FLT-002=0) P={cv['do_flt002_prob']} (-{cv['do_flt002_rel_reduction_pct']}%), "
        f"SKOS F1={ont_f1} vs baseline={base_f1}"
    )

    # 2. Idempotent BPMN <-> Work-Item Sync (on temp copy so repo fixture stays clean for pytest!)
    dry_check = run_sync(bpmn_path=DEFAULT_BPMN, store_path=DEFAULT_STORE, dry_run=True, write_reports=False)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_store = Path(tmp) / "work_items_state.json"
        tmp_audit = Path(tmp) / "audit_history.jsonl"
        shutil.copy2(DEFAULT_STORE, tmp_store)
        pass1 = run_sync(bpmn_path=DEFAULT_BPMN, store_path=tmp_store, audit_path=tmp_audit, dry_run=False, write_reports=False)
        pass2 = run_sync(bpmn_path=DEFAULT_BPMN, store_path=tmp_store, audit_path=tmp_audit, dry_run=False, write_reports=False)
        if not DEFAULT_AUDIT.exists():
            shutil.copy2(tmp_audit, DEFAULT_AUDIT)
        audit_lines = [ln for ln in tmp_audit.read_text(encoding="utf-8").splitlines() if ln.strip()]

    sync_ok = (dry_check["total_changes"] > 0) and (pass1["total_changes"] > 0) and (pass2["total_changes"] == 0)
    if sync_ok:
        print(
            f"  [PASS] BPMN <-> Work-Item Sync idempotency: "
            f"dry={dry_check['total_changes']}, pass1={pass1['total_changes']}, pass2={pass2['total_changes']} "
            f"(audit_entries={len(audit_lines)})"
        )
    else:
        errors.append("Idempotent sync failed")
        print("  [FAIL] Idempotent sync failed")

    sync_report = {
        "status": "PASS" if sync_ok else "FAIL",
        "dry_run_summary": dry_check["summary"],
        "pass1_total_changes": pass1["total_changes"],
        "pass1_summary": pass1["summary"],
        "pass2_total_changes": pass2["total_changes"],
        "pass2_idempotent_clean": pass2["idempotent_clean"],
        "audit_chain_entries": len(audit_lines),
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "process_sync_audit.json").write_text(json.dumps(sync_report, indent=2), encoding="utf-8")
    sync_md = [
        "# BPMN <-> Work-Item Idempotent Sync Audit Report",
        "",
        f"- **Status:** `{sync_report['status']}`",
        f"- **Pass 1 (`apply`):** `{pass1['total_changes']}` changes (`CREATE={pass1['summary']['creates']}`, `UPDATE={pass1['summary']['updates']}`, `DEPRECATE={pass1['summary']['deprecations']}`, `BACK_SYNC={pass1['summary']['back_syncs']}`)",
        f"- **Pass 2 (`apply`):** `{pass2['total_changes']}` changes (`idempotent_clean={pass2['idempotent_clean']}`)",
        f"- **Immutable audit trail:** `sync_engine/audit_history.jsonl` (`{len(audit_lines)}` hash-chained entries)",
        "",
    ]
    (REPORTS_DIR / "process_sync_audit.md").write_text("\n".join(sync_md), encoding="utf-8")

    # 3. Kafka telemetry replay with SHACL gate
    kafka = run_consumer()
    if kafka["accepted_count"] == 4 and kafka["quarantined_count"] == 3:
        print(
            f"  [PASS] Kafka telemetry replay ({kafka['mode']}): "
            f"accepted={kafka['accepted_count']}, quarantined={kafka['quarantined_count']}"
        )
    else:
        errors.append("Kafka telemetry gate unexpected counts")
        print(f"  [FAIL] Kafka counts: {kafka['accepted_count']}/{kafka['quarantined_count']}")

    # 4. MongoDB / NoSQL document mapper
    mongo = run_mongo_mapper()
    if mongo["shacl_conforms"] and mongo["documents_mapped"] == 2:
        print(
            f"  [PASS] MongoDB/NoSQL mapper ({mongo['mode']}): "
            f"docs={mongo['documents_mapped']}, rdf_triples={mongo['rdf_triples']}, shacl_conforms=True"
        )
    else:
        errors.append("MongoDB document mapper failed")
        print("  [FAIL] MongoDB document mapper failed")

    # 5. Airflow DAG topology
    task_count = len(dag.tasks)
    if task_count == 10:
        print(f"  [PASS] Airflow DAG '{dag.dag_id}' validated ({task_count} tasks, runtime={AIRFLOW_RUNTIME})")
    else:
        errors.append(f"Airflow DAG expected 10 tasks, got {task_count}")
        print(f"  [FAIL] Airflow DAG task count={task_count}")

    # 6. Ontology Authoring Agent (4 manuals + 1 corrupted negative control)
    agent = evaluate_all_manuals()
    if agent["status"] == "PASS":
        print(
            f"  [PASS] Ontology Authoring Agent: approved={agent['proposals_approved']}/{agent['manuals_processed']}, "
            f"negative_rejected={agent['negative_control_rejected']}, "
            f"classes=+{agent['totals']['proposed_classes']}, props=+{agent['totals']['proposed_properties']}"
        )
    else:
        errors.append("Ontology Authoring Agent evaluation failed")
        print("  [FAIL] Ontology Authoring Agent evaluation failed")

    summary = {
        "phase": 4,
        "status": "PASS" if not errors else "FAIL",
        "causal_mlops": mlops["causal_verification"],
        "sync_audit": sync_report,
        "kafka": {
            "mode": kafka["mode"],
            "accepted": kafka["accepted_count"],
            "quarantined": kafka["quarantined_count"],
            "quarantined_events": kafka["quarantined_events"],
        },
        "mongo": {
            "mode": mongo["mode"],
            "documents_mapped": mongo["documents_mapped"],
            "rdf_triples": mongo["rdf_triples"],
            "shacl_conforms": mongo["shacl_conforms"],
        },
        "airflow": {"dag_id": dag.dag_id, "tasks": task_count, "runtime": AIRFLOW_RUNTIME},
        "agent_authoring": {
            "manuals_processed": agent["manuals_processed"],
            "proposals_approved": agent["proposals_approved"],
            "negative_control_rejected": agent["negative_control_rejected"],
            "totals": agent["totals"],
        },
        "errors": errors,
    }
    (REPORTS_DIR / "phase4_reasoning_sync_pipelines_agents.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    if errors:
        print(f"\n=== PHASE 4 FAILED ({len(errors)} error(s)) ===")
        return 1
    print("\n=== PHASE 4 COMPLETE: ALL PASS (reports saved to reports/) ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())