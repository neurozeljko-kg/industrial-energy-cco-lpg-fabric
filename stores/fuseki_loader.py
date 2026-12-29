"""Apache Jena Fuseki loader for OWL 2 DL ontologies, instance graph, and RDF-star (.ttls) citations."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

import httpx
from rdflib import Graph

from stores.neo4j_lpg_loader import load_dotenv_file

ROOT = Path(__file__).resolve().parent.parent
BASE_GRAPH = "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/graph"

ONTOLOGY_FILES = [
    ("ontology", "ontology/bfo_cco_iof_digital_twin.ttl"),
    ("ontology", "ontology/ssn_sosa_esg_energy.ttl"),
    ("skos", "ontology/maintenance_esg_taxonomy.skos.ttl"),
    ("gold", "data/graphs/industrial_kg.ttl"),
]
RDFSTAR_FILE = ("rdfstar", "data/graphs/industrial_kg_rdfstar.ttls")


def inspect_local_artifacts() -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    for _, rel in ONTOLOGY_FILES:
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(f"Missing RDF artifact for Fuseki: {rel}")
        counts[rel] = len(Graph().parse(p, format="turtle"))
    rdfstar_path = ROOT / RDFSTAR_FILE[1]
    if not rdfstar_path.is_file():
        raise FileNotFoundError(f"Missing RDF-star artifact: {RDFSTAR_FILE[1]}")
    star_lines = [
        ln for ln in rdfstar_path.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("<<")
    ]
    counts[RDFSTAR_FILE[1]] = len(star_lines)
    return counts


def load_to_fuseki(dry_run: bool = False) -> Dict[str, Any]:
    load_dotenv_file()
    local_counts = inspect_local_artifacts()
    fuseki_url = os.environ.get("FUSEKI_URL", "").strip().rstrip("/")
    dataset = os.environ.get("FUSEKI_DATASET", "industrial_kg").strip()
    admin_user = os.environ.get("FUSEKI_ADMIN_USER", "admin").strip()
    admin_password = os.environ.get("FUSEKI_ADMIN_PASSWORD", "").strip()

    if dry_run or not fuseki_url:
        return {
            "mode": "offline_dry_run",
            "status": "PASS",
            "local_counts": local_counts,
            "note": "Set FUSEKI_URL (e.g. http://localhost:3030) for live Apache Jena Fuseki upload.",
        }

    auth = (admin_user, admin_password) if admin_password and "<replace-" not in admin_password else None
    with httpx.Client(timeout=30.0, auth=auth) as client:
        ping = client.get(f"{fuseki_url}/$/ping")
        if ping.status_code != 200:
            raise RuntimeError(f"Fuseki ping failed ({ping.status_code}): {ping.text}")

        # Create dataset idempotently (TDB2 supports RDF-star out of the box)
        create_resp = client.post(
            f"{fuseki_url}/$/datasets",
            data={"dbName": dataset, "dbType": "tdb2"},
        )
        if create_resp.status_code not in (200, 201, 409):
            raise RuntimeError(f"Fuseki dataset creation failed ({create_resp.status_code}): {create_resp.text}")

        uploaded: List[Dict[str, Any]] = []
        # Replace named graphs cleanly
        grouped: Dict[str, List[Path]] = {}
        for gname, rel in ONTOLOGY_FILES:
            grouped.setdefault(gname, []).append(ROOT / rel)

        for gname, paths in grouped.items():
            merged = Graph()
            for p in paths:
                merged.parse(p, format="turtle")
            ttl_bytes = merged.serialize(format="turtle").encode("utf-8")
            graph_uri = f"{BASE_GRAPH}/{gname}"
            resp = client.put(
                f"{fuseki_url}/{dataset}/data",
                params={"graph": graph_uri},
                content=ttl_bytes,
                headers={"Content-Type": "text/turtle; charset=utf-8"},
            )
            if resp.status_code not in (200, 201, 204):
                raise RuntimeError(f"Failed uploading graph {gname}: {resp.status_code} {resp.text}")
            uploaded.append({"graph": graph_uri, "triples_local": len(merged)})

        # Upload native Turtle-star citations
        star_path = ROOT / RDFSTAR_FILE[1]
        star_uri = f"{BASE_GRAPH}/{RDFSTAR_FILE[0]}"
        star_resp = client.put(
            f"{fuseki_url}/{dataset}/data",
            params={"graph": star_uri},
            content=star_path.read_bytes(),
            headers={"Content-Type": "text/turtle; charset=utf-8"},
        )
        if star_resp.status_code not in (200, 201, 204):
            raise RuntimeError(f"Failed uploading RDF-star graph: {star_resp.status_code} {star_resp.text}")
        uploaded.append({"graph": star_uri, "rdfstar_statements": local_counts[RDFSTAR_FILE[1]]})

        # Smoke SPARQL count across all named graphs
        sparql = "SELECT (COUNT(*) AS ?c) WHERE { GRAPH ?g { ?s ?p ?o } }"
        qresp = client.post(
            f"{fuseki_url}/{dataset}/sparql",
            data={"query": sparql},
            headers={"Accept": "application/sparql-results+json"},
        )
        qresp.raise_for_status()
        total_quads = int(qresp.json()["results"]["bindings"][0]["c"]["value"])

    return {
        "mode": "live_fuseki",
        "status": "PASS",
        "endpoint": f"{fuseki_url}/{dataset}",
        "uploaded": uploaded,
        "live_quad_count": total_quads,
    }


if __name__ == "__main__":
    is_dry = "--dry-run" in sys.argv
    out = load_to_fuseki(dry_run=is_dry)
    print(json.dumps(out, indent=2))