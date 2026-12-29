# ADR-03: Multi-Spec Canonical Compiler & 12 Isolated SHACL Guardrails

- **Status:** Accepted
- **Date:** 2026-12-29
- **Deciders:** Platform Engineering & Data Quality Governance

## Context
Enterprise specifications live across incompatible standards: SAP OData v4 `$metadata` XML, REST OpenAPI 3.1, Kafka AsyncAPI 3.0, and ArchiMate/SysML XML architecture models. Hand-maintaining separate OWL ontologies, JSON-LD contexts, SHACL shapes, Neo4j DDL scripts, and Gremlin maps produces silent drift. Additionally, bundled SHACL negative tests can mask broken constraints when one bad entity triggers multiple rules simultaneously.

## Decision
1. Implement a deterministic **Multi-Spec Canonical Synthesizer** (`compiler/canonical_synthesizer.py`) parsing all four specifications into a unified intermediate representation (IR) and generating five synchronized artifacts plus JSON/Markdown mapping reports:
   - `synthesized_ontology.ttl` (OWL 2 DL: `15` classes)
   - `synthesized_context.jsonld` (JSON-LD 1.1: `79` terms)
   - `synthesized_shapes.shacl.ttl` (SHACL: `9` NodeShapes for property-bearing entities)
   - `neo4j_lpg_n10s_ddl.cypher` (`10` uniqueness/index DDL statements + commented `n10s` profile)
   - `gremlin_schema_map.json` (`15` vertices, `14` edges)
2. Enforce **`12` domain SHACL guardrails** (`IND-01`–`IND-12`, `223` triples) in `rules/industrial_guardrails.shacl.ttl` covering canonical ID regex, criticality bounds `[0,1]`, `mtbfHours > mttrHours` SPARQL check, mandatory security classification, freshness timestamp, component hierarchy link, QUDT unit enum, SOSA observation completeness, GHG non-negative emissions and quarter pattern, GLEIF 20-char LEI format, causal fault irreflexivity and citation link, and `ClaimCitation` provenance completeness.
3. Require **strict one-to-one test isolation**: every negative fixture `inv_01`–`inv_12` must fail exclusively with its target `[IND-XX]` code. Reuse the same SHACL gate across batch KG builds, Kafka streaming replay, MongoDB ingestion, and Ontology Authoring Agent PR proposals.

## Alternatives Considered
- **Manual per-artifact schema updates:** High drift risk and slow onboarding when specs evolve.
- **Single combined invalid SHACL fixture:** Masks rule regressions because unrelated violations still cause `conforms=False`.
- **Schema validation only inside FastAPI Pydantic models:** Leaves batch Delta/MongoDB/Kafka ingestion and ontology PRs unprotected.

## Consequences
- **Positive:** `make phase2` confirms `4` specs merged into `15` entities (`59` properties, `14` relationships), `3/3` valid fixtures passing, and `12/12` isolated negative SHACL fixtures caught by exact rule code. Kafka replay quarantined `3/7` corrupted messages (`IND-07`, `IND-08`, `IND-11`), and MongoDB rejected invalid LEI (`IND-10`).
- **Trade-off:** Any new entity attribute added upstream requires updating source spec fixtures and regenerating compiler outputs in CI.