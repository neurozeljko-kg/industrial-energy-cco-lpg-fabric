# ADR-02: Polyglot Storage — Apache Jena Fuseki (RDF-star), Neo4j (LPG), PostgreSQL pgvector/OBDA & Neptune (Gremlin)

- **Status:** Accepted
- **Date:** 2026-12-29
- **Deciders:** Data Platform & Graph Architecture

## Context
Industrial Digital Twin workloads pull in opposite directions: semantic compliance, provenance-heavy claim citations, and SHACL validation favor W3C RDF/OWL/SPARQL (and RDF-star), while multi-hop operational traversals, blast-radius analysis, and developer-facing analytics favor Labeled Property Graphs (LPG) with Cypher/ISO GQL or Gremlin. Meanwhile, tabular telemetry and hybrid vector retrieval live naturally in PostgreSQL (`pgvector` + Ontop OBDA) and Qdrant.

## Decision
Adopt a **polyglot, canonically governed storage architecture** synchronized from a single versioned schema (`ontology/canonical_lpg_schema.yaml` v1.1.0, 12 node labels, 12 relationship types, 6 indexes):
1. **Semantic Store (RDF / RDF-star):** Apache Jena Fuseki (`TDB2`) via `stores/fuseki_loader.py` storing named graphs for ontology, SKOS, SHACL-validated instance data (`485` triples), and native Turtle-star claim citations (`data/graphs/industrial_kg_rdfstar.ttls`, `4` quoted statements). Note: OWL 2 DL files use `esg:ClaimCitation` mirrors so HermiT stays strictly OWL 2 DL compliant while Fuseki stores native RDF-star.
2. **Operational LPG Store:** Neo4j 5 (Docker Compose / CI) and Neo4j AuraDB Free via `stores/neo4j_lpg_loader.py` using idempotent `UNWIND ... MERGE` upserts (`54` nodes, `60` relationships) and enforcing freshness SLA checks (`<= 24h`). Optional `n10s` initialization remains commented for local Neo4j 5 instances where `neosemantics` is installed (not available on AuraDB Free).
3. **Virtual KG & Vector Mirrors:** PostgreSQL 16 + `pgvector` (`vector(384)` HNSW index) paired with Ontop OBDA (`industrial_vkg.obda`) and RML mappings (`rml_mapping.ttl`, `65` triples), plus Qdrant (`qdrant_in_memory` locally or `QDRANT_URL` in cluster mode).
4. **Cloud Gremlin Target:** AWS Terraform (`deploy/terraform/main.tf`) provisions an IAM-authenticated, encrypted Amazon Neptune cluster targeting the `10/10` read-only Apache TinkerPop Gremlin traversals in `queries/gremlin/`.

## Alternatives Considered
- **RDF-only triplestore:** Simplifies stack, but multi-hop path analytics and developer ergonomics lag LPG workflows for operational teams.
- **LPG-only database:** Faster traversal prototyping, but loses native OWL 2 DL reasoning, W3C SHACL validation, and standard SPARQL/RDF-star interoperability.
- **Direct AuraDB Free dependency on `n10s`:** Rejected because `neosemantics` plugin installation is restricted on managed AuraDB Free tiers.

## Consequences
- **Positive:** Verified cross-engine parity via `15/15` SPARQL 1.1 queries (returning 2–8 rows each), `15/15` read-only Cypher/ISO GQL queries, and `10/10` read-only Gremlin traversals, plus offline dry-run checks on both loaders.
- **Trade-off:** Requires keeping canonical schema mappings, loaders, and CI integration tests synchronized across engines; mitigated by ADR-03 (Multi-Spec Compiler).