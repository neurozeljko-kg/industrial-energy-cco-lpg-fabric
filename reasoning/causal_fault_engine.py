"""Deterministic Causal Fault-Tree Reasoning & Counterfactual Intervention Engine (C-RME).

Uses the canonical LPG/RDF graph to provide:
  - Directed Acyclic Graph (DAG) integrity verification
  - Root-cause tracing with full simple paths and cumulative path probabilities
  - Pearl-style do(X=0) counterfactual intervention simulation via noisy-OR propagation
  - Intervention ROI estimation (cost vs avoided downtime value)
  - PROV-O JSON-LD explanation records for autonomous RME agents
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import networkx as nx

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LPG_PATH = ROOT / "data" / "graphs" / "lpg_payload.json"
DEFAULT_DOWNTIME_COST_PER_HR_USD = 4200.0  # Illustrative synthetic line-stoppage cost assumption


class CausalFaultEngine:
    def __init__(self, lpg_payload: Dict[str, Any]) -> None:
        self.payload = lpg_payload
        self.graph = nx.DiGraph()
        self.interventions: Dict[str, Dict[str, Any]] = {}
        self.assets: Dict[str, Dict[str, Any]] = {}
        self.fault_to_asset: Dict[str, str] = {}
        self._build_graph()

    @classmethod
    def from_lpg_file(cls, path: Path = DEFAULT_LPG_PATH) -> "CausalFaultEngine":
        payload = json.loads(path.read_text(encoding="utf-8"))
        return cls(payload)

    def _build_graph(self) -> None:
        for node in self.payload.get("nodes", []):
            lbl = node["label"]
            pk = node["pk_val"]
            props = node.get("props", {})
            if lbl == "FaultEvent":
                self.graph.add_node(
                    pk,
                    fault_id=pk,
                    fault_type=props.get("faultType", "FaultEvent"),
                    label=props.get("label", pk),
                    prior_prob=float(props.get("causalProbability", 0.5)),
                    severity=props.get("severity", "MEDIUM"),
                    occurred_at=props.get("occurredAt", ""),
                )
            elif lbl == "CounterfactualIntervention":
                self.interventions[pk] = dict(props)
            elif lbl == "Asset":
                self.assets[pk] = dict(props)

        for rel in self.payload.get("relationships", []):
            rtype = rel["type"]
            if rtype == "DIRECTLY_CAUSES":
                src = rel["from_val"]
                tgt = rel["to_val"]
                if src == tgt:
                    raise ValueError(f"Self-causation cycle detected on {src}")
                self.graph.add_edge(
                    src,
                    tgt,
                    weight=float(rel.get("props", {}).get("causalWeight", 0.5)),
                    mechanism=rel.get("props", {}).get("mechanism", ""),
                )
            elif rtype == "AFFECTS_ASSET":
                self.fault_to_asset[rel["from_val"]] = rel["to_val"]
            elif rtype == "MITIGATED_BY":
                inv_id = rel["to_val"]
                if inv_id in self.interventions:
                    self.interventions[inv_id]["target_fault"] = rel["from_val"]

        if not nx.is_directed_acyclic_graph(self.graph):
            cycles = list(nx.simple_cycles(self.graph))
            raise ValueError(f"Causal fault graph must be acyclic; found cycles: {cycles}")

    def _propagate_noisy_or(self, forced_zero: Set[str]) -> Dict[str, float]:
        """Compute fault probabilities along topological order using noisy-OR combination."""
        probs: Dict[str, float] = {}
        for node in nx.topological_sort(self.graph):
            if node in forced_zero:
                probs[node] = 0.0
                continue
            preds = list(self.graph.predecessors(node))
            if not preds:
                probs[node] = round(float(self.graph.nodes[node]["prior_prob"]), 6)
            else:
                q_none = 1.0
                for p in preds:
                    w = float(self.graph.edges[p, node]["weight"])
                    q_none *= max(0.0, 1.0 - probs[p] * w)
                probs[node] = round(1.0 - q_none, 6)
        return probs

    def trace_root_causes(self, target_fault_id: str) -> Dict[str, Any]:
        if target_fault_id not in self.graph:
            raise KeyError(f"Unknown fault event ID: {target_fault_id}")

        ancestors = nx.ancestors(self.graph, target_fault_id)
        roots = sorted(n for n in ancestors if self.graph.in_degree(n) == 0)
        if not roots and self.graph.in_degree(target_fault_id) == 0:
            roots = [target_fault_id]

        chains: List[Dict[str, Any]] = []
        for root in roots:
            for path in nx.all_simple_paths(self.graph, source=root, target=target_fault_id):
                path_prob = float(self.graph.nodes[root]["prior_prob"])
                steps: List[Dict[str, Any]] = []
                for idx in range(len(path) - 1):
                    u, v = path[idx], path[idx + 1]
                    edge = self.graph.edges[u, v]
                    path_prob *= float(edge["weight"])
                    steps.append(
                        {
                            "from": u,
                            "to": v,
                            "weight": float(edge["weight"]),
                            "mechanism": edge["mechanism"],
                        }
                    )
                chains.append(
                    {
                        "root_cause": root,
                        "root_label": self.graph.nodes[root]["label"],
                        "root_asset_id": self.fault_to_asset.get(root),
                        "path": path,
                        "path_length": len(path) - 1,
                        "cumulative_probability": round(path_prob, 6),
                        "steps": steps,
                    }
                )
        chains.sort(key=lambda c: c["cumulative_probability"], reverse=True)

        baseline = self._propagate_noisy_or(forced_zero=set())
        return {
            "target_fault_id": target_fault_id,
            "target_label": self.graph.nodes[target_fault_id]["label"],
            "baseline_probability": baseline[target_fault_id],
            "root_causes": roots,
            "causal_chain_count": len(chains),
            "causal_chains": chains,
            "all_node_probabilities": baseline,
        }

    def simulate_counterfactual(
        self,
        mitigated_fault_ids: Iterable[str],
        target_fault_id: str = "FLT-005",
        downtime_cost_per_hr_usd: float = DEFAULT_DOWNTIME_COST_PER_HR_USD,
    ) -> Dict[str, Any]:
        cut_set = set(mitigated_fault_ids)
        unknown = [f for f in cut_set if f not in self.graph]
        if unknown:
            raise KeyError(f"Unknown fault IDs in counterfactual cut set: {unknown}")
        if target_fault_id not in self.graph:
            raise KeyError(f"Unknown target fault ID: {target_fault_id}")

        baseline = self._propagate_noisy_or(forced_zero=set())
        intervened = self._propagate_noisy_or(forced_zero=cut_set)

        p_base = baseline[target_fault_id]
        p_after = intervened[target_fault_id]
        abs_reduction = round(max(0.0, p_base - p_after), 6)
        rel_reduction_pct = round((abs_reduction / p_base * 100.0) if p_base > 0 else 0.0, 2)

        matched_interventions: List[Dict[str, Any]] = []
        total_cost = 0.0
        total_avoided_hrs = 0.0
        for inv_id, inv in sorted(self.interventions.items()):
            if inv.get("target_fault") in cut_set:
                cost = float(inv.get("interventionCostUsd", 0.0))
                hrs = float(inv.get("expectedDowntimeAvoidedHrs", 0.0))
                total_cost += cost
                total_avoided_hrs += hrs
                matched_interventions.append(
                    {
                        "intervention_id": inv_id,
                        "label": inv.get("label", inv_id),
                        "target_fault": inv.get("target_fault"),
                        "target_component": inv.get("target_component"),
                        "cost_usd": cost,
                        "expected_downtime_avoided_hrs": hrs,
                    }
                )

        gross_benefit_usd = round(total_avoided_hrs * downtime_cost_per_hr_usd * (abs_reduction if abs_reduction > 0 else 1.0), 2)
        net_roi_ratio = round((gross_benefit_usd - total_cost) / total_cost, 2) if total_cost > 0 else None

        return {
            "do_intervention": sorted(cut_set),
            "target_fault_id": target_fault_id,
            "baseline_target_probability": p_base,
            "post_intervention_target_probability": p_after,
            "absolute_risk_reduction": abs_reduction,
            "relative_risk_reduction_pct": rel_reduction_pct,
            "matched_interventions": matched_interventions,
            "estimated_cost_usd": round(total_cost, 2),
            "estimated_avoided_downtime_hrs": round(total_avoided_hrs, 2),
            "risk_adjusted_savings_usd": gross_benefit_usd,
            "risk_adjusted_roi_multiple": net_roi_ratio,
            "assumptions": {
                "downtime_cost_per_hr_usd": downtime_cost_per_hr_usd,
                "propagation_model": "noisy-OR over acyclic causal fault DAG",
                "note": "Illustrative synthetic cost & probability assumptions for reference architecture.",
            },
        }

    def diagnose_with_prov(
        self,
        target_fault_id: str = "FLT-005",
        mitigated_fault_ids: Optional[Iterable[str]] = None,
    ) -> Dict[str, Any]:
        trace = self.trace_root_causes(target_fault_id)
        cuts = list(mitigated_fault_ids) if mitigated_fault_ids is not None else ["FLT-002"]
        counterfactual = self.simulate_counterfactual(cuts, target_fault_id=target_fault_id)
        ts = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        diag_id = f"urn:industrial:causal-diag:{target_fault_id}:{ts}"

        return {
            "@context": {
                "prov": "http://www.w3.org/ns/prov#",
                "ind": "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#",
                "esg": "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#",
            },
            "@id": diag_id,
            "@type": ["prov:Entity", "ind:FaultSituation"],
            "prov:generatedAtTime": ts,
            "prov:wasGeneratedBy": {
                "@id": f"urn:industrial:activity:causal-engine:{ts}",
                "@type": "prov:Activity",
                "prov:wasAssociatedWith": "reasoning/causal_fault_engine.py:v1.0.0",
                "prov:used": [
                    "data/graphs/lpg_payload.json",
                    "ontology/bfo_cco_iof_digital_twin.ttl",
                ],
            },
            "summary": (
                f"Target {target_fault_id} has {trace['causal_chain_count']} causal chains "
                f"(baseline P={trace['baseline_probability']:.4f}); "
                f"do({', '.join(counterfactual['do_intervention'])}=0) reduces risk to "
                f"P={counterfactual['post_intervention_target_probability']:.4f} "
                f"({counterfactual['relative_risk_reduction_pct']:.1f}% relative reduction)."
            ),
            "root_cause_trace": trace,
            "counterfactual_analysis": counterfactual,
        }


if __name__ == "__main__":
    engine = CausalFaultEngine.from_lpg_file()
    output = engine.diagnose_with_prov(target_fault_id="FLT-005", mitigated_fault_ids=["FLT-002"])
    print(json.dumps(output, indent=2))
    sys.exit(0)