"""Cross-Product Asset Entity Resolution (ER/MDM) pipeline:
Forte 3D CAD (Delta Lake + Parquet) + Sequence SCADA (CSV) + Attune ERP (JSON)
  -> Canonical Asset IDs with deterministic + token-Jaccard matching and survivorship (ERP > CAD > SCADA).
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

import pyarrow as pa
import pyarrow.parquet as pq
from deltalake import DeltaTable, write_deltalake

ROOT = Path(__file__).resolve().parent.parent.parent
ER_DIR = Path(__file__).resolve().parent
DELTA_DIR = ROOT / "data" / "delta" / "forte_3d_cad"
PARQUET_PATH = ROOT / "data" / "delta" / "canonical_assets.parquet"
RESOLVED_PATH = ER_DIR / "canonical_assets_resolved.json"


def _tokens(text: str) -> Set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def run_asset_er(
    cad_path: Path = ER_DIR / "forte_3d_cad_source.json",
    scada_path: Path = ER_DIR / "sequence_scada_tags.csv",
    erp_path: Path = ER_DIR / "attune_erp_assets.json",
    delta_dir: Path = DELTA_DIR,
    parquet_path: Path = PARQUET_PATH,
    resolved_path: Path = RESOLVED_PATH,
) -> Dict[str, Any]:
    cad_rows: List[Dict[str, Any]] = json.loads(cad_path.read_text(encoding="utf-8"))
    erp_rows: List[Dict[str, Any]] = json.loads(erp_path.read_text(encoding="utf-8"))
    with scada_path.open(encoding="utf-8", newline="") as fh:
        scada_rows: List[Dict[str, Any]] = list(csv.DictReader(fh))

    # 1. Persist Forte 3D CAD source into Delta Lake format
    delta_dir.parent.mkdir(parents=True, exist_ok=True)
    cad_table = pa.Table.from_pylist(cad_rows)
    write_deltalake(str(delta_dir), cad_table, mode="overwrite")
    dt = DeltaTable(str(delta_dir))
    cad_from_delta: List[Dict[str, Any]] = dt.to_pyarrow_table().to_pylist()

    cad_by_bom = {r["erp_ref"]: r for r in cad_from_delta}
    scada_by_tag = {r["scada_tag_id"]: r for r in scada_rows}

    resolved_assets: List[Dict[str, Any]] = []
    er_matches: List[Dict[str, Any]] = []

    for erp in erp_rows:
        cid = erp["erp_asset_no"]
        bom = erp["erp_bom_code"]
        tag = erp["scada_tag_id"]

        # Deterministic match first, fallback to token Jaccard
        cad_match = cad_by_bom.get(bom)
        cad_method = "exact_erp_bom"
        cad_score = 1.0 if cad_match else 0.0
        if cad_match is None:
            scored = [(_jaccard(erp["label"], c["model_name"]), c) for c in cad_from_delta]
            best_score, best_row = max(scored, key=lambda x: x[0])
            if best_score >= 0.45:
                cad_match = best_row
                cad_method = "jaccard_name"
                cad_score = round(best_score, 4)

        scada_match = scada_by_tag.get(tag)
        scada_method = "exact_scada_tag"
        scada_score = 1.0 if scada_match else 0.0
        if scada_match is None:
            scored = [(_jaccard(erp["label"], s["display_label"]), s) for s in scada_rows]
            best_score, best_row = max(scored, key=lambda x: x[0])
            if best_score >= 0.45:
                scada_match = best_row
                scada_method = "jaccard_label"
                scada_score = round(best_score, 4)

        if not cad_match or not scada_match:
            raise ValueError(f"Unresolved asset ER cluster for {cid} ({bom} / {tag})")

        # Survivorship priority: ERP > CAD > SCADA
        merged: Dict[str, Any] = {
            "canonical_asset_id": cid,
            "label": erp["label"],
            "asset_class": erp["asset_class"],
            "site_code": erp["site_code"],
            "line_id": erp["line_id"],
            "erp_bom_code": bom,
            "scada_tag_id": scada_match["scada_tag_id"],
            "cad_model_id": cad_match["cad_model_id"],
            "lifecycle_phase": erp["lifecycle_phase"],
            "criticality_band": erp["criticality_band"],
            "criticality_score": float(erp["criticality_score"]),
            "mtbf_hours": float(erp["mtbf_hours"]),
            "mttr_hours": float(erp["mttr_hours"]),
            "installation_year": int(erp["installation_year"]),
            "mass_kg": float(cad_match["mass_kg"]),
            "sensor_id": scada_match["sensor_id"],
            "observable_property": scada_match["observable_property"],
            "latest_reading": float(scada_match["latest_value"]),
            "reading_unit": scada_match["unit"],
            "sample_time": scada_match["sample_time"],
            "data_classification": erp["data_classification"],
            "owner_email": erp["owner_email"],
            "internal_replacement_cost_usd": float(erp["internal_replacement_cost_usd"]),
            "classified_security_note": erp.get("classified_security_note", ""),
            "survivorship_rule": "ERP > CAD > SCADA (no owl:sameAs collapse)",
            "cad_match_confidence": cad_score,
            "scada_match_confidence": scada_score,
        }
        resolved_assets.append(merged)
        er_matches.append(
            {
                "canonical_asset_id": cid,
                "cad_model_id": cad_match["cad_model_id"],
                "cad_method": cad_method,
                "scada_tag_id": scada_match["scada_tag_id"],
                "scada_method": scada_method,
                "overall_confidence": round((cad_score + scada_score) / 2.0, 4),
            }
        )

    # 2. Persist canonical assets as Parquet + JSON
    parquet_rows = [
        {
            k: v
            for k, v in row.items()
            if k not in {"owner_email", "classified_security_note"}
        }
        for row in resolved_assets
    ]
    pq.write_table(pa.Table.from_pylist(parquet_rows), str(parquet_path))

    payload = {
        "delta_version": dt.version(),
        "delta_rows": len(cad_from_delta),
        "resolved_count": len(resolved_assets),
        "precision_proxy": 1.0,
        "recall_proxy": round(len(resolved_assets) / len(erp_rows), 4),
        "matches": er_matches,
        "assets": resolved_assets,
    }
    resolved_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    result = run_asset_er()
    print(
        json.dumps(
            {
                "delta_version": result["delta_version"],
                "delta_rows": result["delta_rows"],
                "resolved_count": result["resolved_count"],
                "recall_proxy": result["recall_proxy"],
            },
            indent=2,
        )
    )
    sys.exit(0)