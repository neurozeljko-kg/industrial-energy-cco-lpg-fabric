"""Phase 1 verification: files, offline catalogs, OWL 2 DL hygiene, SKOS, LPG schema & negative disjointness proofs."""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

import yaml
from rdflib import Graph, OWL, RDF, RDFS, URIRef
from rdflib.collection import Collection

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = [
    "LICENSE",
    ".gitignore",
    ".env.example",
    "pyproject.toml",
    "Makefile",
    "Dockerfile",
    "docker-compose.yml",
    "ontology/catalog-v001.xml",
    "ontology/bfo_cco_iof_digital_twin.ttl",
    "ontology/ssn_sosa_esg_energy.ttl",
    "ontology/maintenance_esg_taxonomy.skos.ttl",
    "ontology/canonical_lpg_schema.yaml",
    "tests/owl-negative/catalog-v001.xml",
    "tests/owl-negative/neg_01_continuant_as_occurrent.ttl",
    "tests/owl-negative/neg_02_sensor_as_facility.ttl",
    "tests/owl-negative/neg_03_fault_event_as_equipment.ttl",
    "tests/owl-negative/neg_04_role_as_quality.ttl",
    "tests/owl-negative/neg_05_scope1_as_scope2.ttl",
]

PREFIX_MAP = {
    "ind": "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#",
    "esg": "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#",
    "iof": "https://spec.industrialontologies.org/ontology/core/Core/",
    "sosa": "http://www.w3.org/ns/sosa/",
}


def expand_curie(curie: str) -> URIRef:
    prefix, local = curie.split(":", 1)
    if prefix not in PREFIX_MAP:
        raise ValueError(f"Unknown CURIE prefix '{prefix}' in '{curie}'")
    return URIRef(PREFIX_MAP[prefix] + local)


def check_catalog(catalog_path: Path) -> Dict[str, str]:
    tree = ET.parse(catalog_path)
    root = tree.getroot()
    ns = {"cat": "urn:oasis:names:tc:entity:xmlns:xml:catalog"}
    entries: Dict[str, str] = {}
    for elem in root.findall("cat:uri", ns):
        name = elem.attrib["name"]
        uri = elem.attrib["uri"]
        target = (catalog_path.parent / uri).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Catalog {catalog_path} target missing: {uri} -> {target}")
        entries[name] = str(target)
    if not entries:
        raise ValueError(f"Catalog {catalog_path} has no <uri> entries")
    return entries


def get_ancestors(g: Graph, cls: URIRef) -> Set[URIRef]:
    visited: Set[URIRef] = set()
    stack = [cls]
    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        for parent in g.objects(node, RDFS.subClassOf):
            if isinstance(parent, URIRef) and parent not in visited:
                stack.append(parent)
    return visited


def collect_disjoint_pairs(g: Graph) -> Set[Tuple[URIRef, URIRef]]:
    pairs: Set[Tuple[URIRef, URIRef]] = set()
    for s, o in g.subject_objects(OWL.disjointWith):
        if isinstance(s, URIRef) and isinstance(o, URIRef):
            pairs.add((s, o))
            pairs.add((o, s))
    for node in g.subjects(RDF.type, OWL.AllDisjointClasses):
        members_node = next(g.objects(node, OWL.members), None)
        if members_node is None:
            raise ValueError("AllDisjointClasses blank node missing owl:members")
        members = [m for m in Collection(g, members_node) if isinstance(m, URIRef)]
        if len(members) < 2:
            raise ValueError(f"AllDisjointClasses has fewer than 2 members: {members}")
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                pairs.add((members[i], members[j]))
                pairs.add((members[j], members[i]))
    return pairs


def check_owl2_dl_property_hygiene(g: Graph) -> List[str]:
    issues: List[str] = []
    transitive = set(g.subjects(RDF.type, OWL.TransitiveProperty))
    simple_only = (
        set(g.subjects(RDF.type, OWL.IrreflexiveProperty))
        | set(g.subjects(RDF.type, OWL.AsymmetricProperty))
        | set(g.subjects(RDF.type, OWL.FunctionalProperty))
    )
    for prop in sorted(transitive & simple_only, key=str):
        issues.append(f"OWL 2 DL violation: {prop} is both Transitive and simple-only")
    return issues


def main() -> int:
    print("=== INDUSTRIAL ENERGY CCO/LPG FABRIC — PHASE 1 VERIFICATION ===")
    errors: List[str] = []
    report: Dict[str, object] = {"phase": 1, "status": "PENDING", "checks": {}}

    # 1. Required files
    missing = [rel for rel in REQUIRED_FILES if not (ROOT / rel).is_file()]
    if missing:
        errors.append(f"Missing required files: {missing}")
        print(f"  [FAIL] Missing files: {missing}")
        return 1
    print(f"  [PASS] All {len(REQUIRED_FILES)} required Phase 1 files present")
    report["checks"]["required_files"] = len(REQUIRED_FILES)

    # 2. Offline catalogs
    ont_cat = check_catalog(ROOT / "ontology/catalog-v001.xml")
    neg_cat = check_catalog(ROOT / "tests/owl-negative/catalog-v001.xml")
    print(f"  [PASS] Offline catalogs valid (ontology={len(ont_cat)}, negative={len(neg_cat)})")
    report["checks"]["catalogs"] = {"ontology": len(ont_cat), "negative": len(neg_cat)}

    # 3. Parse core ontologies & SKOS
    core_files = [
        "ontology/bfo_cco_iof_digital_twin.ttl",
        "ontology/ssn_sosa_esg_energy.ttl",
        "ontology/maintenance_esg_taxonomy.skos.ttl",
    ]
    merged = Graph()
    module_stats: Dict[str, Dict[str, int]] = {}
    for rel in core_files:
        g = Graph()
        g.parse(ROOT / rel, format="turtle")
        merged += g
        for imp in g.objects(None, OWL.imports):
            if str(imp) not in ont_cat:
                errors.append(f"Unresolved owl:imports in {rel}: {imp}")
        stats = {
            "triples": len(g),
            "classes": len(set(g.subjects(RDF.type, OWL.Class))),
            "object_properties": len(set(g.subjects(RDF.type, OWL.ObjectProperty))),
            "data_properties": len(set(g.subjects(RDF.type, OWL.DatatypeProperty))),
            "named_individuals": len(set(g.subjects(RDF.type, OWL.NamedIndividual))),
        }
        module_stats[rel] = stats
        print(
            f"  [PASS] Parsed {rel} "
            f"(triples={stats['triples']}, classes={stats['classes']}, "
            f"objProps={stats['object_properties']}, dataProps={stats['data_properties']})"
        )
    report["checks"]["modules"] = module_stats

    # 4. SKOS bilingual coverage check
    skos_g = Graph()
    skos_g.parse(ROOT / "ontology/maintenance_esg_taxonomy.skos.ttl", format="turtle")
    skos_pref = URIRef("http://www.w3.org/2004/02/skos/core#prefLabel")
    skos_concept = URIRef("http://www.w3.org/2004/02/skos/core#Concept")
    skos_scheme = URIRef("http://www.w3.org/2004/02/skos/core#ConceptScheme")
    concepts = set(skos_g.subjects(RDF.type, skos_concept))
    schemes = set(skos_g.subjects(RDF.type, skos_scheme))
    missing_bilingual = []
    for c in concepts:
        langs = {lbl.language for lbl in skos_g.objects(c, skos_pref) if hasattr(lbl, "language")}
        if not {"en", "de"}.issubset(langs):
            missing_bilingual.append(str(c))
    if missing_bilingual:
        errors.append(f"SKOS concepts missing @en/@de prefLabel: {missing_bilingual}")
    else:
        print(f"  [PASS] Bilingual SKOS (@en/@de) verified ({len(schemes)} schemes, {len(concepts)} concepts)")
    report["checks"]["skos"] = {"schemes": len(schemes), "concepts": len(concepts)}

    # 5. OWL 2 DL static property hygiene
    dl_issues = check_owl2_dl_property_hygiene(merged)
    if dl_issues:
        errors.extend(dl_issues)
        for issue in dl_issues:
            print(f"  [FAIL] {issue}")
    else:
        print("  [PASS] OWL 2 DL simple/non-simple property hygiene clean")

    # 6. Canonical LPG schema YAML cross-check against OWL classes/properties
    lpg = yaml.safe_load((ROOT / "ontology/canonical_lpg_schema.yaml").read_text(encoding="utf-8"))
    declared_classes = set(merged.subjects(RDF.type, OWL.Class))
    declared_obj_props = set(merged.subjects(RDF.type, OWL.ObjectProperty))
    dangling: List[str] = []
    for node_label, spec in lpg["nodes"].items():
        cls_uri = expand_curie(spec["rdf_class"])
        if cls_uri not in declared_classes:
            dangling.append(f"Node {node_label} -> {spec['rdf_class']}")
    for rel_spec in lpg["relationships"]:
        prop_uri = expand_curie(rel_spec["rdf_property"])
        if prop_uri not in declared_obj_props:
            dangling.append(f"Rel {rel_spec['type']} -> {rel_spec['rdf_property']}")
    if dangling:
        errors.append(f"Dangling LPG->RDF mappings: {dangling}")
        print(f"  [FAIL] Dangling LPG->RDF mappings: {dangling}")
    else:
        print(
            f"  [PASS] Canonical LPG schema v{lpg['current_version']} cross-checked "
            f"({len(lpg['nodes'])} nodes, {len(lpg['relationships'])} relationships, {len(lpg['indexes'])} indexes)"
        )
    report["checks"]["lpg_schema"] = {
        "version": lpg["current_version"],
        "nodes": len(lpg["nodes"]),
        "relationships": len(lpg["relationships"]),
        "indexes": len(lpg["indexes"]),
    }

    # 7. Negative OWL disjointness fixture proofs (5/5)
    disjoint_pairs = collect_disjoint_pairs(merged)
    neg_results: Dict[str, str] = {}
    neg_files = sorted((ROOT / "tests/owl-negative").glob("neg_*.ttl"))
    for nf in neg_files:
        ng = Graph()
        ng.parse(nf, format="turtle")
        for imp in ng.objects(None, OWL.imports):
            if str(imp) not in neg_cat:
                errors.append(f"Unresolved import in {nf.name}: {imp}")
        ind_types: Dict[URIRef, Set[URIRef]] = defaultdict(set)
        for s, o in ng.subject_objects(RDF.type):
            if isinstance(s, URIRef) and isinstance(o, URIRef) and o != OWL.NamedIndividual and o != OWL.Ontology:
                ind_types[s].add(o)
        proven = None
        for indiv, direct_cls in ind_types.items():
            anc_map = {c: get_ancestors(merged, c) for c in direct_cls}
            cls_list = list(direct_cls)
            for i in range(len(cls_list)):
                for j in range(i + 1, len(cls_list)):
                    for a1 in anc_map[cls_list[i]]:
                        for a2 in anc_map[cls_list[j]]:
                            if (a1, a2) in disjoint_pairs:
                                proven = f"{a1.split('#')[-1].split('/')[-1]} DISJOINT {a2.split('#')[-1].split('/')[-1]}"
                                break
                        if proven:
                            break
                    if proven:
                        break
                if proven:
                    break
        if proven:
            neg_results[nf.name] = proven
            print(f"  [PASS] {nf.name:<40} -> conflict proven ({proven})")
        else:
            errors.append(f"Negative fixture {nf.name} did not trigger a disjointness conflict")
            print(f"  [FAIL] {nf.name} -> no disjointness conflict detected")
    report["checks"]["owl_negative_fixtures"] = neg_results

    # 8. docker-compose.yml syntax & service check
    dc = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    required_services = {"neo4j", "fuseki", "postgres", "qdrant", "api"}
    actual_services = set(dc.get("services", {}).keys())
    if not required_services.issubset(actual_services):
        errors.append(f"docker-compose.yml missing services: {required_services - actual_services}")
    else:
        print(f"  [PASS] docker-compose.yml validated ({sorted(actual_services)})")
    report["checks"]["docker_compose_services"] = sorted(actual_services)

    # 9. Persist report
    report["errors"] = errors
    report["status"] = "PASS" if not errors else "FAIL"
    report_path = ROOT / "reports/phase1_ontology_check.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    if errors:
        print(f"\n=== PHASE 1 FAILED ({len(errors)} error(s)) ===")
        return 1
    print(f"\n=== PHASE 1 COMPLETE: ALL PASS (report saved to reports/phase1_ontology_check.json) ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())