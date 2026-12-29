"""Phase 2 verification: Multi-Spec Compiler + 12/12 isolated SHACL guardrails + reports."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Set

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pyshacl import validate
from rdflib import Graph, OWL, RDF
from rdflib.namespace import SH

from compiler.canonical_synthesizer import synthesize_all

ROOT = Path(__file__).resolve().parent.parent
SHAPES_PATH = ROOT / "rules" / "industrial_guardrails.shacl.ttl"
VALID_DIR = ROOT / "tests" / "shacl-valid"
INVALID_DIR = ROOT / "tests" / "shacl-invalid"
REPORTS_DIR = ROOT / "reports"
CODE_RE = re.compile(r"\[(IND-\d{2})\]")


def _extract_codes(results_graph: Graph) -> Set[str]:
    codes: Set[str] = set()
    for res in results_graph.subjects(RDF.type, SH.ValidationResult):
        for msg in results_graph.objects(res, SH.resultMessage):
            for match in CODE_RE.findall(str(msg)):
                codes.add(match)
    return codes


def main() -> int:
    print("=== INDUSTRIAL ENERGY CCO/LPG FABRIC — PHASE 2 VERIFICATION ===")
    errors: List[str] = []

    # 1. Run Multi-Spec Compiler
    comp_report = synthesize_all()
    gen_dir = ROOT / "compiler" / "generated"
    syn_owl = Graph().parse(gen_dir / "synthesized_ontology.ttl", format="turtle")
    syn_shacl = Graph().parse(gen_dir / "synthesized_shapes.shacl.ttl", format="turtle")
    syn_ctx = json.loads((gen_dir / "synthesized_context.jsonld").read_text(encoding="utf-8"))
    syn_ddl = (gen_dir / "neo4j_lpg_n10s_ddl.cypher").read_text(encoding="utf-8")
    syn_gremlin = json.loads((gen_dir / "gremlin_schema_map.json").read_text(encoding="utf-8"))
    print(
        f"  [PASS] Multi-Spec Compiler: {comp_report['canonical_ir']['entities']} entities, "
        f"{comp_report['canonical_ir']['properties']} props, "
        f"{comp_report['canonical_ir']['relationships']} rels -> 5 artifacts + 2 reports"
    )
    print(
        f"         OWL classes={len(set(syn_owl.subjects(RDF.type, OWL.Class)))}, "
        f"SHACL NodeShapes={len(set(syn_shacl.subjects(RDF.type, SH.NodeShape)))}, "
        f"JSON-LD terms={len(syn_ctx['@context'])}, "
        f"DDL lines={sum(1 for ln in syn_ddl.splitlines() if ln.startswith('CREATE '))}, "
        f"Gremlin V/E={len(syn_gremlin['vertices'])}/{len(syn_gremlin['edges'])}"
    )

    # 2. Parse industrial_guardrails.shacl.ttl
    shapes_g = Graph().parse(SHAPES_PATH, format="turtle")
    num_shapes = len(set(shapes_g.subjects(RDF.type, SH.NodeShape)))
    print(f"  [PASS] Parsed rules/industrial_guardrails.shacl.ttl (triples={len(shapes_g)}, shapes={num_shapes})")

    # 3. Validate 3 valid fixtures
    valid_results: Dict[str, bool] = {}
    for vp in sorted(VALID_DIR.glob("val_*.ttl")):
        data_g = Graph().parse(vp, format="turtle")
        conforms, _, report_text = validate(data_g, shacl_graph=shapes_g, inference="none", abort_on_first=False)
        valid_results[vp.name] = bool(conforms)
        if conforms:
            print(f"  [PASS] Valid fixture {vp.name:<44} -> conforms=True")
        else:
            errors.append(f"Valid fixture failed: {vp.name}")
            print(f"  [FAIL] Valid fixture {vp.name}\n{report_text}")

    # 4. Validate 12 isolated negative SHACL fixtures
    invalid_results: Dict[str, List[str]] = {}
    inv_files = sorted(INVALID_DIR.glob("inv_*.ttl"))
    for ip in inv_files:
        m = re.search(r"ind(\d{2})", ip.name.lower())
        expected = f"IND-{m.group(1)}" if m else "UNKNOWN"
        data_g = Graph().parse(ip, format="turtle")
        conforms, results_graph, report_text = validate(
            data_g, shacl_graph=shapes_g, inference="none", abort_on_first=False
        )
        codes = sorted(_extract_codes(results_graph))
        invalid_results[ip.name] = codes
        if (not conforms) and codes == [expected]:
            print(f"  [PASS] Negative fixture {ip.name:<41} -> isolated [{expected}]")
        else:
            errors.append(f"Isolation failure on {ip.name}: conforms={conforms}, codes={codes}, expected={[expected]}")
            print(f"  [FAIL] {ip.name} -> conforms={conforms}, codes={codes}, expected={[expected]}\n{report_text}")

    # 5. Persist report
    out_report = {
        "phase": 2,
        "status": "PASS" if not errors else "FAIL",
        "compiler_summary": comp_report,
        "shacl": {
            "shapes_count": num_shapes,
            "triples": len(shapes_g),
            "valid_fixtures": valid_results,
            "invalid_fixtures": invalid_results,
        },
        "errors": errors,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "phase2_compiler_shacl_report.json").write_text(
        json.dumps(out_report, indent=2), encoding="utf-8"
    )

    if errors:
        print(f"\n=== PHASE 2 FAILED ({len(errors)} error(s)) ===")
        return 1
    print(
        f"\n=== PHASE 2 COMPLETE: ALL PASS "
        f"(compiler + {len(valid_results)}/{len(valid_results)} valid + "
        f"{len(invalid_results)}/{len(invalid_results)} isolated SHACL) ==="
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())