"""Security classification gate & partner anonymizer (PUBLIC / INTERNAL / PARTNER / CLASSIFIED).

Enforces:
  - Fail-closed tier filtering with transitive classification inheritance for unlabeled linked nodes.
  - Removal of dangling edges pointing to redacted nodes.
  - Scrubbing of PII (ownerEmail) and sensitive commercial/security fields (internalCostUsd, classifiedNote).
  - Deterministic pseudonymization of supplier identities for external exports.
  - Automated post-export zero-leak verification audit.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PAYLOAD = ROOT / "data" / "graphs" / "lpg_payload.json"
DEFAULT_EXPORT_DIR = ROOT / "data" / "exports"
REPORTS_DIR = ROOT / "reports"

ALLOWED_TIERS: Dict[str, Set[str]] = {
    "PUBLIC": {"PUBLIC"},
    "PARTNER": {"PUBLIC", "PARTNER"},
    "INTERNAL": {"PUBLIC", "PARTNER", "INTERNAL"},
    "CLASSIFIED": {"PUBLIC", "PARTNER", "INTERNAL", "CLASSIFIED"},
}

STRICTNESS_ORDER = {"PUBLIC": 0, "PARTNER": 1, "INTERNAL": 2, "CLASSIFIED": 3}

SENSITIVE_KEYS = {
    "ownerEmail",
    "owner_email",
    "internalCostUsd",
    "internal_replacement_cost_usd",
    "classifiedNote",
    "classified_security_note",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def _alias(raw_value: str, prefix: str, salt: str = "industrial-fabric-2026") -> str:
    digest = hashlib.sha256(f"{salt}:{raw_value}".encode("utf-8")).hexdigest()[:8].upper()
    return f"{prefix}-{digest}"


def _node_key(node: Dict[str, Any]) -> Tuple[str, str]:
    return (node["label"], str(node["pk_val"]))


def _infer_effective_classifications(
    nodes: List[Dict[str, Any]],
    relationships: List[Dict[str, Any]],
) -> Tuple[Dict[Tuple[str, str], str], Set[Tuple[str, str]]]:
    explicit: Dict[Tuple[str, str], str] = {}
    effective: Dict[Tuple[str, str], str] = {}
    for n in nodes:
        nk = _node_key(n)
        cls = n.get("props", {}).get("dataClassification")
        if cls in STRICTNESS_ORDER:
            explicit[nk] = cls
            effective[nk] = cls

    adj: Dict[Tuple[str, str], Set[Tuple[str, str]]] = defaultdict(set)
    for rel in relationships:
        src = (rel["from_label"], str(rel["from_val"]))
        tgt = (rel["to_label"], str(rel["to_val"]))
        adj[src].add(tgt)
        adj[tgt].add(src)

    # Fixed-point propagation: unlabeled nodes inherit the strictest reachable neighbor tier
    changed = True
    while changed:
        changed = False
        for n in nodes:
            nk = _node_key(n)
            if nk in explicit:
                continue
            neighbor_tiers = [effective[nb] for nb in adj.get(nk, set()) if nb in effective]
            if not neighbor_tiers:
                continue
            strictest = max(neighbor_tiers, key=lambda t: STRICTNESS_ORDER[t])
            if effective.get(nk) != strictest:
                effective[nk] = strictest
                changed = True

    # Fail-closed default for completely unlinked unlabeled nodes
    all_keys = {_node_key(n) for n in nodes}
    for nk in all_keys:
        if nk not in effective:
            effective[nk] = "INTERNAL"

    classified_keys = {nk for nk, tier in effective.items() if tier == "CLASSIFIED"}
    return effective, classified_keys


def sanitize_lpg_export(
    payload: Dict[str, Any],
    audience: str = "PARTNER",
    pseudonymize_suppliers: bool = True,
) -> Dict[str, Any]:
    audience_upper = audience.upper()
    if audience_upper not in ALLOWED_TIERS:
        raise ValueError(f"Unsupported audience tier '{audience}'. Choose from {sorted(ALLOWED_TIERS)}")

    allowed = ALLOWED_TIERS[audience_upper]
    nodes = payload.get("nodes", [])
    relationships = payload.get("relationships", [])
    effective, _ = _infer_effective_classifications(nodes, relationships)

    kept_nodes: List[Dict[str, Any]] = []
    kept_keys: Set[Tuple[str, str]] = set()
    blocked_nodes: List[Tuple[str, str, str]] = []
    supplier_alias_map: Dict[str, str] = {}

    for node in nodes:
        nk = _node_key(node)
        eff_cls = effective[nk]
        if eff_cls not in allowed:
            blocked_nodes.append((nk[0], nk[1], eff_cls))
            continue

        props = {
            k: v
            for k, v in node.get("props", {}).items()
            if k not in SENSITIVE_KEYS or audience_upper == "CLASSIFIED"
        }
        pk_val = str(node["pk_val"])
        if audience_upper in {"PUBLIC", "PARTNER"} and pseudonymize_suppliers and node["label"] == "Supplier":
            alias_id = _alias(pk_val, "ANON-SUP")
            supplier_alias_map[pk_val] = alias_id
            pk_val = alias_id
            props["supplierId"] = alias_id
            if audience_upper == "PUBLIC":
                props["label"] = f"Redacted Industrial Supplier ({alias_id[-4:]})"
                props["lei"] = "REDACTED-PUBLIC-TIER"
            else:
                props["label"] = f"Approved Partner Supplier ({alias_id[-4:]})"

        kept_nodes.append(
            {
                "label": node["label"],
                "pk_key": node["pk_key"],
                "pk_val": pk_val,
                "effective_classification": eff_cls,
                "props": props,
            }
        )
        kept_keys.add(nk)

    kept_rels: List[Dict[str, Any]] = []
    blocked_rels = 0
    for rel in relationships:
        src = (rel["from_label"], str(rel["from_val"]))
        tgt = (rel["to_label"], str(rel["to_val"]))
        if src not in kept_keys or tgt not in kept_keys:
            blocked_rels += 1
            continue
        from_val = supplier_alias_map.get(rel["from_val"], rel["from_val"]) if rel["from_label"] == "Supplier" else rel["from_val"]
        to_val = supplier_alias_map.get(rel["to_val"], rel["to_val"]) if rel["to_label"] == "Supplier" else rel["to_val"]
        kept_rels.append(
            {
                "type": rel["type"],
                "from_label": rel["from_label"],
                "from_key": rel["from_key"],
                "from_val": from_val,
                "to_label": rel["to_label"],
                "to_key": rel["to_key"],
                "to_val": to_val,
                "props": dict(rel.get("props", {})),
            }
        )

    export_doc: Dict[str, Any] = {
        "schema_version": payload.get("schema_version", "1.1.0"),
        "audience_tier": audience_upper,
        "pseudonymized_suppliers": pseudonymize_suppliers and audience_upper in {"PUBLIC", "PARTNER"},
        "node_count": len(kept_nodes),
        "relationship_count": len(kept_rels),
        "redacted_node_count": len(blocked_nodes),
        "redacted_relationship_count": blocked_rels,
        "nodes": kept_nodes,
        "relationships": kept_rels,
    }

    # Automated zero-leak check against blocked IDs, classified markers, and PII emails
    serialized = json.dumps(export_doc)
    leaks: List[str] = []
    if audience_upper in {"PUBLIC", "PARTNER"}:
        for label, pk_val, eff_cls in blocked_nodes:
            if pk_val in serialized:
                leaks.append(f"Blocked {label} ID leaked: {pk_val} ({eff_cls})")
        for sk in ("ownerEmail", "internalCostUsd", "classifiedNote", "Dual-use high-output"):
            if sk in serialized:
                leaks.append(f"Sensitive marker leaked: {sk}")
        email_hits = EMAIL_RE.findall(serialized)
        if email_hits:
            leaks.append(f"PII email leaked: {email_hits}")

    export_doc["zero_leak_audit"] = {
        "passed": len(leaks) == 0,
        "leak_count": len(leaks),
        "leaks": leaks,
    }
    return export_doc


def run_anonymizer_exports(
    payload_path: Path = DEFAULT_PAYLOAD,
    export_dir: Path = DEFAULT_EXPORT_DIR,
    reports_dir: Path = REPORTS_DIR,
) -> Dict[str, Any]:
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    export_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    partner_doc = sanitize_lpg_export(payload, audience="PARTNER", pseudonymize_suppliers=True)
    public_doc = sanitize_lpg_export(payload, audience="PUBLIC", pseudonymize_suppliers=True)

    (export_dir / "partner_export_sanitized.json").write_text(
        json.dumps(partner_doc, indent=2), encoding="utf-8"
    )
    (export_dir / "public_export_sanitized.json").write_text(
        json.dumps(public_doc, indent=2), encoding="utf-8"
    )

    audit = {
        "status": "PASS"
        if partner_doc["zero_leak_audit"]["passed"] and public_doc["zero_leak_audit"]["passed"]
        else "FAIL",
        "source_nodes": payload["node_count"],
        "source_relationships": payload["relationship_count"],
        "partner_tier": {
            "nodes": partner_doc["node_count"],
            "relationships": partner_doc["relationship_count"],
            "redacted_nodes": partner_doc["redacted_node_count"],
            "redacted_relationships": partner_doc["redacted_relationship_count"],
            "zero_leak_audit": partner_doc["zero_leak_audit"],
        },
        "public_tier": {
            "nodes": public_doc["node_count"],
            "relationships": public_doc["relationship_count"],
            "redacted_nodes": public_doc["redacted_node_count"],
            "redacted_relationships": public_doc["redacted_relationship_count"],
            "zero_leak_audit": public_doc["zero_leak_audit"],
        },
    }
    (reports_dir / "partner_security_audit.json").write_text(
        json.dumps(audit, indent=2), encoding="utf-8"
    )
    return audit


if __name__ == "__main__":
    result = run_anonymizer_exports()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["status"] == "PASS" else 1)