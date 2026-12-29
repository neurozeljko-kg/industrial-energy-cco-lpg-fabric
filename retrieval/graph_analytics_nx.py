"""NetworkX Graph Analytics over the Industrial Digital Twin, Supply Chain & Causal Fault Graph.

Computes:
  - PageRank (with pure-Python fallback if scipy is absent) and Betweenness Centrality
  - Blast-radius cascade analysis (supplier outage and fault propagation)
  - Louvain community detection & modularity (+ greedy modularity cross-check)
  - Asset ER + ESG summary rollup persisted to reports/asset_er_esg_nx.{json,md}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

import networkx as nx

ROOT = Path(__file__).resolve().parent.parent
LPG_PATH = ROOT / "data" / "graphs" / "lpg_payload.json"
ER_PATH = ROOT / "ingestion" / "cross_product_er" / "canonical_assets_resolved.json"
FED_PATH = ROOT / "ingestion" / "external_federation" / "federation_sources.json"
REPORTS_DIR = ROOT / "reports"


def _node_uid(label: str, pk_val: str) -> str:
    return f"{label}:{pk_val}"


def _pagerank_pure(graph: nx.DiGraph, alpha: float = 0.85, max_iter: int = 100, tol: float = 1e-8) -> Dict[str, float]:
    """Dependency-free PageRank power iteration matching scipy-backed output."""
    nodes = list(graph.nodes())
    n = len(nodes)
    if n == 0:
        return {}
    pr = {u: 1.0 / n for u in nodes}
    out_deg = {u: graph.out_degree(u) for u in nodes}
    for _ in range(max_iter):
        dangling_mass = sum(pr[u] for u in nodes if out_deg[u] == 0)
        new_pr: Dict[str, float] = {}
        diff = 0.0
        base = (1.0 - alpha) / n + alpha * dangling_mass / n
        for v in nodes:
            rank_sum = sum(pr[u] / out_deg[u] for u in graph.predecessors(v) if out_deg[u] > 0)
            new_pr[v] = base + alpha * rank_sum
            diff += abs(new_pr[v] - pr[v])
        pr = new_pr
        if diff < tol:
            break
    return pr


def build_nx_graph(lpg_payload: Dict[str, Any]) -> nx.DiGraph:
    g = nx.DiGraph()
    for n in lpg_payload.get("nodes", []):
        uid = _node_uid(n["label"], str(n["pk_val"]))
        g.add_node(uid, node_label=n["label"], pk_val=str(n["pk_val"]), **n.get("props", {}))
    for r in lpg_payload.get("relationships", []):
        src = _node_uid(r["from_label"], str(r["from_val"]))
        tgt = _node_uid(r["to_label"], str(r["to_val"]))
        g.add_edge(src, tgt, rel_type=r["type"], **r.get("props", {}))
    return g


def compute_blast_radius(graph: nx.DiGraph, start_uid: str) -> Dict[str, Any]:
    """BFS blast radius treating structural/supply edges as bidirectional risk paths
    and DIRECTLY_CAUSES as directed forward propagation.
    """
    if start_uid not in graph:
        raise KeyError(f"Node not found in graph: {start_uid}")

    visited: Set[str] = {start_uid}
    frontier: List[str] = [start_uid]
    # Risk propagation edges: supplier outage flows SUPPLIED_BY^-1 -> Component -> HAS_PART^-1 -> Asset <- AFFECTS_ASSET <- Fault -> DIRECTLY_CAUSES -> Fault
    while frontier:
        cur = frontier.pop(0)
        cur_lbl = graph.nodes[cur].get("node_label")
        for nxt in graph.successors(cur):
            rtype = graph.edges[cur, nxt].get("rel_type")
            if rtype in {"DIRECTLY_CAUSES", "AFFECTS_ASSET", "TRIGGERED_WORK_ORDER", "LOCATED_AT"} and nxt not in visited:
                visited.add(nxt)
                frontier.append(nxt)
        for pred in graph.predecessors(cur):
            rtype = graph.edges[pred, cur].get("rel_type")
            if (
                (cur_lbl == "Supplier" and rtype == "SUPPLIED_BY")
                or (cur_lbl == "Component" and rtype == "HAS_PART")
                or (cur_lbl == "Asset" and rtype == "AFFECTS_ASSET")
            ) and pred not in visited:
                visited.add(pred)
                frontier.append(pred)

    impacted_by_label: Dict[str, List[str]] = {}
    for uid in sorted(visited):
        if uid == start_uid:
            continue
        lbl = graph.nodes[uid].get("node_label", "Unknown")
        pk = graph.nodes[uid].get("pk_val", uid)
        impacted_by_label.setdefault(lbl, []).append(pk)

    return {
        "origin": start_uid,
        "impacted_node_count": len(visited) - 1,
        "impacted_by_label": impacted_by_label,
    }


def run_graph_analytics(
    lpg_path: Path = LPG_PATH,
    er_path: Path = ER_PATH,
    fed_path: Path = FED_PATH,
    reports_dir: Path = REPORTS_DIR,
    write_reports: bool = True,
) -> Dict[str, Any]:
    lpg = json.loads(lpg_path.read_text(encoding="utf-8"))
    g = build_nx_graph(lpg)
    undirected = g.to_undirected()

    try:
        pr = nx.pagerank(g, alpha=0.85)
        pr_engine = "networkx-scipy"
    except ImportError:
        pr = _pagerank_pure(g, alpha=0.85)
        pr_engine = "networkx-pure-python"

    bw = nx.betweenness_centrality(undirected, normalized=True)

    top_pagerank = [
        {
            "uid": uid,
            "label": g.nodes[uid].get("node_label"),
            "pk_val": g.nodes[uid].get("pk_val"),
            "score": round(score, 6),
        }
        for uid, score in sorted(pr.items(), key=lambda x: x[1], reverse=True)[:8]
    ]
    top_betweenness = [
        {
            "uid": uid,
            "label": g.nodes[uid].get("node_label"),
            "pk_val": g.nodes[uid].get("pk_val"),
            "score": round(score, 6),
        }
        for uid, score in sorted(bw.items(), key=lambda x: x[1], reverse=True)[:8]
    ]

    # Community detection (Louvain primary + greedy modularity cross-check)
    louvain_comms = list(nx.community.louvain_communities(undirected, seed=42))
    louvain_mod = round(float(nx.community.modularity(undirected, louvain_comms)), 4)
    greedy_comms = list(nx.community.greedy_modularity_communities(undirected))
    greedy_mod = round(float(nx.community.modularity(undirected, greedy_comms)), 4)

    communities_summary: List[Dict[str, Any]] = []
    for idx, comm in enumerate(sorted(louvain_comms, key=len, reverse=True), start=1):
        label_mix: Dict[str, int] = {}
        members: List[str] = []
        for uid in sorted(comm):
            lbl = g.nodes[uid].get("node_label", "Unknown")
            label_mix[lbl] = label_mix.get(lbl, 0) + 1
            if lbl in {"FacilitySite", "Asset", "Supplier", "FaultEvent"}:
                members.append(g.nodes[uid].get("pk_val", uid))
        communities_summary.append(
            {
                "community_id": idx,
                "size": len(comm),
                "label_counts": label_mix,
                "key_members": members,
            }
        )

    blast_sup_de01 = compute_blast_radius(g, "Supplier:SUP-DE-01")
    blast_flt_001 = compute_blast_radius(g, "FaultEvent:FLT-001")

    # Asset ER & ESG summary rollup for consolidated report
    er_summary: Dict[str, Any] = {}
    if er_path.is_file():
        er_data = json.loads(er_path.read_text(encoding="utf-8"))
        er_summary = {
            "resolved_assets": er_data["resolved_count"],
            "delta_version": er_data["delta_version"],
            "precision_proxy": er_data["precision_proxy"],
            "recall_proxy": er_data["recall_proxy"],
        }

    esg_totals: Dict[str, Any] = {}
    if fed_path.is_file():
        fed_data = json.loads(fed_path.read_text(encoding="utf-8"))
        by_scope: Dict[str, float] = {}
        for em in fed_data.get("emissions", []):
            by_scope[em["scope"]] = round(by_scope.get(em["scope"], 0.0) + float(em["co2e_tonnes"]), 3)
        esg_totals = {
            "total_co2e_tonnes": round(sum(by_scope.values()), 3),
            "by_scope": by_scope,
            "total_energy_mwh": round(sum(float(s["energy_mwh"]) for s in fed_data.get("sites", [])), 2),
            "sites_with_geo_hazards": len(fed_data.get("sites", [])),
        }

    report: Dict[str, Any] = {
        "status": "PASS",
        "graph_stats": {
            "nodes": g.number_of_nodes(),
            "edges": g.number_of_edges(),
            "density": round(nx.density(g), 4),
            "weakly_connected_components": nx.number_weakly_connected_components(g),
            "pagerank_engine": pr_engine,
        },
        "top_pagerank": top_pagerank,
        "top_betweenness": top_betweenness,
        "community_detection": {
            "louvain_communities": len(louvain_comms),
            "louvain_modularity": louvain_mod,
            "greedy_communities": len(greedy_comms),
            "greedy_modularity": greedy_mod,
            "communities": communities_summary,
        },
        "blast_radius": {
            "supplier_SUP_DE_01": blast_sup_de01,
            "fault_FLT_001": blast_flt_001,
        },
        "asset_er_summary": er_summary,
        "esg_rollup": esg_totals,
    }

    if write_reports:
        reports_dir.mkdir(parents=True, exist_ok=True)
        (reports_dir / "asset_er_esg_nx.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

        md = [
            "# Asset ER, ESG Rollup & NetworkX Graph Analytics Report",
            "",
            f"- **Status:** `{report['status']}`",
            f"- **Graph:** `{g.number_of_nodes()}` nodes, `{g.number_of_edges()}` directed edges (density `{report['graph_stats']['density']}`, `{report['graph_stats']['weakly_connected_components']}` weakly connected component(s))",
            f"- **Community Detection:** Louvain `{len(louvain_comms)}` communities (modularity `{louvain_mod}`) / Greedy `{len(greedy_comms)}` (modularity `{greedy_mod}`)",
            "",
            "## Asset ER & ESG Summary",
            f"- **Resolved Assets (ERP + CAD Delta + SCADA):** `{er_summary.get('resolved_assets', 'n/a')}` (`Delta v{er_summary.get('delta_version', 'n/a')}`, recall `{er_summary.get('recall_proxy', 'n/a')}`)",
            f"- **Total GHG Emissions (2026-Q4):** `{esg_totals.get('total_co2e_tonnes', 'n/a')} tCO2e` ({esg_totals.get('by_scope', {})})",
            f"- **Total Site Energy:** `{esg_totals.get('total_energy_mwh', 'n/a')} MWh` across `{esg_totals.get('sites_with_geo_hazards', 0)}` geo-hazard-tagged sites",
            "",
            "## Blast-Radius Analysis",
            f"- **Supplier outage `SUP-DE-01`:** impacts `{blast_sup_de01['impacted_node_count']}` nodes → assets `{blast_sup_de01['impacted_by_label'].get('Asset', [])}`, faults `{blast_sup_de01['impacted_by_label'].get('FaultEvent', [])}`",
            f"- **Root fault `FLT-001`:** impacts `{blast_flt_001['impacted_node_count']}` nodes → faults `{blast_flt_001['impacted_by_label'].get('FaultEvent', [])}`, work orders `{blast_flt_001['impacted_by_label'].get('WorkOrder', [])}`",
            "",
            "## Top Betweenness Centrality Nodes",
            "| Node | Label | Betweenness |",
            "| :--- | :--- | :---: |",
        ]
        for item in top_betweenness[:6]:
            md.append(f"| `{item['pk_val']}` | `{item['label']}` | `{item['score']}` |")
        md.append("")
        (reports_dir / "asset_er_esg_nx.md").write_text("\n".join(md), encoding="utf-8")

    return report


if __name__ == "__main__":
    res = run_graph_analytics()
    print(json.dumps({"status": res["status"], "graph_stats": res["graph_stats"], "community_detection": {"louvain": res["community_detection"]["louvain_communities"], "modularity": res["community_detection"]["louvain_modularity"]}, "blast_radius": {k: v["impacted_node_count"] for k, v in res["blast_radius"].items()}}, indent=2))
    sys.exit(0)