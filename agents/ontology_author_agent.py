"""Ontology Authoring Agent:
Technical manual (.md) -> structured JSON IR + OWL 2 DL TBox/ABox TTL diffs
  -> syntax / Jena riot (if installed) / OWL 2 DL hygiene / disjointness /
     ROBOT HermiT (if installed) / SHACL / SPARQL CQ gate
  -> evaluated PR proposal package.

Note: In production, an LLM extractor can emit the exact JSON IR consumed by
proposal_to_ttl_diff() and validate_proposal(). Here extraction is deterministic
over structured manual sections so CI and offline runs stay reproducible.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx
from pyshacl import validate
from rdflib import Graph, Literal, Namespace, OWL, RDF, RDFS, URIRef, XSD
from rdflib.namespace import SH

from scripts.check_phase1 import (
    check_owl2_dl_property_hygiene,
    collect_disjoint_pairs,
    get_ancestors,
)

ROOT = Path(__file__).resolve().parent.parent
SHAPES_PATH = ROOT / "rules" / "industrial_guardrails.shacl.ttl"
CORE_ONTOLOGIES = [
    ROOT / "ontology" / "bfo_cco_iof_digital_twin.ttl",
    ROOT / "ontology" / "ssn_sosa_esg_energy.ttl",
    ROOT / "ontology" / "maintenance_esg_taxonomy.skos.ttl",
]

IND_NS = "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#"
ESG_NS = "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#"
IOF_NS = "https://spec.industrialontologies.org/ontology/core/Core/"
CCO_NS = "http://www.ontologyrepository.com/CommonCoreOntologies/"
BFO_NS = "http://purl.obolibrary.org/obo/"
EX_NS = "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/data#"
DCTERMS_NS = "http://purl.org/dc/terms/"

PREFIXES = {
    "ind": IND_NS,
    "esg": ESG_NS,
    "iof": IOF_NS,
    "cco": CCO_NS,
    "bfo": BFO_NS,
    "ex": EX_NS,
    "xsd": str(XSD),
    "dcterms": DCTERMS_NS,
}

IND = Namespace(IND_NS)
ESG = Namespace(ESG_NS)
CCO = Namespace(CCO_NS)
BFO = Namespace(BFO_NS)
IOF = Namespace(IOF_NS)
EX = Namespace(EX_NS)
DCTERMS = Namespace(DCTERMS_NS)

CLASS_IND_MAP = {
    "PUBLIC": IND.PublicClass,
    "INTERNAL": IND.InternalClass,
    "PARTNER": IND.PartnerClass,
    "CLASSIFIED": IND.ClassifiedClass,
}


def _expand(curie: str) -> URIRef:
    if curie.startswith("http://") or curie.startswith("https://"):
        return URIRef(curie)
    prefix, local = curie.split(":", 1)
    if prefix not in PREFIXES:
        raise ValueError(f"Unknown CURIE prefix '{prefix}' in '{curie}'")
    return URIRef(PREFIXES[prefix] + local)


def _uri_id(raw: str) -> str:
    return raw.replace("-", "_")


def _load_core_graph() -> Graph:
    merged = Graph()
    for p in CORE_ONTOLOGIES:
        merged.parse(p, format="turtle")
    return merged


def extract_manual_proposal(manual_path: Path) -> Dict[str, Any]:
    lines = manual_path.read_text(encoding="utf-8").splitlines()
    title = manual_path.stem
    meta: Dict[str, str] = {}
    classes: List[Dict[str, str]] = []
    properties: List[Dict[str, str]] = []
    faults: List[Dict[str, Any]] = []
    causal_edges: List[Dict[str, Any]] = []
    rules: List[Dict[str, str]] = []

    for raw in lines:
        line = raw.strip()
        if line.startswith("# ") and title == manual_path.stem:
            title = line[2:].strip()
            continue
        if not line.startswith("- "):
            continue
        body = line[2:].strip()
        if "|" in body:
            parts = [p.strip() for p in body.split("|")]
            tag = parts[0].upper()
            if tag == "CLASS" and len(parts) >= 5:
                prefix = "esg" if parts[2].startswith("esg:") or "Threshold" in parts[1] else "ind"
                classes.append(
                    {
                        "curie": f"{prefix}:{parts[1]}",
                        "local_name": parts[1],
                        "parent_curie": parts[2],
                        "label_en": parts[3],
                        "comment": parts[4],
                    }
                )
            elif tag == "PROP" and len(parts) >= 5:
                prefix = "esg" if parts[2].startswith("esg:") else "ind"
                properties.append(
                    {
                        "curie": f"{prefix}:{parts[1]}",
                        "local_name": parts[1],
                        "domain_curie": parts[2],
                        "range_xsd": parts[3],
                        "label_en": parts[4],
                    }
                )
            elif tag == "FAULT" and len(parts) >= 7:
                faults.append(
                    {
                        "fault_id": parts[1],
                        "fault_type": parts[2],
                        "causal_probability": float(parts[3]),
                        "severity": parts[4],
                        "confidence_score": float(parts[5]),
                        "source_span": parts[6],
                    }
                )
            elif tag == "CAUSAL" and len(parts) >= 5:
                causal_edges.append(
                    {
                        "source": parts[1],
                        "target": parts[2],
                        "weight": float(parts[3]),
                        "mechanism": parts[4],
                    }
                )
            elif tag == "RULE" and len(parts) >= 5:
                rules.append(
                    {
                        "rule_id": parts[1],
                        "summary": parts[2],
                        "threshold": parts[3],
                        "unit": parts[4],
                    }
                )
        elif ":" in body:
            k, v = body.split(":", 1)
            meta[k.strip().upper()] = v.strip()

    return {
        "manual_file": manual_path.name,
        "doc_id": meta.get("DOC_ID", manual_path.stem.upper()),
        "doc_title": title,
        "asset_id": meta.get("ASSET_ID", "AST-DE-401"),
        "site_code": meta.get("SITE_CODE", "SITE-DE-01"),
        "data_classification": meta.get("DATA_CLASSIFICATION", "INTERNAL"),
        "proposed_classes": classes,
        "proposed_properties": properties,
        "extracted_faults": faults,
        "extracted_causal_edges": causal_edges,
        "maintenance_rules": rules,
    }


def proposal_to_ttl_diff(proposal: Dict[str, Any]) -> Tuple[str, str]:
    slug = proposal["manual_file"].replace(".md", "").replace("_", "-")
    ts = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    # 1. TBox OWL 2 DL diff graph
    tbox = Graph()
    for pfx, ns in (("ind", IND), ("esg", ESG), ("cco", CCO), ("iof", IOF), ("bfo", BFO), ("dcterms", DCTERMS)):
        tbox.bind(pfx, ns)

    ont_uri = URIRef(
        f"https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/proposals/{slug}/tbox"
    )
    tbox.add((ont_uri, RDF.type, OWL.Ontology))
    tbox.add((ont_uri, OWL.imports, URIRef(IND_NS.rstrip("#"))))
    tbox.add((ont_uri, OWL.imports, URIRef(ESG_NS.rstrip("#"))))
    tbox.add((ont_uri, RDFS.label, Literal(f"Proposed TBox Extension from {proposal['manual_file']}", lang="en")))
    tbox.add((DCTERMS.title, RDF.type, OWL.AnnotationProperty))
    tbox.add((DCTERMS.source, RDF.type, OWL.AnnotationProperty))
    tbox.add((ont_uri, DCTERMS.source, Literal(proposal["doc_id"])))

    for cls in proposal["proposed_classes"]:
        curi = _expand(cls["curie"])
        parent_uri = _expand(cls["parent_curie"])
        tbox.add((curi, RDF.type, OWL.Class))
        tbox.add((curi, RDFS.subClassOf, parent_uri))
        tbox.add((curi, RDFS.label, Literal(cls["label_en"], lang="en")))
        tbox.add((curi, RDFS.comment, Literal(cls["comment"], lang="en")))
        tbox.add((curi, DCTERMS.source, Literal(proposal["doc_id"])))
        for extra_parent in cls.get("extra_parents", []):
            tbox.add((curi, RDFS.subClassOf, _expand(extra_parent)))

    for prop in proposal["proposed_properties"]:
        puri = _expand(prop["curie"])
        tbox.add((puri, RDF.type, OWL.DatatypeProperty))
        tbox.add((puri, RDFS.domain, _expand(prop["domain_curie"])))
        tbox.add((puri, RDFS.range, _expand(prop["range_xsd"])))
        tbox.add((puri, RDFS.label, Literal(prop["label_en"], lang="en")))
        tbox.add((puri, DCTERMS.source, Literal(proposal["doc_id"])))

    # 2. ABox diff graph (validated by SHACL [IND-11] & [IND-12])
    abox = Graph()
    for pfx, ns in (("ind", IND), ("esg", ESG), ("ex", EX)):
        abox.bind(pfx, ns)

    doc_uri = EX[_uri_id(proposal["doc_id"])]
    abox.add((doc_uri, RDF.type, ESG.SourceDocument))
    abox.add((doc_uri, RDFS.label, Literal(proposal["doc_title"], lang="en")))

    cls_map = {c["local_name"]: _expand(c["curie"]) for c in proposal["proposed_classes"]}
    for flt in proposal["extracted_faults"]:
        furi = EX[_uri_id(flt["fault_id"])]
        abox.add((furi, RDF.type, IND.FaultEvent))
        ft = flt["fault_type"]
        if ft in cls_map:
            abox.add((furi, RDF.type, cls_map[ft]))
        elif ft != "FaultEvent":
            abox.add((furi, RDF.type, IND[ft]))
        abox.add((furi, RDFS.label, Literal(f"{ft} ({flt['fault_id']})", lang="en")))
        abox.add((furi, IND.causalProbability, Literal(Decimal(str(flt["causal_probability"])), datatype=XSD.decimal)))
        abox.add((furi, IND.affectsAsset, EX[_uri_id(proposal["asset_id"])]))
        abox.add(
            (
                furi,
                IND.hasDataClassification,
                CLASS_IND_MAP.get(proposal["data_classification"], IND.InternalClass),
            )
        )
        for extra_cls in flt.get("extra_types", []):
            abox.add((furi, RDF.type, _expand(extra_cls)))

        if not flt.get("omit_citation", False):
            cit_uri = EX[f"CIT_{_uri_id(flt['fault_id'])}"]
            abox.add((furi, ESG.hasCitation, cit_uri))
            abox.add((cit_uri, RDF.type, ESG.ClaimCitation))
            abox.add((cit_uri, ESG.confidenceScore, Literal(Decimal(str(flt["confidence_score"])), datatype=XSD.decimal)))
            abox.add((cit_uri, ESG.sourceSpan, Literal(flt["source_span"], datatype=XSD.string)))
            abox.add((cit_uri, ESG.citesDocument, doc_uri))
            abox.add((cit_uri, ESG.extractionModel, Literal("ontology-author-agent-v1", datatype=XSD.string)))
            abox.add((cit_uri, ESG.evidenceTimestamp, Literal(ts, datatype=XSD.dateTime)))

    for edge in proposal["extracted_causal_edges"]:
        abox.add((EX[_uri_id(edge["source"])], IND.directlyCauses, EX[_uri_id(edge["target"])]))

    return tbox.serialize(format="turtle"), abox.serialize(format="turtle")


def _run_optional_cli(tool_name: str, cmd: List[str]) -> Dict[str, Any]:
    binary = shutil.which(tool_name)
    if not binary:
        return {"tool": tool_name, "available": False, "passed": True, "status": "skipped_cli_not_installed"}
    proc = subprocess.run([binary, *cmd], capture_output=True, text=True, timeout=60)
    return {
        "tool": tool_name,
        "available": True,
        "passed": proc.returncode == 0,
        "status": "PASS" if proc.returncode == 0 else "FAIL",
        "stderr": proc.stderr.strip()[:500],
    }


def _check_disjointness(core_g: Graph, tbox_g: Graph, abox_g: Graph) -> List[str]:
    merged = Graph()
    merged += core_g
    merged += tbox_g
    disjoint_pairs = collect_disjoint_pairs(merged)
    conflicts: List[str] = []

    # TBox class satisfiability check: subclass of two disjoint ancestors
    for cls in set(tbox_g.subjects(RDF.type, OWL.Class)):
        if not isinstance(cls, URIRef):
            continue
        ancs = list(get_ancestors(merged, cls))
        for i in range(len(ancs)):
            for j in range(i + 1, len(ancs)):
                if (ancs[i], ancs[j]) in disjoint_pairs:
                    conflicts.append(
                        f"Unsatisfiable class {cls}: inherits disjoint {ancs[i]} & {ancs[j]}"
                    )

    # ABox individual disjointness check
    ind_types: Dict[URIRef, Set[URIRef]] = defaultdict(set)
    for s, o in abox_g.subject_objects(RDF.type):
        if isinstance(s, URIRef) and isinstance(o, URIRef) and o not in (OWL.NamedIndividual, OWL.Ontology):
            ind_types[s].add(o)
    for indiv, dtypes in ind_types.items():
        anc_map = {c: get_ancestors(merged, c) for c in dtypes}
        clist = list(dtypes)
        for i in range(len(clist)):
            for j in range(i + 1, len(clist)):
                for a1 in anc_map[clist[i]]:
                    for a2 in anc_map[clist[j]]:
                        if (a1, a2) in disjoint_pairs:
                            conflicts.append(f"Disjoint individual {indiv}: {a1} DISJOINT {a2}")
    return sorted(set(conflicts))


def validate_proposal(
    proposal: Dict[str, Any],
    out_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    tbox_ttl, abox_ttl = proposal_to_ttl_diff(proposal)
    core_g = _load_core_graph()
    tbox_g = Graph().parse(data=tbox_ttl, format="turtle")
    abox_g = Graph().parse(data=abox_ttl, format="turtle")
    shapes_g = Graph().parse(SHAPES_PATH, format="turtle")

    merged_tbox = Graph()
    merged_tbox += core_g
    merged_tbox += tbox_g

    # Optional external CLI checks (run automatically when riot/robot exist in CI)
    with tempfile.TemporaryDirectory() as tmp:
        tbox_file = Path(tmp) / "tbox_diff.ttl"
        abox_file = Path(tmp) / "abox_diff.ttl"
        tbox_file.write_text(tbox_ttl, encoding="utf-8")
        abox_file.write_text(abox_ttl, encoding="utf-8")
        riot_tbox = _run_optional_cli("riot", ["--validate", str(tbox_file)])
        riot_abox = _run_optional_cli("riot", ["--validate", str(abox_file)])
        robot_check = (
            _run_optional_cli("robot", ["reason", "--reasoner", "HermiT", "--input", str(tbox_file)])
            if shutil.which("robot")
            else {"tool": "robot", "available": False, "passed": True, "status": "skipped_cli_not_installed"}
        )

    # 1. OWL 2 DL property hygiene
    dl_issues = check_owl2_dl_property_hygiene(merged_tbox)

    # 2. Disjointness / satisfiability check
    disjoint_conflicts = _check_disjointness(core_g, tbox_g, abox_g)

    # 3. SHACL guardrail validation on ABox
    shacl_conforms, _, shacl_report = validate(
        abox_g, shacl_graph=shapes_g, inference="none", abort_on_first=False
    )

    # 4. SPARQL Competency Queries (CQ-AG-01..03)
    cq1_rows = list(
        tbox_g.query(
            """
            PREFIX owl: <http://www.w3.org/2002/07/owl#>
            PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
            SELECT ?c WHERE {
              ?c a owl:Class .
              FILTER NOT EXISTS {
                ?c rdfs:subClassOf ?p ;
                   rdfs:label ?lbl .
                FILTER (LANG(?lbl) = "en")
              }
            }
            """
        )
    )
    cq2_rows = list(
        abox_g.query(
            """
            PREFIX ind: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#>
            PREFIX esg: <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#>
            SELECT ?f WHERE {
              ?f a ind:FaultEvent .
              FILTER NOT EXISTS {
                ?f esg:hasCitation ?cit .
                ?cit esg:confidenceScore ?conf ;
                     esg:citesDocument ?doc .
                FILTER (?conf >= 0.70)
              }
            }
            """
        )
    )
    cg = nx.DiGraph()
    for s, o in abox_g.subject_objects(IND.directlyCauses):
        cg.add_edge(str(s), str(o))
    cq3_acyclic = nx.is_directed_acyclic_graph(cg) if len(cg) > 0 else True

    cq_results = {
        "CQ-AG-01_classes_anchored_with_en_label": len(cq1_rows) == 0,
        "CQ-AG-02_faults_cited_ge_070": len(cq2_rows) == 0,
        "CQ-AG-03_causal_edges_acyclic": cq3_acyclic,
    }

    checks_passed = (
        riot_tbox["passed"]
        and riot_abox["passed"]
        and robot_check["passed"]
        and len(dl_issues) == 0
        and len(disjoint_conflicts) == 0
        and bool(shacl_conforms)
        and all(cq_results.values())
    )
    decision = "APPROVE_PR" if checks_passed else "REJECT_PR"

    evaluation: Dict[str, Any] = {
        "manual_file": proposal["manual_file"],
        "doc_id": proposal["doc_id"],
        "asset_id": proposal["asset_id"],
        "pr_decision": decision,
        "stats": {
            "proposed_classes": len(proposal["proposed_classes"]),
            "proposed_properties": len(proposal["proposed_properties"]),
            "extracted_faults": len(proposal["extracted_faults"]),
            "extracted_causal_edges": len(proposal["extracted_causal_edges"]),
            "tbox_triples": len(tbox_g),
            "abox_triples": len(abox_g),
        },
        "checks": {
            "riot_tbox": riot_tbox,
            "riot_abox": riot_abox,
            "robot_hermit": robot_check,
            "owl2_dl_hygiene": {"passed": len(dl_issues) == 0, "issues": dl_issues},
            "disjointness_check": {"passed": len(disjoint_conflicts) == 0, "conflicts": disjoint_conflicts},
            "shacl_gate": {
                "passed": bool(shacl_conforms),
                "report_excerpt": "" if shacl_conforms else shacl_report[:400],
            },
            "sparql_cqs": {"passed": all(cq_results.values()), "details": cq_results},
        },
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "proposal.json").write_text(json.dumps(proposal, indent=2), encoding="utf-8")
        (out_dir / "tbox_diff.ttl").write_text(tbox_ttl, encoding="utf-8")
        (out_dir / "abox_diff.ttl").write_text(abox_ttl, encoding="utf-8")
        pr_md = [
            f"# Ontology PR Proposal — `{proposal['doc_id']}` ({proposal['manual_file']})",
            "",
            f"- **Decision:** `{decision}`",
            f"- **Target asset:** `{proposal['asset_id']}` (`{proposal['site_code']}`)",
            f"- **Classification:** `{proposal['data_classification']}`",
            f"- **Diff size:** `{len(proposal['proposed_classes'])}` classes, `{len(proposal['proposed_properties'])}` properties, `{len(proposal['extracted_faults'])}` faults, `{len(proposal['extracted_causal_edges'])}` causal edges",
            "",
            "## Automated Gate Results",
            f"- OWL 2 DL hygiene: `{evaluation['checks']['owl2_dl_hygiene']['passed']}`",
            f"- Disjointness & satisfiability: `{evaluation['checks']['disjointness_check']['passed']}`",
            f"- SHACL guardrails: `{evaluation['checks']['shacl_gate']['passed']}`",
            f"- SPARQL CQs (`CQ-AG-01..03`): `{evaluation['checks']['sparql_cqs']['passed']}`",
            f"- Jena `riot`: `{riot_tbox['status']}` / ROBOT `HermiT`: `{robot_check['status']}`",
            "",
        ]
        (out_dir / "pr_description.md").write_text("\n".join(pr_md), encoding="utf-8")

    return evaluation


def author_from_manual(manual_path: Path, out_dir: Optional[Path] = None) -> Dict[str, Any]:
    proposal = extract_manual_proposal(manual_path)
    return validate_proposal(proposal, out_dir=out_dir)


if __name__ == "__main__":
    default_manual = Path(__file__).resolve().parent / "raw_manuals" / "pump_p401_manual.md"
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else default_manual
    out = author_from_manual(target)
    print(json.dumps(out, indent=2))
    sys.exit(0 if out["pr_decision"] == "APPROVE_PR" else 1)