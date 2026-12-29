"""Idempotent Neo4j 5 / Neo4j AuraDB Free canonical LPG loader.

Supports:
  - Auto-loading credentials from local .env without printing secrets.
  - Schema validation against ontology/canonical_lpg_schema.yaml.
  - Freshness SLA verification (<= 24 hours).
  - Live idempotent MERGE upload (constraints + nodes + relationships) when NEO4J_URI is set.
  - Safe offline dry-run validation when credentials are not configured.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "ontology" / "canonical_lpg_schema.yaml"
PAYLOAD_PATH = ROOT / "data" / "graphs" / "lpg_payload.json"
DDL_PATH = ROOT / "compiler" / "generated" / "neo4j_lpg_n10s_ddl.cypher"


def load_dotenv_file(dotenv_path: Path = ROOT / ".env") -> None:
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def validate_lpg_payload(
    payload: Dict[str, Any],
    schema_path: Path = SCHEMA_PATH,
) -> Dict[str, Any]:
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    allowed_labels = set(schema["nodes"].keys())
    allowed_rels = {r["type"] for r in schema["relationships"]}
    sla_hours = int(schema.get("freshness_sla_hours", 24))

    bad_labels = sorted({n["label"] for n in payload["nodes"] if n["label"] not in allowed_labels})
    bad_rels = sorted({r["type"] for r in payload["relationships"] if r["type"] not in allowed_rels})

    stale_assets: List[str] = []
    now = datetime.now(timezone.utc)
    for node in payload["nodes"]:
        ts_raw = node.get("props", {}).get("freshnessTimestamp")
        if node["label"] == "Asset" and ts_raw:
            ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            age_hours = (now - ts).total_seconds() / 3600.0
            if age_hours > sla_hours:
                stale_assets.append(node["pk_val"])

    return {
        "valid": (not bad_labels) and (not bad_rels) and (not stale_assets),
        "schema_version": schema["current_version"],
        "freshness_sla_hours": sla_hours,
        "node_count": len(payload["nodes"]),
        "relationship_count": len(payload["relationships"]),
        "bad_labels": bad_labels,
        "bad_rels": bad_rels,
        "stale_assets": stale_assets,
        "constraints_count": len(schema.get("indexes", [])),
    }


def _group_by_label(nodes: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for n in nodes:
        key = f"{n['label']}|{n['pk_key']}"
        grouped.setdefault(key, []).append({"pk_val": n["pk_val"], "props": n["props"]})
    return grouped


def _group_rels(rels: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for r in rels:
        key = f"{r['type']}|{r['from_label']}|{r['from_key']}|{r['to_label']}|{r['to_key']}"
        grouped.setdefault(key, []).append(
            {
                "from_val": r["from_val"],
                "to_val": r["to_val"],
                "props": r.get("props", {}),
            }
        )
    return grouped


def load_to_neo4j(
    payload_path: Path = PAYLOAD_PATH,
    schema_path: Path = SCHEMA_PATH,
    ddl_path: Path = DDL_PATH,
    dry_run: bool = False,
) -> Dict[str, Any]:
    load_dotenv_file()
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    validation = validate_lpg_payload(payload, schema_path)
    if not validation["valid"]:
        raise ValueError(f"LPG payload failed schema/freshness validation: {validation}")

    uri = os.environ.get("NEO4J_URI", "").strip()
    user = os.environ.get("NEO4J_USERNAME", "neo4j").strip()
    password = os.environ.get("NEO4J_PASSWORD", "").strip()
    database = os.environ.get("NEO4J_DATABASE", "neo4j").strip()

    if dry_run or not uri or not password or "<your-instance>" in uri or "<replace-" in password:
        return {
            "mode": "offline_dry_run",
            "status": "PASS",
            "validation": validation,
            "note": "Set NEO4J_URI and NEO4J_PASSWORD (in .env or environment) for live AuraDB/Neo4j sync.",
        }

    from neo4j import GraphDatabase

    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    ddl_statements: List[str] = list(schema.get("indexes", []))
    if ddl_path.is_file():
        for line in ddl_path.read_text(encoding="utf-8").splitlines():
            clean = line.strip()
            if clean.startswith("CREATE "):
                ddl_statements.append(clean.rstrip(";"))

    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
        with driver.session(database=database) as session:
            for stmt in ddl_statements:
                session.run(stmt).consume()

            for key, rows in _group_by_label(payload["nodes"]).items():
                label, pk_key = key.split("|", 1)
                cypher = (
                    f"UNWIND $rows AS row "
                    f"MERGE (n:`{label}` {{`{pk_key}`: row.pk_val}}) "
                    f"SET n += row.props"
                )
                session.run(cypher, rows=rows).consume()

            for key, rows in _group_rels(payload["relationships"]).items():
                rtype, flabel, fkey, tlabel, tkey = key.split("|")
                cypher = (
                    f"UNWIND $rows AS row "
                    f"MATCH (a:`{flabel}` {{`{fkey}`: row.from_val}}) "
                    f"MATCH (b:`{tlabel}` {{`{tkey}`: row.to_val}}) "
                    f"MERGE (a)-[r:`{rtype}`]->(b) "
                    f"SET r += row.props"
                )
                session.run(cypher, rows=rows).consume()

            node_total = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
            rel_total = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
            label_counts = {
                rec["lbl"]: rec["c"]
                for rec in session.run(
                    "MATCH (n) UNWIND labels(n) AS lbl RETURN lbl, count(*) AS c ORDER BY lbl"
                )
            }
            rel_counts = {
                rec["typ"]: rec["c"]
                for rec in session.run(
                    "MATCH ()-[r]->() RETURN type(r) AS typ, count(*) AS c ORDER BY typ"
                )
            }
    finally:
        driver.close()

    return {
        "mode": "live_neo4j",
        "status": "PASS",
        "database": "aura_redacted" if (database and database != "neo4j") else database,
        "uri_scheme": uri.split("://", 1)[0],
        "validation": validation,
        "live_node_count": node_total,
        "live_relationship_count": rel_total,
        "label_counts": label_counts,
        "relationship_counts": rel_counts,
    }


if __name__ == "__main__":
    is_dry = "--dry-run" in sys.argv
    out = load_to_neo4j(dry_run=is_dry)
    print(json.dumps(out, indent=2))