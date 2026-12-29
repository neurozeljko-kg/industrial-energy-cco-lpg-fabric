"""Idempotent bidirectional BPMN <-> Jira/ADO Work-Item Sync Engine.

Features:
  - Parses BPMN 2.0 XML tasks and extension metadata.
  - Produces explicit diff plan (CREATE, UPDATE, DEPRECATE, BACK_SYNC_STATUS, NOOP).
  - Supports --dry-run (no mutation to work store or immutable audit log).
  - Guarantees idempotency: a second consecutive --apply run yields 0 changes.
  - Appends hash-chained immutable entries to sync_engine/audit_history.jsonl.
  - Writes reports/process_sync_audit.json and reports/process_sync_audit.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BPMN = Path(__file__).resolve().parent / "source_models" / "safety_inspection_process.bpmn.xml"
DEFAULT_STORE = Path(__file__).resolve().parent / "work_store" / "work_items_state.json"
DEFAULT_AUDIT = Path(__file__).resolve().parent / "audit_history.jsonl"
REPORTS_DIR = ROOT / "reports"

BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
IND_NS = "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#"
NS = {"bpmn": BPMN_NS, "ind": IND_NS}


def _sha256_json(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def parse_bpmn_tasks(bpmn_path: Path) -> List[Dict[str, Any]]:
    tree = ET.parse(bpmn_path)
    root = tree.getroot()
    tasks: List[Dict[str, Any]] = []
    for tag in ("userTask", "serviceTask"):
        for elem in root.findall(f".//bpmn:{tag}", NS):
            step_id = elem.attrib["id"]
            title = elem.attrib.get("name", step_id).strip()
            doc_el = elem.find("bpmn:documentation", NS)
            desc = doc_el.text.strip() if doc_el is not None and doc_el.text else ""
            meta_el = elem.find("bpmn:extensionElements/ind:syncMeta", NS)
            meta = meta_el.attrib if meta_el is not None else {}
            tasks.append(
                {
                    "bpmn_step_id": step_id,
                    "task_type": tag,
                    "work_order_id": meta.get("workOrderId", f"WO-{step_id}"),
                    "asset_id": meta.get("assetId", ""),
                    "title": title,
                    "description": desc,
                    "priority": meta.get("priority", "MEDIUM"),
                    "assignee_role": meta.get("assigneeRole", "ReliabilityEngineer"),
                }
            )
    tasks.sort(key=lambda t: t["bpmn_step_id"])
    return tasks


def _read_last_audit_hash(audit_path: Path) -> str:
    if not audit_path.is_file():
        return "GENESIS"
    lines = [ln.strip() for ln in audit_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return "GENESIS"
    return json.loads(lines[-1]).get("entry_hash", "GENESIS")


def run_sync(
    bpmn_path: Path = DEFAULT_BPMN,
    store_path: Path = DEFAULT_STORE,
    audit_path: Path = DEFAULT_AUDIT,
    dry_run: bool = False,
    write_reports: bool = True,
    reports_dir: Path = REPORTS_DIR,
) -> Dict[str, Any]:
    tasks = parse_bpmn_tasks(bpmn_path)
    store = json.loads(store_path.read_text(encoding="utf-8"))
    items: List[Dict[str, Any]] = list(store.get("items", []))
    by_step = {it["bpmn_step_id"]: it for it in items}
    mirror: Dict[str, str] = dict(store.get("bpmn_status_mirror", {}))

    diff_plan: List[Dict[str, Any]] = []
    seen_steps = set()

    # Forward sync: BPMN -> Work Store
    for task in tasks:
        sid = task["bpmn_step_id"]
        seen_steps.add(sid)
        existing = by_step.get(sid)
        if existing is None:
            new_item = {
                "work_order_id": task["work_order_id"],
                "bpmn_step_id": sid,
                "asset_id": task["asset_id"],
                "title": task["title"],
                "description": task["description"],
                "priority": task["priority"],
                "assignee_role": task["assignee_role"],
                "status": "OPEN",
            }
            diff_plan.append(
                {
                    "action": "CREATE",
                    "bpmn_step_id": sid,
                    "work_order_id": new_item["work_order_id"],
                    "details": f"Create work item '{task['title']}' ({task['priority']})",
                }
            )
            items.append(new_item)
            by_step[sid] = new_item
        else:
            changed_fields: Dict[str, Dict[str, Any]] = {}
            for field in ("work_order_id", "asset_id", "title", "description", "priority", "assignee_role"):
                if existing.get(field) != task[field]:
                    changed_fields[field] = {"from": existing.get(field), "to": task[field]}
            if changed_fields:
                diff_plan.append(
                    {
                        "action": "UPDATE",
                        "bpmn_step_id": sid,
                        "work_order_id": existing["work_order_id"],
                        "changed_fields": changed_fields,
                    }
                )
                for field, ch in changed_fields.items():
                    existing[field] = ch["to"]
            else:
                diff_plan.append(
                    {
                        "action": "NOOP",
                        "bpmn_step_id": sid,
                        "work_order_id": existing["work_order_id"],
                    }
                )

    # Soft-deprecate orphan work items removed from BPMN (non-destructive)
    for it in items:
        sid = it["bpmn_step_id"]
        if sid not in seen_steps:
            if it.get("status") != "OBSOLETE_IN_BPMN":
                diff_plan.append(
                    {
                        "action": "DEPRECATE",
                        "bpmn_step_id": sid,
                        "work_order_id": it["work_order_id"],
                        "changed_fields": {"status": {"from": it.get("status"), "to": "OBSOLETE_IN_BPMN"}},
                    }
                )
                it["status"] = "OBSOLETE_IN_BPMN"
            else:
                diff_plan.append(
                    {
                        "action": "NOOP",
                        "bpmn_step_id": sid,
                        "work_order_id": it["work_order_id"],
                    }
                )

    # Reverse sync: Work Store status -> BPMN status mirror
    for it in items:
        sid = it["bpmn_step_id"]
        cur_status = it.get("status", "OPEN")
        if sid in seen_steps and mirror.get(sid) != cur_status:
            diff_plan.append(
                {
                    "action": "BACK_SYNC_STATUS",
                    "bpmn_step_id": sid,
                    "work_order_id": it["work_order_id"],
                    "changed_fields": {"bpmn_mirror_status": {"from": mirror.get(sid), "to": cur_status}},
                }
            )
            mirror[sid] = cur_status

    summary = {
        "creates": sum(1 for d in diff_plan if d["action"] == "CREATE"),
        "updates": sum(1 for d in diff_plan if d["action"] == "UPDATE"),
        "deprecations": sum(1 for d in diff_plan if d["action"] == "DEPRECATE"),
        "back_syncs": sum(1 for d in diff_plan if d["action"] == "BACK_SYNC_STATUS"),
        "noops": sum(1 for d in diff_plan if d["action"] == "NOOP"),
    }
    total_changes = summary["creates"] + summary["updates"] + summary["deprecations"] + summary["back_syncs"]
    ts = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    result: Dict[str, Any] = {
        "status": "PASS",
        "mode": "dry_run" if dry_run else "apply",
        "timestamp": ts,
        "bpmn_source": bpmn_path.name,
        "work_store": store_path.name,
        "total_changes": total_changes,
        "summary": summary,
        "diff_plan": diff_plan,
        "idempotent_clean": total_changes == 0,
    }

    if not dry_run:
        if total_changes > 0:
            new_store = {
                "store_name": store.get("store_name", "jira_ado_work_store_mirror"),
                "schema_version": store.get("schema_version", "1.1.0"),
                "bpmn_status_mirror": dict(sorted(mirror.items())),
                "items": sorted(items, key=lambda x: x["bpmn_step_id"]),
            }
            store_path.write_text(json.dumps(new_store, indent=2) + "\n", encoding="utf-8")

        prev_hash = _read_last_audit_hash(audit_path)
        audit_payload = {
            "timestamp": ts,
            "mode": "apply",
            "bpmn_hash": hashlib.sha256(bpmn_path.read_bytes()).hexdigest()[:16],
            "summary": summary,
            "total_changes": total_changes,
            "prev_hash": prev_hash,
        }
        entry_hash = _sha256_json(audit_payload)
        audit_payload["entry_hash"] = entry_hash
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        with audit_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(audit_payload) + "\n")
        result["audit_entry_hash"] = entry_hash

    if write_reports:
        reports_dir.mkdir(parents=True, exist_ok=True)
        (reports_dir / "process_sync_audit.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        md = [
            "# BPMN <-> Work-Item Idempotent Sync Audit Report",
            "",
            f"- **Mode:** `{result['mode']}`",
            f"- **Timestamp:** `{ts}`",
            f"- **Total changes:** `{total_changes}` (`idempotent_clean={result['idempotent_clean']}`)",
            "",
            "## Action Summary",
            "| Action | Count |",
            "| :--- | :---: |",
            f"| `CREATE` | {summary['creates']} |",
            f"| `UPDATE` | {summary['updates']} |",
            f"| `DEPRECATE` | {summary['deprecations']} |",
            f"| `BACK_SYNC_STATUS` | {summary['back_syncs']} |",
            f"| `NOOP` | {summary['noops']} |",
            "",
        ]
        (reports_dir / "process_sync_audit.md").write_text("\n".join(md), encoding="utf-8")

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Idempotent BPMN <-> Work-Item sync engine")
    parser.add_argument("--dry-run", action="store_true", help="Compute diff plan without writing mutations")
    parser.add_argument("--bpmn", type=Path, default=DEFAULT_BPMN)
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--audit-log", type=Path, default=DEFAULT_AUDIT)
    args = parser.parse_args()

    out = run_sync(
        bpmn_path=args.bpmn,
        store_path=args.store,
        audit_path=args.audit_log,
        dry_run=args.dry_run,
    )
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())