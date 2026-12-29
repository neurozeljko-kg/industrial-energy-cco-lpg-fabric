"""Modular tests for Apache Airflow DAG topology and dbt SQL execution via DuckDB."""

from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import yaml

from pipelines.airflow_dags.industrial_kg_dag import dag

ROOT = Path(__file__).resolve().parent.parent
DBT_DIR = ROOT / "pipelines" / "dbt_project"


def _render_dbt_sql(sql_text: str) -> str:
    cleaned = re.sub(r"\{\{\s*config\([^)]*\)\s*\}\}", "", sql_text)
    cleaned = re.sub(r"\{\{\s*source\(\s*'[^']+'\s*,\s*'([^']+)'\s*\)\s*\}\}", r"\1", cleaned)
    cleaned = re.sub(r"\{\{\s*ref\(\s*'([^']+)'\s*\)\s*\}\}", r"\1", cleaned)
    return cleaned.strip()


def test_airflow_dag_structure_and_dependencies() -> None:
    assert dag.dag_id == "industrial_energy_cco_lpg_fabric_daily"
    task_ids = {t.task_id for t in dag.tasks}
    assert len(task_ids) == 10
    assert {
        "ingest_er_delta",
        "compile_multi_specs",
        "build_federated_kg_shacl",
        "kafka_telemetry_replay",
        "mongo_document_ingest",
        "load_neo4j_lpg",
        "load_fuseki_rdfstar",
        "causal_mlops_eval",
        "bpmn_work_sync_dryrun",
        "partner_zero_leak_export",
    } == task_ids

    by_id = {t.task_id: t for t in dag.tasks}
    assert "build_federated_kg_shacl" in by_id["compile_multi_specs"].downstream_task_ids
    assert set(by_id["build_federated_kg_shacl"].downstream_task_ids) == {
        "kafka_telemetry_replay",
        "mongo_document_ingest",
    }
    assert "partner_zero_leak_export" in by_id["bpmn_work_sync_dryrun"].downstream_task_ids


def test_dbt_project_metadata_and_duckdb_sql_execution() -> None:
    proj = yaml.safe_load((DBT_DIR / "dbt_project.yml").read_text(encoding="utf-8"))
    assert proj["name"] == "industrial_kg_analytics"
    prof = yaml.safe_load((DBT_DIR / "profiles.yml").read_text(encoding="utf-8"))
    assert "industrial_duckdb" in prof
    assert prof["industrial_duckdb"]["outputs"]["dev"]["type"] == "duckdb"
    schema_doc = yaml.safe_load((DBT_DIR / "models" / "schema.yml").read_text(encoding="utf-8"))
    assert len(schema_doc["models"]) == 2

    er = json.loads((ROOT / "ingestion" / "cross_product_er" / "canonical_assets_resolved.json").read_text(encoding="utf-8"))
    fed = json.loads((ROOT / "ingestion" / "external_federation" / "federation_sources.json").read_text(encoding="utf-8"))

    con = duckdb.connect(":memory:")
    con.execute(
        "CREATE TABLE facility_sites (site_code VARCHAR, label VARCHAR, country_iso VARCHAR, data_classification VARCHAR, energy_mwh DOUBLE)"
    )
    con.executemany(
        "INSERT INTO facility_sites VALUES (?, ?, ?, ?, ?)",
        [(s["site_code"], s["label"], s["country_iso"], s["data_classification"], float(s["energy_mwh"])) for s in fed["sites"]],
    )

    con.execute(
        "CREATE TABLE industrial_assets (canonical_asset_id VARCHAR, asset_class VARCHAR, label VARCHAR, site_code VARCHAR, lifecycle_phase VARCHAR, criticality_band VARCHAR, criticality_score DOUBLE, mtbf_hours DOUBLE, mttr_hours DOUBLE, data_classification VARCHAR)"
    )
    con.executemany(
        "INSERT INTO industrial_assets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                a["canonical_asset_id"],
                a["asset_class"],
                a["label"],
                a["site_code"],
                a["lifecycle_phase"],
                a["criticality_band"],
                float(a["criticality_score"]),
                float(a["mtbf_hours"]),
                float(a["mttr_hours"]),
                a["data_classification"],
            )
            for a in er["assets"]
        ],
    )

    con.execute(
        "CREATE TABLE sensors (sensor_id VARCHAR, canonical_asset_id VARCHAR, observable_property VARCHAR, unit_label VARCHAR)"
    )
    con.execute(
        "CREATE TABLE telemetry_observations (obs_id VARCHAR, sensor_id VARCHAR, numeric_value DOUBLE)"
    )
    for idx, a in enumerate(er["assets"], start=1):
        con.execute(
            "INSERT INTO sensors VALUES (?, ?, ?, ?)",
            (a["sensor_id"], a["canonical_asset_id"], a["observable_property"], a["reading_unit"]),
        )
        con.execute(
            "INSERT INTO telemetry_observations VALUES (?, ?, ?)",
            (f"OBS-{idx}", a["sensor_id"], float(a["latest_reading"])),
        )

    con.execute(
        "CREATE TABLE emissions_records (emission_id VARCHAR, site_code VARCHAR, scope VARCHAR, co2e_tonnes DOUBLE, reporting_period VARCHAR)"
    )
    con.executemany(
        "INSERT INTO emissions_records VALUES (?, ?, ?, ?, ?)",
        [(e["emission_id"], e["site_code"], e["scope"], float(e["co2e_tonnes"]), e["reporting_period"]) for e in fed["emissions"]],
    )

    con.execute(
        "CREATE TABLE fault_events (fault_id VARCHAR, canonical_asset_id VARCHAR, severity VARCHAR)"
    )
    con.executemany(
        "INSERT INTO fault_events VALUES (?, ?, ?)",
        [(f["fault_id"], f["asset_id"], f["severity"]) for f in fed["fault_events"]],
    )

    stg_sql = _render_dbt_sql((DBT_DIR / "models" / "stg_assets_sensors.sql").read_text(encoding="utf-8"))
    con.execute(f"CREATE VIEW stg_assets_sensors AS {stg_sql}")
    stg_rows = con.execute("SELECT canonical_asset_id, inherent_availability FROM stg_assets_sensors").fetchall()
    assert len(stg_rows) == 6
    assert all(0.95 < avail < 1.0 for _, avail in stg_rows)

    mart_sql = _render_dbt_sql((DBT_DIR / "models" / "mart_facility_esg_risk.sql").read_text(encoding="utf-8"))
    mart_rows = con.execute(mart_sql).fetchall()
    assert len(mart_rows) == 3
    by_site = {row[0]: row for row in mart_rows}
    # SITE-DE-01: 118.4 + 342.1 = 460.5 tCO2e, 2 assets, 2 high-severity faults
    assert by_site["SITE-DE-01"][4] == 2
    assert abs(by_site["SITE-DE-01"][11] - 460.5) < 1e-3
    assert by_site["SITE-DE-01"][14] == 2
    # SITE-CN-01: 890.75 + 1245.3 = 2136.05 tCO2e, 2 assets, 2 high/critical faults
    assert abs(by_site["SITE-CN-01"][11] - 2136.05) < 1e-3
    con.close()