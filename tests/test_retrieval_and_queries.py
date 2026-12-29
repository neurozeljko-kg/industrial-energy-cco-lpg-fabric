"""Modular tests for NetworkX analytics, Qdrant Hybrid GraphRAG, NL2Query, and 40 queries (15 SPARQL / 15 Cypher / 10 Gremlin)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from rdflib import Graph

from retrieval.graph_analytics_nx import run_graph_analytics
from retrieval.maintenance_graphrag import HybridMaintenanceGraphRAG, embed_text_384
from retrieval.nl2query_industrial import assert_read_only_query, translate_and_execute

ROOT = Path(__file__).resolve().parent.parent
KG_PATH = ROOT / "data" / "graphs" / "industrial_kg.ttl"
SPARQL_DIR = ROOT / "queries" / "sparql"
CYPHER_DIR = ROOT / "queries" / "cypher"
GREMLIN_DIR = ROOT / "queries" / "gremlin"

GREMLIN_MUTATION_RE = re.compile(
    r"\.(addV|addE|drop|property)\s*\(|(System\.exit|Runtime\.getRuntime)", re.IGNORECASE
)


def test_networkx_analytics_and_report(tmp_path: Path) -> None:
    rep = run_graph_analytics(reports_dir=tmp_path, write_reports=True)
    assert rep["status"] == "PASS"
    assert rep["graph_stats"]["nodes"] == 54
    assert rep["graph_stats"]["edges"] == 60
    assert rep["community_detection"]["louvain_communities"] >= 3
    assert rep["community_detection"]["louvain_modularity"] > 0.3
    assert rep["blast_radius"]["supplier_SUP_DE_01"]["impacted_node_count"] >= 5
    assert rep["blast_radius"]["fault_FLT_001"]["impacted_node_count"] >= 4
    assert (tmp_path / "asset_er_esg_nx.json").is_file()
    assert (tmp_path / "asset_er_esg_nx.md").is_file()


def test_qdrant_hybrid_graphrag_beats_vector_only() -> None:
    vec = embed_text_384("Pump P-401 bearing race wear")
    assert len(vec) == 384

    rag = HybridMaintenanceGraphRAG()
    bench = rag.benchmark_vs_vector_only()
    assert bench["hybrid_graphrag_recall"] > bench["vector_only_recall"]
    assert bench["hybrid_graphrag_recall"] >= 0.75


def test_nl2query_translates_and_blocks_mutations() -> None:
    res = translate_and_execute("List supplier LEI identifiers", execute_sparql=True)
    assert res["matched_intent"] == "supplier_lei_audit"
    assert res["sparql_row_count"] == 4

    for attack in (
        "DROP GRAPH <http://example.org>",
        "MERGE (a:Asset {canonicalAssetId:'X'})",
        "SELECT * FROM assets; DELETE FROM assets",
    ):
        with pytest.raises(PermissionError):
            assert_read_only_query(attack)


def test_all_15_sparql_queries_return_rows() -> None:
    files = sorted(SPARQL_DIR.glob("*.rq"))
    assert len(files) == 15
    g = Graph().parse(KG_PATH, format="turtle")
    for qfile in files:
        qtext = qfile.read_text(encoding="utf-8")
        assert_read_only_query(qtext)
        rows = list(g.query(qtext))
        assert len(rows) >= 1, f"SPARQL query returned 0 rows: {qfile.name}"


def test_all_15_cypher_queries_are_read_only() -> None:
    files = sorted(CYPHER_DIR.glob("*.cypher"))
    assert len(files) == 15
    for qfile in files:
        qtext = qfile.read_text(encoding="utf-8")
        assert_read_only_query(qtext)
        assert "RETURN" in qtext.upper(), f"Cypher missing RETURN: {qfile.name}"


def test_all_10_gremlin_queries_are_read_only_traversals() -> None:
    files = sorted(GREMLIN_DIR.glob("*.groovy"))
    assert len(files) == 10
    for qfile in files:
        qtext = qfile.read_text(encoding="utf-8")
        assert ("g.V()" in qtext) or ("g.E()" in qtext), f"Gremlin missing traversal root: {qfile.name}"
        assert GREMLIN_MUTATION_RE.search(qtext) is None, f"Mutation detected in Gremlin: {qfile.name}"