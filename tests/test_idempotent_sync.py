"""Modular tests verifying dry-run safety, hash-chained audit trail & 0-change idempotency."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from sync_engine.process_work_sync import DEFAULT_BPMN, DEFAULT_STORE, run_sync


def test_dry_run_makes_no_mutations(tmp_path: Path) -> None:
    store_copy = tmp_path / "work_items_state.json"
    audit_copy = tmp_path / "audit_history.jsonl"
    shutil.copy2(DEFAULT_STORE, store_copy)
    before = store_copy.read_text(encoding="utf-8")

    dry = run_sync(
        bpmn_path=DEFAULT_BPMN,
        store_path=store_copy,
        audit_path=audit_copy,
        dry_run=True,
        write_reports=False,
    )
    assert dry["mode"] == "dry_run"
    assert dry["summary"]["creates"] == 1
    assert dry["summary"]["updates"] == 1
    assert dry["summary"]["deprecations"] == 1
    assert dry["summary"]["back_syncs"] == 4
    assert store_copy.read_text(encoding="utf-8") == before
    assert not audit_copy.exists()


def test_apply_then_second_run_zero_changes_and_hash_chain(tmp_path: Path) -> None:
    store_copy = tmp_path / "work_items_state.json"
    audit_copy = tmp_path / "audit_history.jsonl"
    rep_dir = tmp_path / "reports"
    shutil.copy2(DEFAULT_STORE, store_copy)

    first = run_sync(
        bpmn_path=DEFAULT_BPMN,
        store_path=store_copy,
        audit_path=audit_copy,
        dry_run=False,
        write_reports=True,
        reports_dir=rep_dir,
    )
    assert first["total_changes"] > 0
    assert first["idempotent_clean"] is False

    second = run_sync(
        bpmn_path=DEFAULT_BPMN,
        store_path=store_copy,
        audit_path=audit_copy,
        dry_run=False,
        write_reports=True,
        reports_dir=rep_dir,
    )
    assert second["total_changes"] == 0
    assert second["idempotent_clean"] is True
    assert second["summary"]["creates"] == 0
    assert second["summary"]["updates"] == 0
    assert second["summary"]["deprecations"] == 0
    assert second["summary"]["back_syncs"] == 0

    lines = [json.loads(ln) for ln in audit_copy.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 2
    assert lines[0]["prev_hash"] == "GENESIS"
    assert lines[1]["prev_hash"] == lines[0]["entry_hash"]
    assert (rep_dir / "process_sync_audit.json").is_file()
    assert (rep_dir / "process_sync_audit.md").is_file()