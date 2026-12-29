"""Hybrid Qdrant + pgvector-compatible + GraphRAG retrieval engine.

- Uses QdrantClient(':memory:') by default (or live QDRANT_URL if configured).
- Produces deterministic 384-dim unit-normalized embeddings matching vector(384)
  in ingestion/vkg_obda/postgres_schema.sql (no external API keys required).
- Expands top vector hits across the LPG/causal graph (assets, suppliers,
  fault chains, interventions, emissions, geo-hazards).
- Benchmarks Hybrid GraphRAG vs Vector-Only over curated multi-hop questions.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

ROOT = Path(__file__).resolve().parent.parent
MANUALS_DIR = ROOT / "agents" / "raw_manuals"
LPG_PATH = ROOT / "data" / "graphs" / "lpg_payload.json"
COLLECTION_NAME = "industrial_manuals_384"
VECTOR_DIM = 384

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_\-]*")


def embed_text_384(text: str, dim: int = VECTOR_DIM) -> List[float]:
    """Deterministic L2-normalized feature-hashing embedding (dim=384, pgvector compatible)."""
    vec = [0.0] * dim
    tokens = TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec
    features: List[str] = list(tokens)
    features.extend(f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1))
    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        val = int.from_bytes(digest, "big")
        idx = val % dim
        sign = 1.0 if ((val >> 8) & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _extract_manual_chunks(manuals_dir: Path = MANUALS_DIR) -> List[Dict[str, Any]]:
    chunks: List[Dict[str, Any]] = []
    idx = 1
    for mf in sorted(manuals_dir.glob("*.md")):
        raw = mf.read_text(encoding="utf-8")
        doc_id = mf.stem.upper()
        asset_id = ""
        data_cls = "INTERNAL"
        for line in raw.splitlines():
            s = line.strip()
            if s.startswith("- DOC_ID:"):
                doc_id = s.split(":", 1)[1].strip()
            elif s.startswith("- ASSET_ID:"):
                asset_id = s.split(":", 1)[1].strip()
            elif s.startswith("- DATA_CLASSIFICATION:"):
                data_cls = s.split(":", 1)[1].strip()
        sections = [sec.strip() for sec in re.split(r"\n##\s+", raw) if sec.strip()]
        for sec_i, sec in enumerate(sections, start=1):
            chunks.append(
                {
                    "id": idx,
                    "chunk_id": f"{doc_id}-SEC-{sec_i:02d}",
                    "doc_id": doc_id,
                    "manual_file": mf.name,
                    "asset_id": asset_id,
                    "data_classification": data_cls,
                    "text": sec[:1200],
                }
            )
            idx += 1
    return chunks


class HybridMaintenanceGraphRAG:
    def __init__(
        self,
        lpg_path: Path = LPG_PATH,
        manuals_dir: Path = MANUALS_DIR,
        qdrant_url: str = "",
    ) -> None:
        self.lpg = json.loads(lpg_path.read_text(encoding="utf-8"))
        self.nodes_by_key: Dict[str, Dict[str, Any]] = {}
        self.adj: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        for n in self.lpg["nodes"]:
            uid = f"{n['label']}:{n['pk_val']}"
            self.nodes_by_key[uid] = n
        for r in self.lpg["relationships"]:
            u = f"{r['from_label']}:{r['from_val']}"
            v = f"{r['to_label']}:{r['to_val']}"
            self.adj[u].append({"neighbor": v, "rel_type": r["type"], "dir": "OUT"})
            self.adj[v].append({"neighbor": u, "rel_type": r["type"], "dir": "IN"})

        url = qdrant_url or os.environ.get("QDRANT_URL", "").strip()
        if url:
            self.client = QdrantClient(url=url, timeout=5.0)
            self.qdrant_mode = f"live_qdrant:{url}"
        else:
            self.client = QdrantClient(":memory:")
            self.qdrant_mode = "qdrant_in_memory"

        if self.client.collection_exists(COLLECTION_NAME):
            self.client.delete_collection(COLLECTION_NAME)
        self.client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=VECTOR_DIM, distance=Distance.COSINE),
        )

        self.chunks = _extract_manual_chunks(manuals_dir)
        points = [
            PointStruct(
                id=ch["id"],
                vector=embed_text_384(ch["text"]),
                payload=ch,
            )
            for ch in self.chunks
        ]
        self.client.upsert(collection_name=COLLECTION_NAME, points=points)

    def _vector_search(self, query: str, top_k: int = 3, allowed_tiers: Set[str] | None = None) -> List[Dict[str, Any]]:
        qvec = embed_text_384(query)
        if hasattr(self.client, "query_points"):
            hits = self.client.query_points(
                collection_name=COLLECTION_NAME,
                query=qvec,
                limit=top_k * 2,
            ).points
        else:
            hits = self.client.search(
                collection_name=COLLECTION_NAME,
                query_vector=qvec,
                limit=top_k * 2,
            )
        results: List[Dict[str, Any]] = []
        for h in hits:
            pl = dict(h.payload or {})
            if allowed_tiers is not None and pl.get("data_classification") not in allowed_tiers:
                continue
            pl["score"] = round(float(h.score), 4)
            results.append(pl)
            if len(results) >= top_k:
                break
        return results

    def _expand_graph_context(self, seed_assets: Set[str], max_hops: int = 2) -> Dict[str, Any]:
        frontier = {f"Asset:{aid}" for aid in seed_assets if f"Asset:{aid}" in self.nodes_by_key}
        visited: Set[str] = set(frontier)
        edges_seen: List[str] = []

        for _ in range(max_hops):
            next_frontier: Set[str] = set()
            for uid in sorted(frontier):
                for step in self.adj.get(uid, []):
                    nb = step["neighbor"]
                    if nb not in visited:
                        visited.add(nb)
                        next_frontier.add(nb)
                    edges_seen.append(f"{uid} -[{step['rel_type']}]-> {nb}")
            frontier = next_frontier

        entities_by_label: Dict[str, List[str]] = defaultdict(list)
        for uid in sorted(visited):
            node = self.nodes_by_key.get(uid)
            if node:
                entities_by_label[node["label"]].append(str(node["pk_val"]))

        return {
            "seed_assets": sorted(seed_assets),
            "expanded_node_count": len(visited),
            "entities_by_label": dict(entities_by_label),
            "sample_paths": sorted(set(edges_seen))[:15],
        }

    def query(
        self,
        question: str,
        top_k: int = 3,
        max_hops: int = 2,
        allowed_tiers: Set[str] | None = None,
    ) -> Dict[str, Any]:
        vec_hits = self._vector_search(question, top_k=top_k, allowed_tiers=allowed_tiers)
        seed_assets = {h["asset_id"] for h in vec_hits if h.get("asset_id")}
        graph_ctx = self._expand_graph_context(seed_assets, max_hops=max_hops)

        return {
            "question": question,
            "qdrant_mode": self.qdrant_mode,
            "vector_dim": VECTOR_DIM,
            "vector_hits": [
                {
                    "chunk_id": h["chunk_id"],
                    "doc_id": h["doc_id"],
                    "asset_id": h["asset_id"],
                    "score": h["score"],
                    "excerpt": h["text"][:160],
                }
                for h in vec_hits
            ],
            "graph_context": graph_ctx,
            "pgvector_sql_mirror": (
                "SELECT chunk_id, doc_id, canonical_asset_id, "
                "1 - (embedding <=> $1::vector) AS cosine_score "
                "FROM manual_chunks WHERE data_classification = ANY($2) "
                "ORDER BY embedding <=> $1::vector LIMIT $3;"
            ),
        }

    def benchmark_vs_vector_only(self) -> Dict[str, Any]:
        eval_cases = [
            {
                "question": "Which preventive intervention mitigates bearing race wear triggered by Pump P-401 vibration spike?",
                "required_ids": {"AST-DE-401", "FLT-002", "INT-001", "CMP-BRG-401"},
            },
            {
                "question": "Which supplier LEI and Copernicus geo-hazard zone affect Conveyor Cell R-310 after thermal derating?",
                "required_ids": {"AST-CN-310", "SUP-CN-01", "SITE-CN-01", "HAZ-CN-HTW-01"},
            },
            {
                "question": "Which compliance inspection work order and turbine blade component relate to Turbine T-900?",
                "required_ids": {"AST-CZ-900", "CMP-BLD-900", "SITE-CZ-01", "HAZ-CZ-SEI-01"},
            },
        ]
        vec_hits_total = 0
        hyb_hits_total = 0
        required_total = 0

        for case in eval_cases:
            res = self.query(case["question"], top_k=2, max_hops=2)
            req = case["required_ids"]
            required_total += len(req)

            vec_text = " ".join(
                f"{h['asset_id']} {h['excerpt']}" for h in res["vector_hits"]
            )
            vec_found = {rid for rid in req if rid in vec_text}
            vec_hits_total += len(vec_found)

            hyb_ids: Set[str] = set(vec_found)
            for ids in res["graph_context"]["entities_by_label"].values():
                hyb_ids.update(ids)
            hyb_hits_total += len(req & hyb_ids)

        return {
            "corpus_questions": len(eval_cases),
            "required_facts_total": required_total,
            "vector_only_recall": round(vec_hits_total / required_total, 4),
            "hybrid_graphrag_recall": round(hyb_hits_total / required_total, 4),
            "qdrant_mode": self.qdrant_mode,
            "note": "Measured over curated synthetic multi-hop manuals + LPG graph.",
        }


if __name__ == "__main__":
    rag = HybridMaintenanceGraphRAG()
    print(json.dumps({"benchmark": rag.benchmark_vs_vector_only(), "sample_query": rag.query("Pump P-401 vibration spike bearing wear")}, indent=2))
    sys.exit(0)