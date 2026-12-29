"""Modular OWL 2 DL disjointness & isolated SHACL guardrail tests (5 OWL neg + 3 valid + 12 SHACL inv)."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, Set

import pytest
from pyshacl import validate
from rdflib import Graph, OWL, RDF, URIRef
from rdflib.namespace import SH

from scripts.check_phase1 import (
    check_catalog,
    check_owl2_dl_property_hygiene,
    collect_disjoint_pairs,
    get_ancestors,
)

ROOT = Path(__file__).resolve().parent.parent
SHAPES_PATH = ROOT / "rules" / "industrial_guardrails.shacl.ttl"
VALID_DIR = ROOT / "tests" / "shacl-valid"
INVALID_DIR = ROOT / "tests" / "shacl-invalid"
OWL_NEG_DIR = ROOT / "tests" / "owl-negative"
CODE_RE = re.compile(r"\[(IND-\d{2})\]")


def _load_core_ontology() -> Graph:
    merged = Graph()
    for rel in (
        "ontology/bfo_cco_iof_digital_twin.ttl",
        "ontology/ssn_sosa_esg_energy.ttl",
        "ontology/maintenance_esg_taxonomy.skos.ttl",
    ):
        merged.parse(ROOT / rel, format="turtle")
    return merged


def _extract_codes(results_graph: Graph) -> Set[str]:
    codes: Set[str] = set()
    for res in results_graph.subjects(RDF.type, SH.ValidationResult):
        for msg in results_graph.objects(res, SH.resultMessage):
            for match in CODE_RE.findall(str(msg)):
                codes.add(match)
    return codes


def test_offline_catalogs_and_owl2_dl_hygiene() -> None:
    ont_cat = check_catalog(ROOT / "ontology" / "catalog-v001.xml")
    neg_cat = check_catalog(OWL_NEG_DIR / "catalog-v001.xml")
    assert len(ont_cat) == 3
    assert len(neg_cat) == 3

    core = _load_core_ontology()
    assert check_owl2_dl_property_hygiene(core) == []


@pytest.mark.parametrize("neg_path", sorted(OWL_NEG_DIR.glob("neg_*.ttl")), ids=lambda p: p.name)
def test_owl_negative_disjointness_fixture(neg_path: Path) -> None:
    core = _load_core_ontology()
    disjoint_pairs = collect_disjoint_pairs(core)
    ng = Graph().parse(neg_path, format="turtle")

    ind_types: Dict[URIRef, Set[URIRef]] = defaultdict(set)
    for s, o in ng.subject_objects(RDF.type):
        if isinstance(s, URIRef) and isinstance(o, URIRef) and o not in (OWL.NamedIndividual, OWL.Ontology):
            ind_types[s].add(o)

    conflict = False
    for direct_cls in ind_types.values():
        anc_map = {c: get_ancestors(core, c) for c in direct_cls}
        cls_list = list(direct_cls)
        for i in range(len(cls_list)):
            for j in range(i + 1, len(cls_list)):
                if any((a1, a2) in disjoint_pairs for a1 in anc_map[cls_list[i]] for a2 in anc_map[cls_list[j]]):
                    conflict = True
    assert conflict, f"Expected disjointness conflict in {neg_path.name}"


@pytest.mark.parametrize("valid_path", sorted(VALID_DIR.glob("val_*.ttl")), ids=lambda p: p.name)
def test_shacl_valid_fixtures_conform(valid_path: Path) -> None:
    shapes_g = Graph().parse(SHAPES_PATH, format="turtle")
    data_g = Graph().parse(valid_path, format="turtle")
    conforms, _, report_text = validate(data_g, shacl_graph=shapes_g, inference="none", abort_on_first=False)
    assert conforms, f"{valid_path.name} failed SHACL:\n{report_text}"


@pytest.mark.parametrize("invalid_path", sorted(INVALID_DIR.glob("inv_*.ttl")), ids=lambda p: p.name)
def test_shacl_invalid_fixtures_isolated(invalid_path: Path) -> None:
    m = re.search(r"ind(\d{2})", invalid_path.name.lower())
    assert m is not None, f"Cannot infer expected rule ID from {invalid_path.name}"
    expected_code = f"IND-{m.group(1)}"

    shapes_g = Graph().parse(SHAPES_PATH, format="turtle")
    data_g = Graph().parse(invalid_path, format="turtle")
    conforms, results_graph, report_text = validate(
        data_g, shacl_graph=shapes_g, inference="none", abort_on_first=False
    )
    assert not conforms, f"{invalid_path.name} unexpectedly conformed"
    codes = _extract_codes(results_graph)
    assert codes == {expected_code}, (
        f"{invalid_path.name} expected isolated {{{expected_code}}}, got {codes}\n{report_text}"
    )